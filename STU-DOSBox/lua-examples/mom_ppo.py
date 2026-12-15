#!/usr/bin/env python3
"""mom_ppo.py -- PPO over MomFieldEnv, initialised from the behavioural clone (RL milestone 3, 2026-12-08).

N environments (one DOSBox each, ports PORT0..PORT0+N-1, started by run-gym-envs.sh) each collect their decisions in
their own thread at their own pace (2026-12-09; the lockstep runner before waited for the slowest environment at every step). Actor = the clone's MLP (bc_field.pt), critic = a new value head on the
clone's last hidden layer. Masked categorical policy, GAE(gamma, lambda), clipped PPO objective, entropy bonus, and an
optional KL penalty towards the frozen clone so the policy does not forget how to operate the screens.
Logs per iteration: mean reward, turns reached, cities, decisions/s; checkpoints to --out every iteration.
Usage: mom_ppo.py --envs 4 --port0 8650 --bc ../experiments/bc/bc_field.pt --out ../experiments/rl/ppo --iters 20
Powered by Claude."""
import argparse, concurrent.futures, copy, os, time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from mom_field_env import MomFieldEnv, MACRO_ACTIONS, SETTLE_ACTIONS
from mom_bc_field import pad_checkpoint
from mom_bc_field import Net


MACRO_EPS = 0.1                                                  # /* CLAUDE 2026-12-11 */ prior mass of the macro group in the extended clone
SETTLE_PRIOR = 0.5                                               # /* CLAUDE 2026-12-11 evening */ action prior (Rosman & Ramamoorthy 2012): when the
                                                                 # settle mask is open the settle slot has even odds against everything else


class ActorCritic(nn.Module):
    """The clone's trunk + actor head, plus a value head. n_macro > 0 (/* CLAUDE 2026-12-11 */) appends macro-action logits:
    a zero-initialised linear head over the trunk plus logsumexp(clone logits) + log(eps/(1-eps)) - log(n_macro), so the
    extended clone gives the macro group MACRO_EPS of its mass before masking and PPO moves it from there. Powered by Claude."""

    def __init__(self, bc_net, n_macro=0, settle=False):
        super().__init__()
        layers = list(bc_net.net)
        self.trunk = nn.Sequential(*layers[:-1])
        self.actor = layers[-1]
        self.critic = nn.Linear(self.actor.in_features, 1)
        self.n_macro = n_macro
        if n_macro:
            self.macro = nn.Linear(self.actor.in_features, n_macro)
            nn.init.zeros_(self.macro.weight); nn.init.zeros_(self.macro.bias)
            n_prod = n_macro - (1 if settle else 0)                     # /* CLAUDE 2026-12-11 evening */ per-slot prior: the production slots
            prior = [float(np.log(MACRO_EPS / (1 - MACRO_EPS)) - np.log(max(1, n_prod)))] * n_prod   # share MACRO_EPS, the settle slot (last)
            if settle: prior.append(float(np.log(SETTLE_PRIOR / (1 - SETTLE_PRIOR))))               # stands at SETTLE_PRIOR against the rest
            self.register_buffer("macro_prior", torch.tensor(prior, dtype=torch.float32))

    def forward(self, x):
        h = self.trunk(x)
        logits = self.actor(h)
        if self.n_macro:
            ml = self.macro(h) + torch.logsumexp(logits, -1, keepdim=True) + self.macro_prior
            logits = torch.cat([logits, ml], -1)
        return logits, self.critic(h).squeeze(-1)


def _turn_of(info):
    """The game turn in an env's last info (-1 on the terminal line -> 0 so the clamp gives no discount). Powered by Claude."""
    try:
        t = float(info.get("raw", {}).get("turn", 0) or 0)
    except (TypeError, ValueError):
        t = 0.0
    return max(0.0, t)


def masked_dist(logits, mask):
    return torch.distributions.Categorical(logits=logits.masked_fill(~mask, -1e9))


class Runner(object):
    """Holds N envs and their current observations; steps them concurrently. Powered by Claude."""

    def __init__(self, n, host, port0, max_steps, canonical=True, macros=False, settle=False):
        self.envs = [MomFieldEnv(host, port0 + i, max_episode_steps=max_steps, connect_timeout=600.0, canonical=canonical, macros=macros, settle=settle) for i in range(n)]
        self.pool = concurrent.futures.ThreadPoolExecutor(n)
        self.obs, self.masks, self.infos = [], [], []
        for env in self.envs:
            o, info = env.reset(); self.obs.append(o); self.masks.append(info["action_mask"]); self.infos.append(info)
        self.ep_ret = [0.0] * n; self.ep_len = [0] * n; self.finished = []

    def _step_env(self, i, action):
        """Step env i; on episode end or a lost DOSBox record the episode and reset (reconnecting to a respawn). Powered by Claude."""
        env = self.envs[i]
        try:
            o, r, term, trunc, info = env.step(action)
        except OSError as e:                                        # /* CLAUDE 2026-12-09 */ ConnectionResetError = DOSBox gone
            print("env %d (port %d): %s; reconnecting" % (i, env.port, e), flush=True)
            o, r, term, trunc, info = None, 0.0, False, False, {"disconnected": True, "raw": {}}
        if term or trunc or info.get("disconnected"):
            raw = info.get("raw", {})
            self.finished.append({"env": i, "ret": self.ep_ret[i] + r, "len": self.ep_len[i] + 1, "unstick": info.get("unstick", 0),
                                  "turn": raw.get("turn"), "cities": raw.get("h_cities"), "term": bool(term)})
            self.ep_ret[i] = 0.0; self.ep_len[i] = 0
            if info.get("disconnected"):
                try: env.bridge.close()
                except Exception: pass
                env.bridge = None; env._game_over = False
            for attempt in range(3):                                    # /* CLAUDE 2026-12-11 */ the DOSBox can vanish during the reset itself
                try:                                                    # (ppo14: ConnectionResetError in reset -> trainer died): reconnect to the respawn
                    o, info = env.reset(); break
                except OSError as e:
                    print("env %d (port %d): reset failed (%s); reconnecting" % (i, env.port, e), flush=True)
                    try: env.bridge.close()
                    except Exception: pass
                    env.bridge = None; env._game_over = False
            else:
                raise RuntimeError("env %d: reset failed 3 times" % i)
            return o, r, True, info
        self.ep_ret[i] += r; self.ep_len[i] += 1
        return o, r, False, info

    def _collect_one(self, i, T, model, norm, temp):
        """T decisions of env i at its own pace: observe, forward, sample, step. Powered by Claude."""
        O, A, LP, V, R, D, M, TU = [], [], [], [], [], [], [], []
        for t in range(T):
            x = norm(self.obs[i]); m = torch.as_tensor(self.masks[i])
            TU.append(float(_turn_of(self.infos[i])))                          # /* CLAUDE 2026-12-14 night */ the game turn the decision is taken on
            with torch.no_grad():
                logits, v = model(x.unsqueeze(0)); logits, v = logits[0], v[0]
                act = masked_dist(logits / temp, m).sample(); lp = masked_dist(logits, m).log_prob(act)
            o, r, d, info = self._step_env(i, int(act))
            self.obs[i], self.masks[i], self.infos[i] = o, info["action_mask"], info
            O.append(x); A.append(act); LP.append(lp); V.append(v); R.append(float(r)); D.append(float(d)); M.append(m)
        TU.append(float(_turn_of(self.infos[i])))                              # the turn after the last decision (T+1 entries)
        return O, A, LP, V, R, D, M, TU

    def collect(self, T, model, norm, temp):
        """T decisions in every environment concurrently, each at its own pace (/* CLAUDE 2026-12-09 */; the lockstep step()
        below made every step cost the slowest environment's, i.e. the 10-tick timeout case). Returns t-indexed lists of
        [N]-shaped tensors, the layout the GAE and update code was written for. Powered by Claude."""
        res = list(self.pool.map(lambda i: self._collect_one(i, T, model, norm, temp), range(len(self.envs))))
        N = len(self.envs)
        O = [torch.stack([res[i][0][t] for i in range(N)]) for t in range(T)]
        A = [torch.stack([res[i][1][t] for i in range(N)]) for t in range(T)]
        LP = [torch.stack([res[i][2][t] for i in range(N)]) for t in range(T)]
        V = [torch.stack([res[i][3][t] for i in range(N)]) for t in range(T)]
        R = [torch.tensor([res[i][4][t] for i in range(N)], dtype=torch.float32) for t in range(T)]
        D = [torch.tensor([res[i][5][t] for i in range(N)], dtype=torch.float32) for t in range(T)]
        M = [torch.stack([res[i][6][t] for i in range(N)]) for t in range(T)]
        TU = [torch.tensor([res[i][7][t] for i in range(N)], dtype=torch.float32) for t in range(T + 1)]   # /* CLAUDE 2026-12-14 night */
        return O, A, LP, V, R, D, M, TU

    def step(self, actions):   # lockstep stepping (kept for reference; collect() replaced it on 2026-12-09)
        def one(i):
            env = self.envs[i]
            try:
                o, r, term, trunc, info = env.step(int(actions[i]))
            except OSError as e:                                        # /* CLAUDE 2026-12-09 */ ppo9 died at iteration 39 on a ConnectionResetError
                print("env %d (port %d): %s; reconnecting" % (i, env.port, e), flush=True)
                o, r, term, trunc, info = None, 0.0, False, False, {"disconnected": True, "raw": {}}
            if term or trunc or info.get("disconnected"):
                raw = info.get("raw", {})
                self.finished.append({"env": i, "ret": self.ep_ret[i] + r, "len": self.ep_len[i] + 1, "unstick": info.get("unstick", 0),
                                      "turn": raw.get("turn"), "cities": raw.get("h_cities"), "term": bool(term)})
                self.ep_ret[i] = 0.0; self.ep_len[i] = 0
                if info.get("disconnected"):
                    # DOSBox gone (defeat exit, crash, or its DOSBOX_GYM_RECV wait expired): run-gym-envs.sh respawns it on the same
                    # port; drop the dead bridge and let reset() reconnect (connect_timeout) instead of killing the run   /* CLAUDE 2026-12-09 */
                    try: env.bridge.close()
                    except Exception: pass
                    env.bridge = None; env._game_over = False
                o, info = env.reset()
                return o, r, True, info
            self.ep_ret[i] += r; self.ep_len[i] += 1
            return o, r, False, info
        res = list(self.pool.map(one, range(len(self.envs))))
        rewards, dones = [], []
        for i, (o, r, d, info) in enumerate(res):
            self.obs[i], self.masks[i], self.infos[i] = o, info["action_mask"], info
            rewards.append(r); dones.append(d)
        return np.asarray(rewards, dtype=np.float32), np.asarray(dones, dtype=np.float32)

    def close(self):
        for env in self.envs:
            try: env.close()
            except Exception: pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--envs", type=int, default=4); ap.add_argument("--host", default="127.0.0.1"); ap.add_argument("--port0", type=int, default=8650)
    ap.add_argument("--bc", default=os.path.join(os.path.dirname(__file__), "..", "experiments", "bc", "bc_field.pt"))
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "experiments", "rl", "ppo"))
    ap.add_argument("--iters", type=int, default=20); ap.add_argument("--steps", type=int, default=256, help="decisions per env per iteration")
    ap.add_argument("--max-steps", type=int, default=3000, help="episode truncation (decisions)")
    ap.add_argument("--epochs", type=int, default=4); ap.add_argument("--minibatch", type=int, default=512)
    ap.add_argument("--lr", type=float, default=3e-5); ap.add_argument("--gamma", type=float, default=0.995); ap.add_argument("--lam", type=float, default=0.95)
    ap.add_argument("--gamma-turn", type=float, default=None, help="discount per game turn instead of per decision (0.99: ten turns keep 90%%)")   # /* CLAUDE 2026-12-14 night */
    ap.add_argument("--lam-turn", type=float, default=0.9, help="GAE lambda per game turn when --gamma-turn is set")
    ap.add_argument("--clip", type=float, default=0.2); ap.add_argument("--ent", type=float, default=0.005); ap.add_argument("--vf", type=float, default=0.5)
    ap.add_argument("--kl-bc", type=float, default=0.1, help="penalty weight of KL(policy || clone)")
    ap.add_argument("--temp", type=float, default=1.0, help="rollout sampling temperature (>1 explores more than the clone would)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--torch-threads", type=int, default=8, help="intra-op threads for the update phase (collection uses 1 per env thread)")   # /* CLAUDE 2026-12-09 */
    ap.add_argument("--table-order", action="store_true", help="field indices in the game's table order (clones before pay5)")
    ap.add_argument("--macros", action="store_true", help="append the prod:* macro actions (one decision = one product)")   # /* CLAUDE 2026-12-11 */
    ap.add_argument("--settle", action="store_true", help="append the settle macro (walk the selected Settlers to the surveyed site / Build)")   # /* CLAUDE 2026-12-11 */
    a = ap.parse_args()
    torch.manual_seed(a.seed); np.random.seed(a.seed)
    ck = torch.load(a.bc, map_location="cpu", weights_only=False)
    probe = MomFieldEnv(port=1, macros=a.macros, settle=a.settle)              # /* CLAUDE 2026-12-14 */ no connection: the observation layout only
    ck = pad_checkpoint(ck, probe.observation_space.shape[0], probe.site_vis_index)   # older clones get a zero column for site_vis
    mean, std, actions = torch.as_tensor(ck["mean"]), torch.as_tensor(ck["std"]), ck["actions"]
    bc = Net(len(ck["mean"]), len(actions), tuple(ck["hidden"])); bc.load_state_dict(ck["state"]); bc.eval()
    extra = (list(MACRO_ACTIONS) if a.macros else []) + (list(SETTLE_ACTIONS) if a.settle else [])   # /* CLAUDE 2026-12-11 */
    n_macro = len(extra); actions = list(actions) + extra
    model = ActorCritic(copy.deepcopy(bc), n_macro, a.settle); model.eval()      # eval: the clone's Dropout layers stay OFF (a dropout mask at rollout
                                                               # and another at the update make the PPO ratio and the KL noise)
    clone = ActorCritic(copy.deepcopy(bc), n_macro, a.settle); clone.eval()
    for p_ in clone.parameters(): p_.requires_grad_(False)
    opt = torch.optim.Adam(model.parameters(), lr=a.lr)
    os.makedirs(a.out, exist_ok=True)
    norm = lambda o: (torch.as_tensor(np.asarray(o, dtype=np.float32)) - mean) / std
    run = Runner(a.envs, a.host, a.port0, a.max_steps, canonical=not a.table_order, macros=a.macros, settle=a.settle)
    print("ppo: %d envs, %d decisions/env/iter, obs dim %d, actions %d" % (a.envs, a.steps, len(ck["mean"]), len(actions)), flush=True)
    t0 = time.time(); total_steps = 0
    for it in range(1, a.iters + 1):
        ti = time.time()
        # lockstep collection until 2026-12-09:
        # O, A, LP, V, R, D, M = [], [], [], [], [], [], []
        # for t in range(a.steps):
        #     x = norm(np.stack(run.obs)); m = torch.as_tensor(np.stack(run.masks))
        #     with torch.no_grad():
        #         logits, v = model(x); act = masked_dist(logits / a.temp, m).sample(); lp = masked_dist(logits, m).log_prob(act)
        #     r, d = run.step(act.numpy())
        #     O.append(x); A.append(act); LP.append(lp); V.append(v); R.append(torch.as_tensor(r)); D.append(torch.as_tensor(d)); M.append(m)
        torch.set_num_threads(1)                                      # /* CLAUDE 2026-12-09 */ N env threads run tiny forwards: no intra-op pool
        O, A, LP, V, R, D, M, TU = run.collect(a.steps, model, norm, a.temp)
        torch.set_num_threads(a.torch_threads)
        with torch.no_grad():
            _, v_last = model(norm(np.stack(run.obs)))
        T, N = a.steps, a.envs
        adv = torch.zeros(T, N); last = torch.zeros(N)
        for t in reversed(range(T)):
            nv = v_last if t == T - 1 else V[t + 1]
            if a.gamma_turn is not None:                                   # /* CLAUDE 2026-12-14 night */ discount per GAME TURN (binaryalgorithm; the options
                dturn = torch.clamp(TU[t + 1] - TU[t], 0.0, 5.0)           # framework's rule): no discount inside a turn, gamma_turn^dturn across turn changes;
                g_t = a.gamma_turn ** dturn; l_t = a.lam_turn ** dturn     # a turn costs 20-125 decisions, so per-decision gamma made credit depend on dawdling
            else:
                g_t, l_t = a.gamma, a.lam
            delta = R[t] + g_t * nv * (1 - D[t]) - V[t]
            last = delta + g_t * l_t * (1 - D[t]) * last; adv[t] = last
        ret = adv + torch.stack(V)
        O = torch.cat(O); A = torch.cat(A); LP = torch.cat(LP); M = torch.cat(M); adv = adv.flatten(); ret = ret.flatten()
        adv = (adv - adv.mean()) / (adv.std() + 1e-8)
        n = len(A); stats = []
        for ep in range(a.epochs):
            perm = torch.randperm(n)
            for i in range(0, n, a.minibatch):
                b = perm[i:i + a.minibatch]
                logits, v = model(O[b]); dist = masked_dist(logits, M[b]); lp = dist.log_prob(A[b])
                ratio = torch.exp(lp - LP[b])
                pg = -torch.min(ratio * adv[b], torch.clamp(ratio, 1 - a.clip, 1 + a.clip) * adv[b]).mean()
                vl = F.mse_loss(v, ret[b]); ent = dist.entropy().mean()
                with torch.no_grad():
                    cl, _ = clone(O[b])
                kl = (masked_dist(logits, M[b]).probs * (F.log_softmax(logits.masked_fill(~M[b], -1e9), -1) - F.log_softmax(cl.masked_fill(~M[b], -1e9), -1))).sum(-1).mean()
                loss = pg + a.vf * vl - a.ent * ent + a.kl_bc * kl
                opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(model.parameters(), 0.5); opt.step()
                stats.append((float(pg), float(vl), float(ent), float(kl)))
        total_steps += n; st = np.mean(stats, 0)
        fin = run.finished; run.finished = []
        msg = "iter %d | %d decisions (%.1f/s) | reward/step %.4f | pg %.3f vf %.3f ent %.2f kl %.3f" % (
            it, total_steps, n / max(1e-6, time.time() - ti), float(torch.stack(R).mean()), st[0], st[1], st[2], st[3])
        if fin:
            msg += " | episodes %d: mean ret %.2f, turn %s, cities %s, unstick %.1f" % (len(fin), np.mean([f["ret"] for f in fin]),
                   np.mean([float(f["turn"] or 0) for f in fin]), np.mean([float(f["cities"] or 0) for f in fin]), np.mean([float(f["unstick"]) for f in fin]))
        paid = {}                                                        # /* CLAUDE 2026-12-10 */ what the reward paid for this iteration, summed over envs
        for env in run.envs:
            for k, v in getattr(env, "paid_iter", {}).items(): paid[k] = paid.get(k, 0.0) + v
            env.paid_iter = {}
        msg += " | paid " + " ".join("%s %.1f" % (k, v) for k, v in sorted(paid.items()) if k != "step")
        now = [info.get("raw", {}) for info in run.infos]
        msg += " | now turn %s cities %s cap_pop %s" % ([int(float(r.get("turn", 0) or 0)) for r in now], [int(float(r.get("h_cities", 0) or 0)) for r in now],
                                                        [int(float(r.get("cap_pop", 0) or 0)) for r in now])
        print(msg, flush=True)
        torch.save({"state": model.state_dict(), "mean": ck["mean"], "std": ck["std"], "actions": actions, "hidden": ck["hidden"], "iter": it, "macro": n_macro, "settle": bool(a.settle)},
                   os.path.join(a.out, "ppo_iter%03d.pt" % it))
    run.close()
    print("done: %d decisions in %.0f s" % (total_steps, time.time() - t0))


if __name__ == "__main__":
    main()
