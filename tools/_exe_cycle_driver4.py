#!/usr/bin/env python3
"""Part 3 re-validation: second re-export (2026-10-20, behaviour fixes).

Same protocol as Parts 1/2 plus:
  * detection of the move_to_marker stall-watchdog log lines
    ("<npc> could not reach <room> - movement blocked")
  * per-NPC first-decision timestamps (are alex/riley AI-eligible now?)
  * fallback-churn metrics (are NPCs still dragged to bedroom_1?)
  * interrogation-panel probe: evidence/clue strip + free-text question line
"""

import base64
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(r"C:\Users\aditya\Desktop\project-chimera")
EXE = ROOT / "build" / "windows" / "ProjectChimera.exe"
CWD = ROOT / "build" / "windows"
ART = ROOT / "docs" / "exe-validation-artifacts"
UDIR = Path(os.environ["APPDATA"]) / "Godot" / "app_userdata" / "Project Chimera"
REQ = UDIR / "mcp_runtime_req.json"
RES = UDIR / "mcp_runtime_res.json"
GAMELOG = UDIR / "logs" / "godot.log"

TAG = "2026-10-20_reexport2"
POLL_SECONDS = 300
POLL_INTERVAL = 5.0

start_wall = time.time()
t0 = start_wall


def el():
    return round(time.time() - start_wall, 1)


def say(msg):
    print(f"[{el():7.1f}s] {msg}", flush=True)


class Tcp:
    def __init__(self):
        self.sock = None
        self.calls = 0

    def connect(self, timeout_s=150):
        end = time.time() + timeout_s
        while time.time() < end:
            try:
                s = socket.create_connection(("127.0.0.1", 9879), timeout=5)
                s.settimeout(30)
                self.sock = s
                return True
            except OSError:
                time.sleep(1.0)
        return False

    def cmd(self, command, **args):
        if self.sock is None and not self.connect():
            raise ConnectionError("no bridge")
        self.calls += 1
        self.sock.sendall((json.dumps({"command": command, "args": args}) + "\n").encode())
        buf = b""
        while not buf.endswith(b"\n"):
            c = self.sock.recv(65536)
            if not c:
                raise ConnectionError("closed")
            buf += c
        return json.loads(buf.decode(errors="replace"))

    def close(self):
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None


_tcp = Tcp()
_ipc_seq = 0
_ipc_calls = 0
_ipc_badjson = 0


def ipc_once(action, params, timeout=15):
    global _ipc_seq, _ipc_calls, _ipc_badjson
    _ipc_seq += 1
    _ipc_calls += 1
    try:
        RES.unlink(missing_ok=True)
    except OSError:
        pass
    tmp = UDIR / f"mcp_runtime_res.tmp{_ipc_seq}"
    tmp.write_text(json.dumps({"action": action, "params": params}), encoding="utf-8")
    os.replace(tmp, REQ)
    end = time.time() + timeout
    while time.time() < end:
        if RES.exists():
            try:
                data = json.loads(RES.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                time.sleep(0.05)
                continue
            try:
                REQ.unlink(missing_ok=True)
            except OSError:
                pass
            if isinstance(data, dict) and str(data.get("error", "")).startswith("bad request json"):
                _ipc_badjson += 1
            return data
        time.sleep(0.04)
    return {"error": "ipc timeout"}


def ipc(action, params, attempts=3, timeout=15):
    last = None
    for _ in range(attempts):
        last = ipc_once(action, params, timeout=timeout)
        if not (isinstance(last, dict) and last.get("error")):
            return last
        time.sleep(0.08)
    return last


def expr(code):
    # short timeout: a malformed Expression must not stall the probe
    r = ipc("execute_script", {"code": code}, attempts=2, timeout=6)
    if isinstance(r, dict) and "result" in r:
        return r["result"], None
    return None, str((r or {}).get("error"))[:200]


def plist(raw):
    if raw is None:
        return None
    b = raw[1:-1] if raw.startswith("[") and raw.endswith("]") else raw
    try:
        p = json.loads(f"[{b}]")
        return p if isinstance(p, list) else None
    except (json.JSONDecodeError, ValueError):
        return None


def ipc_ready(timeout_s=150):
    end = time.time() + timeout_s
    while time.time() < end:
        v, _e = expr('str(get_node("/root/EventLog").entries.size())')
        if v is not None:
            return True
        time.sleep(2.0)
    return False


def npc_probe(p):
    n = f'get_node("{p}")'
    code = (
        'str(['
        f'{n}.npc_id, {n}.current_room, {n}._navigating, {n}._action_running, '
        f'{n}.global_position.x, {n}.global_position.y, '
        f'{n}.get_node("BehaviorTree").get_blackboard().get_value("ai_action", "MISSING"), '
        f'{n}.get_node("BehaviorTree").get_blackboard().get_value("ai_source", "MISSING"), '
        f'{n}.get_node("BehaviorTree").get_blackboard().get_value("ai_decision_seq", -2), '
        f'str({n}.get_node("BehaviorTree/RootSelector/AIBranch/RequestAIDecision").get("_state")), '
        f'str({n}.get_node("BehaviorTree/RootSelector/AIBranch/AwaitingAI").get("_cooldown"))'
        '])'
    )
    v, e = expr(code)
    return (plist(v), e) if v is not None else (None, e)


def ai_probe():
    code = (
        'str(['
        'get_node("/root/AIClient").get_mode_label(), '
        'get_node("/root/AIClient").get_mode_short_label(), '
        'get_node("/root/AIClient").server_online, '
        'get_node("/root/AIClient").local_available(), '
        'get_node("/root/AIClient")._queue.size(), '
        'get_node("/root/AIClient")._active, '
        'get_node("/root/AIClient")._requests.size(), '
        'get_node("/root/LocalAI").is_available(), '
        'str(get_node("/root/LocalAI").get("_last_error"))'
        '])'
    )
    v, e = expr(code)
    return (plist(v), e) if v is not None else (None, e)


def log_probe(category):
    v, _e = expr(f'str(get_node("/root/EventLog").get_filtered("{category}"))')
    if v is None:
        return None
    return plist(v) or []


def screenshot(name):
    try:
        r = _tcp.cmd("screenshot")
    except Exception as ex:  # noqa: BLE001
        say(f"SCREENSHOT EXC {name}: {ex}")
        return False
    if r.get("ok") and r.get("data"):
        (ART / name).write_bytes(base64.b64decode(r["data"]))
        say(f"SCREENSHOT ok {name} ({r.get('size_bytes')} B)")
        return True
    say(f"SCREENSHOT FAIL {name}: {str(r)[:100]}")
    return False


def ui_probe():
    """Interrogation panel: clue strip + free-text question line.

    NOTE: Godot's Expression class accepts ONE expression only - no statements.
    Every probe below is therefore a single expression (arrays + ternaries).
    """
    out = {}
    panel_expr = 'get_tree().current_scene.find_child("InterrogationPanel", true, false)'
    v, e = expr(f'str({panel_expr})')
    out["panel_lookup"] = v if v is not None else e
    if not v or v in ("<null>", "null", "None"):
        return out

    # discover a clue that implicates alex so the evidence strip has content
    out["examine"] = _tcp.cmd("examine", clue_id="clue_keys")
    time.sleep(0.5)

    # open the panel for alex (single expression -> method call)
    v, e = expr(
        f'{panel_expr}.open("alex", get_node("/root/Investigation"), get_node("/root/Standing"))')
    out["open"] = v if v is not None else e
    time.sleep(0.8)

    # evidence strip: visibility, button count, clue keys, first button label
    p = 'get_tree().current_scene.find_child("InterrogationPanel", true, false)'
    v, e = expr(
        f'str([{p}.get_node("Panel/VBox/EvidenceRow").visible, '
        f'{p}.get_node("Panel/VBox/EvidenceRow/EvidenceButtons").get_child_count(), '
        f'{p}._evidence_buttons_by_clue.keys(), '
        f'{p}._evidence_buttons_by_clue.get("clue_keys", null).text '
        f'if {p}._evidence_buttons_by_clue.has("clue_keys") else "ABSENT", '
        f'{p}.get_node("Panel/VBox/EvidenceRow/EvidenceLabel").text])')
    out["evidence_strip"] = plist(v) if v is not None else e

    # free-text: set the input via the bridge's set_node_property, then press Submit
    setr = ipc("set_node_property", {
        "node_path": "/root/Main/UI/InterrogationPanel/Panel/VBox/InputRow/Input",
        "property": "text", "value": "Where were you last night?"})
    out["set_input"] = setr
    time.sleep(0.3)
    v, e = expr(
        f'{panel_expr}.get_node("Panel/VBox/InputRow/SubmitButton").pressed.emit()')
    out["submit"] = v if v is not None else e
    for wait in (1.0, 2.0, 2.0):
        time.sleep(wait)
        v, e = expr(f'str({panel_expr}.get_node("Panel/VBox/Response").text)')
        out.setdefault("response_samples", []).append(v if v is not None else e)
    v, e = expr(
        'str([get_tree().current_scene.find_child("InterrogationPanel", true, false)'
        '.get_node("Panel/VBox/Response").text, '
        'get_tree().current_scene.find_child("InterrogationPanel", true, false)'
        '.get_node("Panel/VBox/EvidenceRow/EvidenceButtons").get_child_count()])')
    out["final_panel"] = plist(v) if v is not None else e
    return out


def main():
    stray = subprocess.run(["tasklist", "/FI", "IMAGENAME eq ProjectChimera.exe"],
                           capture_output=True, text=True).stdout
    if "ProjectChimera.exe" in stray:
        say("ABORT: already running")
        return 2
    if ":9879" in subprocess.run(["netstat", "-ano"], capture_output=True, text=True).stdout:
        say("ABORT: port 9879 bound")
        return 2
    REQ.unlink(missing_ok=True)
    RES.unlink(missing_ok=True)
    log_before = GAMELOG.stat().st_mtime if GAMELOG.exists() else 0

    say(f"Launching {EXE.name}")
    proc = subprocess.Popen([str(EXE)], cwd=str(CWD))
    say(f"pid={proc.pid}")
    summary = {"pid": proc.pid}
    try:
        if not _tcp.connect(timeout_s=150):
            say("ABORT: no TCP bridge")
            return 2
        say("TCP bridge up")
        if not ipc_ready(timeout_s=150):
            say("ABORT: no IPC bridge")
            return 2
        say("IPC bridge up")

        disc = ipc("find_by_script", {"script_path": "res://scenes/npcs/npc.gd"})
        paths = [e["path"] if isinstance(e, dict) else str(e) for e in (disc.get("result") or [])]
        say(f"NPCs: {len(paths)}")

        st0 = _tcp.cmd("get_state")
        ai0, _ = ai_probe()
        log0 = log_probe("all") or []
        say(f"BASELINE state={json.dumps(st0)[:130]}")
        say(f"BASELINE ai={ai0}")
        say(f"BASELINE log_lines={len(log0)}")
        for ln in log0[:8]:
            say(f"   LOG {ln}")

        rr = {"error": "not attempted"}
        for _ in range(40):
            rr = _tcp.cmd("story_choice", is_murder=True)
            if "error" not in rr:
                break
            time.sleep(1.5)
        say(f"STORY_CHOICE {json.dumps(rr)[:100]}")
        time.sleep(3.0)
        st1 = _tcp.cmd("get_state")
        say(f"POST-CHOICE state={json.dumps(st1)[:130]}")
        screenshot(f"{TAG}_01_after_choice.png")

        # ---------------- monitoring window
        known = set(log0)
        seq_hist = {}
        first_decision = {}
        new_lines = []
        samples = []
        loop_end = time.time() + POLL_SECONDS
        n = 0
        while time.time() < loop_end:
            time.sleep(POLL_INTERVAL)
            n += 1
            now = round(time.time() - t0, 2)
            tm = _tcp.cmd("get_time")
            ai, _ = ai_probe()
            npcs = {}
            bits = []
            for p in paths:
                info, err = npc_probe(p)
                if info is None or len(info) < 11:
                    bits.append(f"probe_err({err})")
                    continue
                nid, room, nav, arun, px, py, act, src, seq, lstate, gcool = info[:11]
                npcs[nid] = {"room": room, "nav": nav, "action_running": arun,
                             "x": px, "y": py, "action": str(act)[:70], "source": src,
                             "seq": seq, "leaf_state": lstate, "gate_cd": gcool}
                seq_hist.setdefault(nid, []).append((now, seq))
                if seq not in (-2, "-2", -1) and nid not in first_decision:
                    first_decision[nid] = {"t": now, "game": tm, "seq": seq}
                    say(f"   >>> FIRST DECISION {nid} seq={seq} game={tm}")
                bits.append(f"{nid}[{room} seq={seq} st={lstate} nav={nav} ar={arun} "
                            f"src={str(src)[:8]}]")
            lines = log_probe("all") or []
            new = [ln for ln in lines if ln not in known]
            for ln in new:
                known.add(ln)
                new_lines.append(ln)
            samples.append({"t": now, "game": tm, "ai": ai, "npcs": npcs, "new_log": new})
            say(f"S{n:02d} game={tm.get('day')}/{tm.get('hour')} ai={ai} newlog={len(new)}")
            for ln in new[:5]:
                say(f"   NEW {ln}")
            for b in bits[:6]:
                say(f"   B {b[:150]}")
            if n == 30:
                screenshot(f"{TAG}_02_mid.png")

        # ---------------- UI probe
        say("--- interrogation panel probe ---")
        ui = ui_probe()
        for k, v in ui.items():
            say(f"  UI {k}: {json.dumps(v, ensure_ascii=False)[:400]}")
        screenshot(f"{TAG}_03_interrogation_panel.png")
        time.sleep(1.0)

        # ---------------- final
        aiF, _ = ai_probe()
        final_npcs = {p: npc_probe(p)[0] for p in paths}
        screenshot(f"{TAG}_04_final.png")
        all_final = log_probe("all") or []

        log_lines = []
        log_mtime = 0
        try:
            if GAMELOG.exists():
                log_mtime = GAMELOG.stat().st_mtime
                log_lines = GAMELOG.read_text(encoding="utf-8", errors="replace").splitlines()
                (ART / f"{TAG}_godot.log").write_text("\n".join(log_lines), encoding="utf-8")
        except OSError:
            pass
        err_lines = [ln for ln in log_lines if "ERROR" in ln or "SCRIPT ERROR" in ln]
        gdext_lines = [ln for ln in log_lines
                       if "gdextension" in ln.lower() or "nobodywho" in ln.lower()]
        err_kinds = {}
        for ln in err_lines:
            key = ln[:90]
            err_kinds[key] = err_kinds.get(key, 0) + 1

        summary.update({
            "baseline": {"state": st0, "ai": ai0, "log_lines": len(log0)},
            "post_choice_state": st1,
            "final_ai": aiF,
            "first_decision": first_decision,
            "seq_history": seq_hist,
            "new_log_lines": new_lines,
            "final_npcs": final_npcs,
            "ui_probe": ui,
            "samples": samples,
            "tcp_calls": _tcp.calls,
            "ipc_calls": _ipc_calls,
            "ipc_badjson": _ipc_badjson,
            "game_log": {"mtime": log_mtime, "before_mtime": log_before,
                         "lines": len(log_lines), "errors": err_lines,
                         "error_kinds": err_kinds, "gdextension_lines": gdext_lines},
        })
        (ART / f"{TAG}_summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        print("SUMMARY_JSON:" + json.dumps({
            "final_ai": aiF,
            "first_decision": first_decision,
            "could_not_reach": [l for l in new_lines if "could not reach" in l],
            "ai_actions": [l for l in new_lines if "decided to move" in l][:40],
            "ui": ui,
            "log_errors": err_kinds,
            "gdextension_lines": gdext_lines,
            "ipc_badjson": _ipc_badjson, "ipc_calls": _ipc_calls, "tcp_calls": _tcp.calls,
        }, ensure_ascii=False), flush=True)
        return 0
    finally:
        try:
            if proc.poll() is None:
                subprocess.run(["taskkill", "/F", "/PID", str(proc.pid)], capture_output=True)
                time.sleep(2.0)
        except Exception as e:  # noqa: BLE001
            say(f"kill error: {e}")
        chk = subprocess.run(["tasklist", "/FI", "IMAGENAME eq ProjectChimera.exe"],
                             capture_output=True, text=True).stdout
        say("game killed" if "ProjectChimera.exe" not in chk else "STRAY STILL ALIVE")
        _tcp.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    code = main()
    say(f"DRIVER_EXIT {code}")
    sys.exit(code)
