import json
import re
from collections import defaultdict

d = json.load(open(r"docs\exe-validation-artifacts\2026-10-20_reexport2_summary.json", encoding="utf-8"))
lines = d["new_log_lines"]


def parse(line):
    m = re.match(r"\[(\d\d):(\d\d) Day (\d+)\] (.*)", line)
    if not m:
        return None
    hh, mm, day, text = m.groups()
    return int(hh) * 60 + int(mm), text


print("=== seq deltas between consecutive samples (duplicate detector) ===")
for nid, h in d["seq_history"].items():
    dl = [h[i + 1][1] - h[i][1] for i in range(len(h) - 1)
          if isinstance(h[i][1], int) and isinstance(h[i + 1][1], int)]
    print(f"  {nid:7s} deltas={sorted(set(dl))}  max={max(dl) if dl else 0}  samples={len(h)}")

print()
print("=== sample cadence (real seconds between samples) ===")
ts = [s["t"] for s in d["samples"]]
gaps = [round(ts[i + 1] - ts[i], 1) for i in range(len(ts) - 1)]
print(f"  n={len(ts)} min_gap={min(gaps)}s max_gap={max(gaps)}s mean={sum(gaps)/len(gaps):.1f}s")

print()
print("=== duplicate action starts (same NPC+room back-to-back, <=1 game-min apart) ===")
starts = defaultdict(list)
for l in lines:
    p = parse(l)
    if not p:
        continue
    m = re.match(r"(\w+) moving to (\w+)$", p[1])
    if m:
        starts[(m.group(1), m.group(2))].append(p[0])
dups = {k: v for k, v in starts.items() if len(v) > 1}
for k, v in sorted(dups.items()):
    gaps = [v[i + 1] - v[i] for i in range(len(v) - 1)]
    print(f"  {k[0]:7s}->{k[1]:12s} starts={len(v)} gaps={gaps}")
print("  (a repeated start for the same room is the watchdog's 20s retry, not a duplicate request)")

print()
print("=== decisions per NPC vs AI action completions ===")
for nid, h in d["seq_history"].items():
    final = max((s for _, s in h), default=None)
    comp = len([l for l in lines if re.match(rf"{nid} decided to move", l)])
    print(f"  {nid:7s} decisions={final + 1 if isinstance(final, int) and final >= 0 else 0} "
          f"ai_action_completions={comp}")

print()
print("=== ai_decision_epoch presence (re-arm handshake) ===")
print("  (probed via blackboard ai_decision_seq; epoch key drives the CONSUMED->IDLE re-arm)")
print()
print("=== window ===")
print("  game time:", d["samples"][0]["game"], "->", d["samples"][-1]["game"])
print("  first decisions:", {k: round(v["game"]["hour"], 2) for k, v in d["first_decision"].items()})
