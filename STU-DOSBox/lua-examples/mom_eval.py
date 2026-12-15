#!/usr/bin/env python3
"""mom_eval.py -- evaluate a policy (random, bc_field.pt, or a PPO checkpoint) on N gym environments at once.

Each env (one DOSBox, ports PORT0..PORT0+N-1 from run-gym-envs.sh, each its own world) runs one episode of up to
--steps decisions; reports per env the turn reached, human cities, capital population, reward, decisions/s, and the
mean over envs. Writes a TSV row per env to --out (append) so runs accumulate. Powered by Claude.
Usage: mom_eval.py --envs 4 --port0 8650 --policy ../experiments/bc/bc_field.pt --steps 3000 --out ../experiments/rl/eval.tsv"""
import argparse, concurrent.futures, os, random, time

import numpy as np
import torch

from mom_field_env import MomFieldEnv, parse_gc
from mom_bc_field import BCPolicy, Net


class CkptPolicy(object):
    """Loads bc_field.pt (Net) or a mom_ppo checkpoint (ActorCritic); argmax or sampling over masked logits. Powered by Claude."""

    def __init__(self, path, sample=False, seed=0):
        ck = torch.load(path, map_location="cpu", weights_only=False)
        from mom_bc_field import pad_checkpoint                                  # /* CLAUDE 2026-12-14 */ older checkpoints vs the site_vis input
        probe = MomFieldEnv(port=1, macros=bool(ck.get("macro", 0)), settle=bool(ck.get("settle", False)))
        ck = pad_checkpoint(ck, probe.observation_space.shape[0], probe.site_vis_index)
        self.mean, self.std, self.actions = np.asarray(ck["mean"], dtype=np.float32), np.asarray(ck["std"], dtype=np.float32), ck["actions"]   # /* CLAUDE 2026-12-14 */ tensors after padding
        st = ck["state"]
        self.n_macro = int(ck.get("macro", 0)); self.settle = bool(ck.get("settle", False))   # /* CLAUDE 2026-12-11 */ macro-action checkpoints
        if any(k.startswith("trunk.") for k in st):
            from mom_ppo import ActorCritic
            base = Net(len(self.mean), len(self.actions) - self.n_macro, tuple(ck["hidden"]))
            self.model = ActorCritic(base, self.n_macro, self.settle); self.model.load_state_dict(st, strict=False); self.model.eval()   # strict=False: older checkpoints lack the prior buffer
            self.fwd = lambda x: self.model(x)[0]
        else:
            self.model = Net(len(self.mean), len(self.actions), tuple(ck["hidden"])); self.model.load_state_dict(st); self.model.eval()
            self.fwd = self.model
        self.sample, self.rng = sample, np.random.default_rng(seed)

    def act(self, obs, mask):
        x = torch.as_tensor((np.asarray(obs, dtype=np.float32) - self.mean) / self.std)[None]
        with torch.no_grad():
            z = self.fwd(x)[0].numpy()
        z[~np.asarray(mask, dtype=bool)] = -1e9
        if not self.sample:
            return int(np.argmax(z))
        p = np.exp(z - z.max()); p /= p.sum()
        return int(self.rng.choice(len(p), p=p))


def run_env(i, host, port, policy, steps, seed, label, trace_dir=None, grammar=False, canonical=True, macros=False, settle=False):
    rng = random.Random(seed + i)
    env = MomFieldEnv(host, port, max_episode_steps=steps, connect_timeout=600.0, grammar=grammar, canonical=canonical, macros=macros, settle=settle)   # /* CLAUDE 2026-12-11 */
    obs, info = env.reset(); t0 = time.time(); total = 0.0; raw = {}; last_gc = ""
    tr = open(os.path.join(trace_dir, "%s_env%d.tsv" % (label, i)), "w") if trace_dir else None
    if tr: tr.write("step\tturn\tscreen\tnvis\th_cities\taction\treward\tfield\tsite\tsite_vis\texplored\tsettlers\n")   # /* CLAUDE 2026-12-14 evening */ 4 diagnostic columns
    for s in range(steps):
        a = policy.act(obs, info["action_mask"]) if policy else int(rng.choice(np.flatnonzero(info["action_mask"])))
        raw0 = info.get("raw", {}); fields_before = list(env.fields)
        obs, r, term, trunc, info = env.step(a); total += r; raw = info.get("raw", raw)
        if parse_gc(raw.get("gc", "")): last_gc = raw.get("gc")          # /* CLAUDE 2026-12-11 */ the last plausible city record (the final tick may be a flicker)
        if tr:
            name = env.actions[a]; rect = ""
            if name.startswith("field:") or name.startswith("rfield:"):
                k = int(name.split(":")[1]) - 1
                if 0 <= k < len(fields_before): rect = "%d,%d-%d,%d t%d hk%d" % fields_before[k][:6]
            elif name.startswith("prod:") or name == "settle":
                rect = info.get("macro", "")                                   # /* CLAUDE 2026-12-11 */ what the macro did
            tr.write("%d\t%s\t%s\t%s\t%s\t%s\t%.3f\t%s\t%s\t%s\t%s\t%s\n" % (s, raw0.get("turn"), raw0.get("screen"), raw0.get("nvis"), raw0.get("h_cities"), name, r, rect,
                     0 if raw0.get("site", "-") == "-" else 1, raw0.get("site_vis", ""), raw0.get("g_explored", ""), raw0.get("g_settlers", "")))
        if term or trunc or info.get("disconnected"):
            break
    if tr: tr.close()
    env.close()
    gc = parse_gc(last_gc or raw.get("gc", ""))         # /* CLAUDE 2026-12-10 */ the goal numbers at the end, and what the reward paid for
    paid = {k: v for k, v in env.best.get("_paid", {}).items() if k != "step"}
    return {"env": i, "label": label, "steps": s + 1, "turn": int(float(raw.get("turn", 0) or 0)), "cities": int(float(raw.get("h_cities", 0) or 0)),
            "cap_pop": int(float(raw.get("cap_pop", 0) or 0)), "reward": total, "defeated": int(float(raw.get("defeated", 0) or 0)),
            "secs": time.time() - t0, "unstick": int(info.get("unstick", 0)),
            "pop": sum(c["pop"] for c in gc.values()), "buildings": sum(bin(c["bmask"]).count("1") for c in gc.values()), "prod": sum(c["prod"] for c in gc.values()),
            "heroes": int(float(raw.get("g_heroes", 0) or 0)), "spells": int(float(raw.get("g_spells", 0) or 0)),
            "paid": " ".join("%s=%.1f" % (k, v) for k, v in sorted(paid.items()))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--envs", type=int, default=4); ap.add_argument("--host", default="127.0.0.1"); ap.add_argument("--port0", type=int, default=8650)
    ap.add_argument("--policy", default=None, help="bc_field.pt or a PPO checkpoint; none = random masked policy")
    ap.add_argument("--sample", action="store_true"); ap.add_argument("--steps", type=int, default=3000); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--label", default=None); ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "experiments", "rl", "eval.tsv"))
    ap.add_argument("--trace-dir", default=os.path.join(os.path.dirname(__file__), "..", "experiments", "rl", "traces"), help="per-env step traces (TSV)")
    ap.add_argument("--grammar", action="store_true", help="UI-grammar mask: Production OK only after a row press")
    ap.add_argument("--table-order", action="store_true", help="field indices in the game's table order (clones before pay5)")
    ap.add_argument("--macros", action="store_true", help="prod:* macro actions in the env (implied by a macro checkpoint)")   # /* CLAUDE 2026-12-11 */
    a = ap.parse_args()
    if a.trace_dir: os.makedirs(a.trace_dir, exist_ok=True)
    pol = CkptPolicy(a.policy, a.sample, a.seed) if a.policy else None
    settle = bool(pol and pol.settle)                                             # /* CLAUDE 2026-12-11 */
    macros = a.macros or bool(pol and pol.n_macro - (1 if settle else 0) > 0)
    label = a.label or (os.path.basename(a.policy) if a.policy else "random")
    with concurrent.futures.ThreadPoolExecutor(a.envs) as pool:
        rows = list(pool.map(lambda i: run_env(i, a.host, a.port0 + i, pol, a.steps, a.seed, label, a.trace_dir, a.grammar, not a.table_order, macros, settle), range(a.envs)))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    new = not os.path.exists(a.out)
    with open(a.out, "a") as fh:
        if new: fh.write("label\tenv\tsteps\tturn\tcities\tcap_pop\treward\tdefeated\tsecs\tunstick\tpop\tbuildings\tprod\theroes\tspells\tpaid\n")
        for r in rows:
            fh.write("%s\t%d\t%d\t%d\t%d\t%d\t%.3f\t%d\t%.0f\t%d\t%d\t%d\t%d\t%d\t%d\t%s\n" % (r["label"], r["env"], r["steps"], r["turn"], r["cities"], r["cap_pop"], r["reward"],
                     r["defeated"], r["secs"], r["unstick"], r["pop"], r["buildings"], r["prod"], r["heroes"], r["spells"], r["paid"]))   # /* CLAUDE 2026-12-10 */ goal columns
            print("env %d: %d decisions -> turn %d, cities %d, cap pop %d, buildings %d, prod %d, heroes %d, spells %d, reward %.3f, defeated %d, unstick %d, %.0f s (%.1f dec/s) | paid %s" % (
                r["env"], r["steps"], r["turn"], r["cities"], r["cap_pop"], r["buildings"], r["prod"], r["heroes"], r["spells"], r["reward"], r["defeated"], r["unstick"], r["secs"], r["steps"] / max(1e-6, r["secs"]), r["paid"]))
    print("%s: mean turn %.1f, mean cities %.2f, mean reward %.3f over %d envs" % (
        label, np.mean([r["turn"] for r in rows]), np.mean([r["cities"] for r in rows]), np.mean([r["reward"] for r in rows]), len(rows)))


if __name__ == "__main__":
    main()
