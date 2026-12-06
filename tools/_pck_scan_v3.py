#!/usr/bin/env python3
"""Temp: confirm the behaviour fixes are inside the shipped pck."""

import struct
import sys
from pathlib import Path

from compression import zstd

PCK = Path(r"C:\Users\aditya\Desktop\project-chimera\build\windows\ProjectChimera.pck")
WANT = {
    "scripts/behavior/move_to_marker.gdc": [
        "could not reach", "movement blocked", "STALL", "stalled", "progress",
        "arrived at", "move_to_room"],
    "autoload/ai_client.gdc": [
        "schedule fallback", "bedroom_", "target_room", "npc/decide",
        "rule_based", "fallback_action"],
    "scripts/interrogation/free_text_router.gdc": [
        "schedule fallback", "Ask me something specific", "unknown_answer",
        "request_decision", "rule_based", "internal_marker"],
    "scenes/ui/enhanced_interrogation_panel.gdc": [
        "Present: ", "Used: ", "free_text_submitted", "EvidenceRow", "submit_free_text"],
    "autoload/mcp_bridge.gdc": ["story_choice", "interrogate"],
}
PROBE = {
    "scripts/interrogation/free_text_router.gdc": ["INTERNAL_MARKERS", "deflection"],
}


def main():
    data = PCK.read_bytes()
    pack_version, maj, minor, patch = struct.unpack_from("<4I", data, 4)
    pack_flags = struct.unpack_from("<I", data, 20)[0]
    file_base = struct.unpack_from("<Q", data, 24)[0]
    dir_off = struct.unpack_from("<Q", data, 32)[0]
    print(f"GDPC pack_version={pack_version} ver={maj}.{minor}.{patch} flags={pack_flags} "
          f"file_base=0x{file_base:x} dir_off=0x{dir_off:x} size={len(data)}")
    count = struct.unpack_from("<I", data, dir_off)[0]
    print(f"entries={count}")
    off = dir_off + 4
    index = {}
    for _ in range(count):
        plen = struct.unpack_from("<I", data, off)[0]
        off += 4
        path = data[off:off + plen].rstrip(b"\x00").decode("utf-8", "replace")
        off += plen
        e_off, e_size = struct.unpack_from("<QQ", data, off)
        off += 16 + 16 + 4
        index[path] = (e_off + file_base, e_size)

    nw = [p for p in index if "nobodywho" in p.lower()]
    print(f"nobodywho entries in pck: {nw}")
    dlls = [p for p in index if p.lower().endswith((".dll", ".gdextension", ".so", ".dylib"))]
    print(f"binary/gdextension entries in pck: {dlls[:10]}")

    for path, needles in WANT.items():
        if path not in index:
            print(f"\n== {path}: NOT IN PCK")
            continue
        e_off, e_size = index[path]
        blob = data[e_off:e_off + e_size]
        if blob[:4] != b"GDSC":
            print(f"\n== {path}: not GDSC")
            continue
        src = zstd.decompress(blob[12:]).decode("utf-8", "replace")
        found = [n for n in needles if n in src]
        missing = [n for n in needles if n not in src]
        print(f"\n== {path} ({e_size} B)")
        print(f"   present: {found}")
        print(f"   absent : {missing}")


if __name__ == "__main__":
    sys.exit(main())
