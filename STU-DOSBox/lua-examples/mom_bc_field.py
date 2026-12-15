#!/usr/bin/env python3
"""mom_bc_field.py -- behavioural cloning over the field action space (RL milestone 2, 2026-12-08).

Trains an MLP policy on field_dataset.npz (X = MomFieldEnv observations, Y = teacher action index, M = action mask)
with a masked, class-weighted cross-entropy; validates on held-out games; saves bc_field.pt (weights + input
normalisation + action names) that BCPolicy loads for rollouts in MomFieldEnv (mom_field_env.py --policy).
Usage: mom_bc_field.py --data ../experiments/bc/field_dataset.npz --out ../experiments/bc/bc_field.pt --epochs 6
Powered by Claude."""
import argparse, collections, json, os, time

import numpy as np
import torch
import torch.nn as nn


class Net(nn.Module):
    def __init__(self, d_in, n_act, hidden=(512, 256)):
        super().__init__()
        layers, d = [], d_in
        for h in hidden:
            layers += [nn.Linear(d, h), nn.ReLU(), nn.Dropout(0.1)]; d = h
        layers.append(nn.Linear(d, n_act))
        self.net = nn.Sequential(*layers)

    def forward(self, x):
        return self.net(x)


def pad_checkpoint(ck, d_env, insert_at, first_key=None):
    """/* CLAUDE 2026-12-14 */ A clone trained on a shorter observation (2178) gets zero columns at insert_at in its first layer
    so a new input (site_vis) changes nothing until training moves it; mean 0 / std 1 there. Returns a new ck dict. Powered by Claude."""
    import torch
    d_ck = len(ck["mean"])
    if d_env <= d_ck:
        return ck
    extra = d_env - d_ck
    st = dict(ck["state"])
    key = first_key or next(k for k in st if k.endswith("0.weight") and st[k].dim() == 2 and st[k].shape[1] == d_ck)
    w = st[key]
    st[key] = torch.cat([w[:, :insert_at], torch.zeros(w.shape[0], extra, dtype=w.dtype), w[:, insert_at:]], 1)
    mean = torch.as_tensor(ck["mean"]); std = torch.as_tensor(ck["std"])
    mean = torch.cat([mean[:insert_at], torch.zeros(extra, dtype=mean.dtype), mean[insert_at:]])
    std = torch.cat([std[:insert_at], torch.ones(extra, dtype=std.dtype), std[insert_at:]])
    out = dict(ck); out["state"] = st; out["mean"] = mean; out["std"] = std
    return out


class BCPolicy(object):
    """Loads bc_field.pt; act(obs, mask) -> action index (argmax of the masked logits, or a sample). Powered by Claude."""

    def __init__(self, path, sample=False, temperature=1.0, seed=0):
        ck = torch.load(path, map_location="cpu", weights_only=False)
        self.mean, self.std, self.actions = ck["mean"], ck["std"], ck["actions"]
        self.net = Net(len(self.mean), len(self.actions), tuple(ck["hidden"])); self.net.load_state_dict(ck["state"]); self.net.eval()
        self.sample, self.temperature, self.rng = sample, temperature, np.random.default_rng(seed)

    def logits(self, obs, mask):
        x = torch.as_tensor((np.asarray(obs, dtype=np.float32) - self.mean) / self.std)[None]
        with torch.no_grad():
            z = self.net(x)[0].numpy()
        z[~np.asarray(mask, dtype=bool)] = -1e9
        return z

    def act(self, obs, mask):
        z = self.logits(obs, mask)
        if not self.sample:
            return int(np.argmax(z))
        p = np.exp((z - z.max()) / self.temperature); p /= p.sum()
        return int(self.rng.choice(len(p), p=p))


def accuracy(net, X, Y, M, mean, std, bs=8192):
    net.eval(); hit = hit_act = n_act = 0
    with torch.no_grad():
        for i in range(0, len(Y), bs):
            x = torch.as_tensor((X[i:i + bs].astype(np.float32) - mean) / std)
            z = net(x); z[~torch.as_tensor(M[i:i + bs])] = -1e9
            pred = z.argmax(1).numpy(); y = Y[i:i + bs]
            hit += (pred == y).sum(); act = y > 0; hit_act += (pred[act] == y[act]).sum(); n_act += act.sum()
    net.train()
    return hit / max(1, len(Y)), hit_act / max(1, n_act)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.path.join(os.path.dirname(__file__), "..", "experiments", "bc", "field_dataset.npz"))
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "experiments", "bc", "bc_field.pt"))
    ap.add_argument("--epochs", type=int, default=6); ap.add_argument("--batch", type=int, default=2048)
    ap.add_argument("--lr", type=float, default=1e-3); ap.add_argument("--val-games", type=int, default=3)
    ap.add_argument("--noop-weight", type=float, default=0.3, help="class weight of noop relative to the frequency-balanced weights")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    torch.manual_seed(a.seed); np.random.seed(a.seed)
    z = np.load(a.data); X, Y, M, G = z["X"], z["Y"], z["M"], z["G"]; n_turtle = int(z["n_turtle"])
    meta = json.load(open(a.data.replace(".npz", ".json"))); actions = meta["actions"]
    val_games = set(range(n_turtle - a.val_games, n_turtle))                  # the last turtle games; the human game stays in training
    va = np.isin(G, list(val_games)); tr = ~va
    Xtr = X[tr]; mean = Xtr.astype(np.float32).mean(0); std = Xtr.astype(np.float32).std(0) + 1e-3
    cnt = np.bincount(Y[tr], minlength=len(actions)).astype(np.float64)
    w = np.where(cnt > 0, 1.0 / np.sqrt(np.maximum(cnt, 1)), 0.0); w[0] *= a.noop_weight; w = w / w[w > 0].mean()
    net = Net(X.shape[1], len(actions)); opt = torch.optim.Adam(net.parameters(), lr=a.lr)
    lossf = nn.CrossEntropyLoss(weight=torch.as_tensor(w, dtype=torch.float32))
    idx = np.flatnonzero(tr); print("train rows %d (games %d), val rows %d (games %s), obs dim %d, actions %d" % (
        len(idx), len(set(G[tr].tolist())), int(va.sum()), sorted(val_games), X.shape[1], len(actions)), flush=True)
    t0 = time.time()
    for ep in range(a.epochs):
        np.random.shuffle(idx); tot = 0.0; nb = 0
        for i in range(0, len(idx), a.batch):
            b = idx[i:i + a.batch]
            x = torch.as_tensor((X[b].astype(np.float32) - mean) / std); y = torch.as_tensor(Y[b]); m = torch.as_tensor(M[b])
            zz = net(x); zz = zz.masked_fill(~m, -1e9)
            loss = lossf(zz, y); opt.zero_grad(); loss.backward(); opt.step(); tot += float(loss); nb += 1
        acc_tr = accuracy(net, X[idx[:20000]], Y[idx[:20000]], M[idx[:20000]], mean, std)
        acc_va = accuracy(net, X[va], Y[va], M[va], mean, std)
        print("epoch %d loss %.3f | train all/action acc %.3f/%.3f | val all/action acc %.3f/%.3f | %.0fs" % (
            ep + 1, tot / max(1, nb), acc_tr[0], acc_tr[1], acc_va[0], acc_va[1], time.time() - t0), flush=True)
    torch.save({"state": net.state_dict(), "mean": mean, "std": std, "actions": actions, "hidden": (512, 256), "meta": meta}, a.out)
    # which actions the validation set gets right/wrong (top classes)
    net.eval(); pred = []
    with torch.no_grad():
        for i in range(0, int(va.sum()), 8192):
            x = torch.as_tensor((X[va][i:i + 8192].astype(np.float32) - mean) / std); zz = net(x); zz[~torch.as_tensor(M[va][i:i + 8192])] = -1e9
            pred.extend(zz.argmax(1).numpy().tolist())
    pred = np.asarray(pred); yv = Y[va]
    for k, n in collections.Counter(yv.tolist()).most_common(8):
        sel = yv == k; print("  val class %-10s n=%6d recall %.2f" % (actions[k], n, (pred[sel] == k).mean()))
    print("-> %s" % a.out)


if __name__ == "__main__":
    main()
