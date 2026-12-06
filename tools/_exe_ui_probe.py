#!/usr/bin/env python3
"""Focused probe: interrogation panel clue strip + free-text question line.

Fixes the two mistakes of the previous pass:
  * the panel path is resolved at runtime (get_path()) instead of guessed;
  * every Expression is a SINGLE expression (Godot's Expression has no statements).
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

start = time.time()
_seq = 0


def say(m):
    print(f"[{time.time()-start:6.1f}s] {m}", flush=True)


class Tcp:
    def __init__(self):
        self.sock = None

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
        if self.sock is None:
            self.connect()
        self.sock.sendall((json.dumps({"command": command, "args": args}) + "\n").encode())
        buf = b""
        while not buf.endswith(b"\n"):
            c = self.sock.recv(65536)
            if not c:
                raise ConnectionError("closed")
            buf += c
        return json.loads(buf.decode(errors="replace"))


_tcp = Tcp()


def ipc(action, params, attempts=2, timeout=10):
    global _seq
    last = None
    for _ in range(attempts):
        _seq += 1
        try:
            RES.unlink(missing_ok=True)
        except OSError:
            pass
        tmp = UDIR / f"mcp_runtime_res.tmp{_seq}"
        tmp.write_text(json.dumps({"action": action, "params": params}), encoding="utf-8")
        os.replace(tmp, REQ)
        end = time.time() + timeout
        while time.time() < end:
            if RES.exists():
                try:
                    d = json.loads(RES.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, OSError):
                    time.sleep(0.05)
                    continue
                try:
                    REQ.unlink(missing_ok=True)
                except OSError:
                    pass
                if isinstance(d, dict) and d.get("error"):
                    last = d
                    time.sleep(0.1)
                    continue
                return d
            time.sleep(0.04)
    return last or {"error": "exhausted"}


def expr(code):
    r = ipc("execute_script", {"code": code})
    if isinstance(r, dict) and "result" in r:
        return r["result"]
    return f"ERR:{str((r or {}).get('error'))[:160]}"


def plist(raw):
    if not isinstance(raw, str) or raw.startswith("ERR:"):
        return raw
    b = raw[1:-1] if raw.startswith("[") and raw.endswith("]") else raw
    try:
        p = json.loads(f"[{b}]")
        return p if isinstance(p, list) else raw
    except (json.JSONDecodeError, ValueError):
        return raw


def main():
    if "ProjectChimera.exe" in subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq ProjectChimera.exe"],
            capture_output=True, text=True).stdout:
        say("ABORT already running")
        return 2
    REQ.unlink(missing_ok=True)
    RES.unlink(missing_ok=True)
    proc = subprocess.Popen([str(EXE)], cwd=str(CWD))
    say(f"pid={proc.pid}")
    try:
        if not _tcp.connect(150):
            say("ABORT no bridge")
            return 2
        for _ in range(60):
            v = expr('str(get_node("/root/EventLog").entries.size())')
            if not str(v).startswith("ERR:"):
                break
            time.sleep(2)
        say("bridges up")
        for _ in range(40):
            rr = _tcp.cmd("story_choice", is_murder=True)
            if "error" not in rr:
                break
            time.sleep(1.5)
        say(f"story_choice {json.dumps(rr)[:80]}")
        time.sleep(2.0)

        P = 'get_tree().current_scene.find_child("InterrogationPanel", true, false)'
        path = expr(f'str({P}.get_path())')
        say(f"panel path: {path}")
        if str(path).startswith("ERR:"):
            return 3

        # make sure two clues that implicate alex are discovered
        for c in ("clue_keys", "clue_logbook"):
            say(f"examine {c}: {_tcp.cmd('examine', clue_id=c)}")
        time.sleep(0.5)

        say(f"open: {expr(f'{P}.open(\"alex\", get_node(\"/root/Investigation\"), get_node(\"/root/Standing\"))')}")
        time.sleep(1.0)

        # clue strip: visibility, count, keys, first button label, evidence label
        v = expr(
            f'str([{P}.get_node("Panel/VBox/EvidenceRow").visible, '
            f'{P}.get_node("Panel/VBox/EvidenceRow/EvidenceButtons").get_child_count(), '
            f'{P}._evidence_buttons_by_clue.keys(), '
            f'{P}._evidence_buttons_by_clue.values()[0].text, '
            f'{P}.get_node("Panel/VBox/EvidenceRow/EvidenceLabel").text])')
        say(f"EVIDENCE STRIP: {plist(v)}")

        # free-text through the real UI path
        # NB: the bridge's set_node_property cannot resolve "/root/..." paths
        # (_resolve_node strips one slash and then looks for a child named "root"),
        # so set the LineEdit text with Object.set() through an Expression instead.
        inp = f"{path}/Panel/VBox/InputRow/Input"
        btn = f"{path}/Panel/VBox/InputRow/SubmitButton"
        say(f"response BEFORE submit: {expr(f'str({P}.get_node(\"Panel/VBox/Response\").text)')!r}")
        say(f"set_input: {expr(f'{P}.get_node(\"Panel/VBox/InputRow/Input\").set(\"text\", \"Where were you last night?\")')}")
        time.sleep(0.3)
        say(f"input now: {expr(f'str({P}.get_node(\"Panel/VBox/InputRow/Input\").text)')!r}")
        say(f"press: {expr(f'{P}.get_node(\"Panel/VBox/InputRow/SubmitButton\").pressed.emit()')}")
        for w in (0.5, 1.0, 2.0):
            time.sleep(w)
            say(f"RESPONSE: {expr(f'str({P}.get_node(\"Panel/VBox/Response\").text)')!r}")
        # also read the panel's own log line + the router decision source
        say(f"panel visible: {expr(f'str({P}.visible)')}")
        say(f"panel log: {expr(f'str({P}.get_node(\"Panel/VBox/Response\").text)')}")
        # what the AI client answered for the free-text question (mode-aware path)
        say(f"ai mode: {expr('str(get_node(\"/root/AIClient\").get_mode_label())')}")
        # present evidence (the strip's action) on alex
        say(f"present clue: {expr(f'{P}.present_evidence(\"clue_keys\")')}")
        time.sleep(0.8)
        say(f"RESPONSE after present: {expr(f'str({P}.get_node(\"Panel/VBox/Response\").text)')}")
        say(f"strip after present: {plist(expr(f'str([{P}._evidence_buttons_by_clue.values()[0].text, {P}.get_node(\"Panel/VBox/EvidenceRow/EvidenceButtons\").get_child_count()])'))}")

        r = _tcp.cmd("screenshot")
        if r.get("ok") and r.get("data"):
            (ART / "2026-10-20_reexport2_05_interrogation_panel.png").write_bytes(
                base64.b64decode(r["data"]))
            say("screenshot saved: 2026-10-20_reexport2_05_interrogation_panel.png")
        return 0
    finally:
        try:
            if proc.poll() is None:
                subprocess.run(["taskkill", "/F", "/PID", str(proc.pid)], capture_output=True)
                time.sleep(2)
        except Exception as e:  # noqa: BLE001
            say(f"kill err {e}")
        chk = subprocess.run(["tasklist", "/FI", "IMAGENAME eq ProjectChimera.exe"],
                             capture_output=True, text=True).stdout
        say("game killed" if "ProjectChimera.exe" not in chk else "STRAY")
        try:
            _tcp.sock.close()
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
