import json
import re
from collections import defaultdict, Counter

D3 = r"docs\exe-validation-artifacts\2026-10-20_reexport2_summary.json"
D2 = r"docs\exe-validation-artifacts\2026-10-20_rebuild_summary.json"


def load(p):
    return json.load(open(p, encoding="utf-8"))


d3, d2 = load(D3), load(D2)


def parse(line):
    m = re.match(r"\[(\d\d):(\d\d) Day (\d+)\] (.*)", line)
    if not m:
        return None
    hh, mm, day, text = m.groups()
    return int(hh) * 60 + int(mm), text


def metrics(d, label):
    lines = d["new_log_lines"]
    ai = [l for l in lines if "decided to move" in l]
    arr = [l for l in lines if "arrived at" in l]
    cnr = [l for l in lines if "could not reach" in l]
    starts = defaultdict(list)
    for l in lines:
        p = parse(l)
        if not p:
            continue
        t, text = p
        m = re.match(r"(\w+) (?:moving to|could not reach) (\w+)", text)
        if m:
            starts[m.group(1)].append((t, m.group(2)))
    print(f"===== {label} =====")
    print(f"  AI action completions ('decided to move to'): {len(ai)}")
    print(f"  schedule arrivals ('arrived at')        : {len(arr)}")
    print(f"  watchdog aborts ('could not reach')      : {len(cnr)}")
    targets = Counter()
    for l in ai:
        p = parse(l)
        if p:
            m = re.search(r"decided to move to (\w+)", p[1])
            if m:
                targets[m.group(1)] += 1
    print(f"  AI move targets: {dict(targets)}")
    # min gap between AI publishes per NPC
    done = defaultdict(list)
    for l in ai:
        p = parse(l)
        if p:
            m = re.match(r"(\w+) decided to move", p[1])
            if m:
                done[m.group(1)].append(p[0])
    gaps = {}
    for npc, ts in done.items():
        g = [ts[i + 1] - ts[i] for i in range(len(ts) - 1)]
        gaps[npc] = (len(ts), min(g) if g else None, g)
    print(f"  AI publishes per NPC (count, min_gap_game_min): "
          f"{ {k: (v[0], v[1]) for k, v in gaps.items()} }")
    # room transitions
    print("  room transitions:")
    for nid in d["seq_history"]:
        rooms = []
        for s in d["samples"]:
            info = (s.get("npcs") or {}).get(nid)
            if info and (not rooms or rooms[-1][1] != info["room"]):
                rooms.append((s["t"], info["room"]))
        seq = " -> ".join(r for _, r in rooms)
        print(f"    {nid:7s} {seq}")
    # first decision
    print("  first decision (game time):")
    for nid, fd in (d.get("first_decision") or {}).items():
        print(f"    {nid:7s} {fd['game']['hour']:.2f}h")
    # leaf states
    st = Counter()
    for s in d["samples"]:
        for nid, info in (s.get("npcs") or {}).items():
            st[str(info.get("leaf_state"))] += 1
    print(f"  leaf state samples: {dict(st)}")
    # final seq
    print("  final ai_decision_seq: "
          f"{ {n: max((s for _, s in h), default=None) for n, h in d['seq_history'].items()} }")
    # watchdog breakdown
    wb = Counter()
    for l in cnr:
        p = parse(l)
        if p:
            m = re.match(r"(\w+) could not reach (\w+)", p[1])
            if m:
                wb[f"{m.group(1)}->{m.group(2)}"] += 1
    print(f"  watchdog aborts by npc->room: {dict(wb)}")
    return {"ai": len(ai), "arr": len(arr), "cnr": len(cnr), "targets": dict(targets)}


m2 = metrics(d2, "PART 2 (first re-export, 2026-10-20)")
print()
m3 = metrics(d3, "PART 3 (second re-export, 2026-10-20)")
print()
print("===== SIDE-BY-SIDE =====")
for k, label in (("ai", "AI action completions"), ("arr", "schedule arrivals"),
                 ("cnr", "watchdog aborts")):
    print(f"  {label:24s} part2={m2[k]:3d}  part3={m3[k]:3d}")
print(f"  AI move targets           part2={m2['targets']}")
print(f"                           part3={m3['targets']}")
print()
print("===== LOGS =====")
for lbl, d in (("part2", d2), ("part3", d3)):
    gl = d["game_log"]
    print(f"  {lbl}: lines={gl['lines']} errors={len(gl['errors'])} "
          f"gdextension={len(gl['gdextension_lines'])} kinds={list(gl.get('error_kinds', {}).keys())}")
print()
print("===== CHANNELS =====")
for lbl, d in (("part2", d2), ("part3", d3)):
    print(f"  {lbl}: ipc_calls={d['ipc_calls']} badjson={d['ipc_badjson']} tcp_calls={d['tcp_calls']}")
print()
print("===== AI CLIENT (part3 final) =====", d3["final_ai"])
print("===== UI PROBE (part3) =====")
print(json.dumps(d3.get("ui_probe", {}), indent=2, ensure_ascii=False)[:1500])
