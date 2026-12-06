from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2] / "godot"
ALLOWED_MISSING = {
    "res://export_presets.cfg",
    "res://models/Llama-3.2-1B-Instruct-Q4_K_M.gguf",
    "res://models/model.gguf",
    "res://qa/captures/",
    "res://shader.gdshader",
    "res://theme.tres",
}

pat = re.compile(r"res://[A-Za-z0-9_./@%$-]+")
missing = set()
for p in ROOT.rglob("*"):
    if not p.is_file() or p.suffix not in {".gd", ".tscn", ".tres", ".godot", ".cfg", ".json"}:
        continue
    try:
        text = p.read_text(errors="ignore")
    except OSError:
        continue
    for ref in pat.findall(text):
        if any(ch in ref for ch in ("%", "$")) or ref.endswith(".uid"):
            continue
        if not (ROOT / ref[6:]).exists():
            missing.add(ref)

unexpected = sorted(missing - ALLOWED_MISSING)
print(f"Project root: {ROOT}")
print(f"Missing res:// refs found: {len(missing)}")
print(f"Unexpected missing refs: {len(unexpected)}")
for ref in unexpected:
    print(f"UNEXPECTED: {ref}")
raise SystemExit(1 if unexpected else 0)
