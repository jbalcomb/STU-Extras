#!/usr/bin/env python3
"""bench_bridge.py -- micro-benchmark of one gym environment's decision latency (2026-12-09).

Connects to a mom-gym-env.lua DOSBox on --port and times four kinds of decision, host wall-clock per decision:
  noop     : one bridge tick (the floor)
  press    : the Overland's Spells button (hotkey S) -> the Spellbook; checks the screen actually changed
  esc      : key:esc back to the Overland; checks the map field is back
  timeout  : a key the game ignores on the Overland -> the SKIP timeout path
Then a "reset" (load_state back to the episode start) and a second press round, which is the correctness check of the
snapshot restore on the running core (the dynamic core needs its translation cache flushed; see dosbox_lua.cpp).
Appends one TSV row to --out (experiments/perf/bench.tsv). Powered by Claude."""
import argparse, os, statistics, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dosbox_bridge import DosBoxBridge, parse_obs

MAP_FIELD = (0, 20, 239, 199, 12)   # the Overland map field: x1,y1,x2,y2,type -- present only on the Overland


def fields_of(obs):
    """List of (x1,y1,x2,y2,t,hk) in the Lua's table order (1-based index k presses it). Powered by Claude."""
    out = []
    for rec in obs.get("fields", "").split(";"):
        p = rec.split(",")
        if len(p) >= 6:
            try: out.append(tuple(int(float(v)) for v in p[:6]))
            except ValueError: pass
    return out


def on_overland(obs):
    return any(f[:5] == MAP_FIELD for f in fields_of(obs))


def spells_index(obs):
    for k, f in enumerate(fields_of(obs), 1):
        if f[5] == 83: return k
    return None


def ignored_key(obs):
    """A letter that is neither a visible nor a hidden hotkey on this screen. Powered by Claude."""
    used = set(f[5] for f in fields_of(obs))
    used |= set(int(v) for v in obs.get("hidden", "").split(",") if v.strip().isdigit())
    for c in "zjkxvq":
        if ord(c.upper()) not in used and ord(c) not in used: return c
    return "z"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1"); ap.add_argument("--port", type=int, default=8660)
    ap.add_argument("--label", required=True, help="e.g. normal-100 (core-tickms)")
    ap.add_argument("--noops", type=int, default=50); ap.add_argument("--presses", type=int, default=30); ap.add_argument("--timeouts", type=int, default=20)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "experiments", "perf", "bench.tsv"))
    ap.add_argument("--connect-timeout", type=float, default=600.0)
    ap.add_argument("--quit", action="store_true", help="send quit at the end (the DOSBox exits)")
    a = ap.parse_args()

    b = DosBoxBridge(a.host, a.port, connect_timeout=a.connect_timeout, recv_timeout=600.0)
    t_all = time.time()

    def act(action):
        t = time.time(); b.send_action(action); line = b.recv_obs()
        if line is None: raise RuntimeError("DOSBox closed the bridge")
        return parse_obs(line), (time.time() - t) * 1000.0

    first = parse_obs(b.recv_obs())
    obs, _ = act("reset")                       # start from the episode snapshot like every episode does
    start_turn, start_fields = obs.get("turn"), obs.get("fields")

    def press_round(n):
        """n times: Spells press (expect the Spellbook), esc (expect the Overland). Powered by Claude."""
        nonlocal obs
        p_ms, e_ms, p_ok, e_ok = [], [], 0, 0
        for _ in range(n):
            if not on_overland(obs):
                obs, _ = act("key:esc")
            k = spells_index(obs)
            if k is None:
                obs, _ = act("noop"); continue
            o2, ms = act("field:%d" % k); p_ms.append(ms)
            changed = not on_overland(o2) or o2.get("fields") != obs.get("fields")
            p_ok += int(changed)
            obs = o2
            o3, ms = act("key:esc"); e_ms.append(ms)
            e_ok += int(on_overland(o3))
            obs = o3
        return p_ms, e_ms, p_ok, e_ok

    noop_ms = []
    for _ in range(a.noops):
        obs, ms = act("noop"); noop_ms.append(ms)

    p_ms, e_ms, p_ok, e_ok = press_round(a.presses)

    key = ignored_key(obs)
    to_ms = []
    for _ in range(a.timeouts):
        obs, ms = act("key:%s" % key); to_ms.append(ms)

    # snapshot restore on this core, then presses must still work
    obs, reset_ms = act("reset")
    reset_ok = int(obs.get("turn") == start_turn and obs.get("fields") == start_fields)
    p2_ms, e2_ms, p2_ok, e2_ok = press_round(max(5, a.presses // 3))

    if a.quit:
        try: b.send_action("quit")
        except Exception: pass
    b.close()

    med = lambda xs: statistics.median(xs) if xs else float("nan")
    mean = lambda xs: statistics.fmean(xs) if xs else float("nan")
    row = dict(label=a.label, port=a.port,
               noop_ms=med(noop_ms), press_ms=med(p_ms), esc_ms=med(e_ms), timeout_ms=med(to_ms),
               press_ok="%d/%d" % (p_ok, len(p_ms)), esc_ok="%d/%d" % (e_ok, len(e_ms)),
               reset_ms=reset_ms, reset_ok=reset_ok, press2_ok="%d/%d" % (p2_ok, len(p2_ms)), esc2_ok="%d/%d" % (e2_ok, len(e2_ms)),
               noop_mean=mean(noop_ms), press_mean=mean(p_ms), timeout_mean=mean(to_ms),
               decisions=a.noops + 2 * (len(p_ms) + len(p2_ms)) + a.timeouts + 2, secs=time.time() - t_all, ignored_key=key)
    cols = ["label", "port", "noop_ms", "press_ms", "esc_ms", "timeout_ms", "press_ok", "esc_ok", "reset_ms", "reset_ok", "press2_ok", "esc2_ok",
            "noop_mean", "press_mean", "timeout_mean", "decisions", "secs", "ignored_key"]
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    new = not os.path.exists(a.out)
    with open(a.out, "a") as fh:
        if new: fh.write("\t".join(cols) + "\n")
        fh.write("\t".join(("%.1f" % row[c]) if isinstance(row[c], float) else str(row[c]) for c in cols) + "\n")
    print("%s: noop %.0f ms, press %.0f ms (%s ok), esc %.0f ms (%s ok), timeout %.0f ms, reset %.0f ms ok=%d, after reset press %s esc %s, %d decisions in %.0f s (%.1f dec/s)" % (
        a.label, row["noop_ms"], row["press_ms"], row["press_ok"], row["esc_ms"], row["esc_ok"], row["timeout_ms"], row["reset_ms"], reset_ok,
        row["press2_ok"], row["esc2_ok"], row["decisions"], row["secs"], row["decisions"] / max(1e-6, row["secs"])), flush=True)


if __name__ == "__main__":
    main()
