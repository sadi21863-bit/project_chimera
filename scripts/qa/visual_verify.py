"""LLM verdict layer for visual QA diffs.

Reads diff_report.json from Godot's visual_diff tool and uses Ollama to
classify each FAIL entry as:
  - pass:      legitimate UI change (expected, cosmetic, intentional)
  - fail:      regression / visual bug
  - ambiguous: inconclusive — needs manual review

Outputs visual_verify_report.json with LLM verdicts + reasons.

Usage:
    python scripts/qa/visual_verify.py                     # uses defaults
    python scripts/qa/visual_verify.py --ollama-url http://localhost:11434
    python scripts/qa/visual_verify.py --dry-run           # skip LLM, heuristic only

Requires: httpx (pip install httpx)
"""

from __future__ import annotations

import argparse
import base64
import json
import struct
import sys
import time
from pathlib import Path

try:
    import httpx
except ImportError:
    print("ERROR: httpx not installed — run: pip install httpx")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
GODOT_QA = PROJECT_ROOT / "godot" / "qa"
DIFF_REPORT = GODOT_QA / "diff_report.json"
BASELINE_DIR = GODOT_QA / "baseline"
CAPTURE_DIR = GODOT_QA / "captures"
DIFF_DIR = GODOT_QA / "diffs"
OUTPUT_PATH = GODOT_QA / "visual_verify_report.json"

# ---------------------------------------------------------------------------
# Ollama config
# ---------------------------------------------------------------------------
DEFAULT_OLLAMA_URL = "http://localhost:11434"
DEFAULT_MODEL = "phi3:mini"
DEFAULT_TIMEOUT = 30.0

# ---------------------------------------------------------------------------
# Heuristic thresholds (used for dry-run / fallback)
# ---------------------------------------------------------------------------
HEURISTIC_LARGE_CHANGE_PCT = 5.0   # >5% pixel change → suspicious
HEURISTIC_BRIGHTNESS_SHIFT = 0.15  # >0.15 avg brightness diff → suspicious
HEURISTIC_NO_CHANGE = 0.01         # <0.01% change → trivial/noise


def encode_image_base64(path: Path) -> str | None:
    """Read a PNG file and return base64-encoded string."""
    if not path.exists():
        return None
    data = path.read_bytes()
    return base64.b64encode(data).decode("ascii")


def get_image_dimensions(path: Path) -> tuple[int, int]:
    """Extract width/height from a PNG header without Pillow."""
    if not path.exists():
        return (0, 0)
    with open(path, "rb") as f:
        header = f.read(24)
    if len(header) < 24 or header[:4] != b"\x89PNG":
        return (0, 0)
    w = struct.unpack(">I", header[16:20])[0]
    h = struct.unpack(">I", header[20:24])[0]
    return (w, h)


def heuristic_verdict(entry: dict) -> dict:
    """Classify a diff entry using heuristics only (no LLM)."""
    pct = entry.get("changed_pct", 0.0)
    brightness = entry.get("brightness", 0.0)

    if pct <= HEURISTIC_NO_CHANGE:
        return {
            "verdict": "pass",
            "reason": f"Trivial change ({pct:.4f}%) — likely compression noise or sub-pixel shift",
            "method": "heuristic",
        }
    if pct > HEURISTIC_LARGE_CHANGE_PCT:
        return {
            "verdict": "fail",
            "reason": f"Large change ({pct:.2f}%) — likely regression or broken layout",
            "method": "heuristic",
        }
    if abs(brightness) > HEURISTIC_BRIGHTNESS_SHIFT:
        direction = "brighter" if brightness > 0 else "darker"
        return {
            "verdict": "ambiguous",
            "reason": f"Image is significantly {direction} (Δ{abs(brightness):.2f}) — check for broken theme/asset",
            "method": "heuristic",
        }

    return {
        "verdict": "ambiguous",
        "reason": f"Moderate change ({pct:.2f}%) — needs visual inspection",
        "method": "heuristic",
    }


def llm_verdict(entry: dict, ollama_url: str, model: str, timeout: float) -> dict:
    """Use Ollama to classify a diff entry with vision analysis."""
    name = entry.get("name", "unknown")
    pct = entry.get("changed_pct", 0.0)
    bbox = entry.get("changed_bbox", [])
    brightness = entry.get("brightness", 0.0)

    # Load images as base64
    baseline_b64 = encode_image_base64(BASELINE_DIR / name)
    capture_b64 = encode_image_base64(CAPTURE_DIR / name)
    diff_b64 = encode_image_base64(DIFF_DIR / name)

    if not baseline_b64 or not capture_b64:
        return {
            "verdict": "ambiguous",
            "reason": f"Missing images — cannot verify {name}",
            "method": "llm_fallback",
        }

    prompt = f"""You are a visual QA analyst for a Godot game (detective-mystery dormitory simulator called "Project Chimera").

Three images are provided:
1. BASELINE — the known-good screenshot
2. CAPTURE  — the current screenshot
3. DIFF     — red overlay showing changed pixels

Diff report data:
- Screenshot: {name}
- Changed pixels: {pct:.2f}%
- Changed region (bbox x,y,w,h): {bbox}
- Brightness shift: {brightness:+.3f}

Analyze the visual difference and classify it as one of:
- "pass":    The change is intentional/cosmetic (e.g., text update, new UI element, theme tweak, expected animation state)
- "fail":    The change is a regression (e.g., broken layout, missing texture, misaligned element, wrong colors, clipped text)
- "ambiguous": Cannot determine without further investigation

Respond with ONLY valid JSON:
{{"verdict": "pass|fail|ambiguous", "reason": "brief explanation"}}

Be concise — one sentence max for the reason."""

    messages = [
        {
            "role": "user",
            "content": prompt,
            "images": [b64 for b64 in [baseline_b64, capture_b64, diff_b64] if b64],
        }
    ]

    try:
        client = httpx.Client(timeout=timeout)
        response = client.post(
            f"{ollama_url}/api/chat",
            json={"model": model, "messages": messages, "stream": False},
        )
        response.raise_for_status()
        body = response.json()
        raw = body.get("message", {}).get("content", "")

        # Parse JSON from response
        try:
            parsed = json.loads(raw.strip())
        except json.JSONDecodeError:
            import re
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
            else:
                return {
                    "verdict": "ambiguous",
                    "reason": f"LLM returned unparseable response: {raw[:100]}",
                    "method": "llm_parse_error",
                }

        verdict = parsed.get("verdict", "ambiguous")
        reason = parsed.get("reason", "no reason provided")
        if verdict not in ("pass", "fail", "ambiguous"):
            verdict = "ambiguous"
        return {"verdict": verdict, "reason": reason, "method": "ollama"}

    except httpx.ConnectError:
        return {
            "verdict": "ambiguous",
            "reason": f"Ollama not reachable at {ollama_url}",
            "method": "llm_connect_error",
        }
    except httpx.TimeoutException:
        return {
            "verdict": "ambiguous",
            "reason": f"Ollama timeout after {timeout}s",
            "method": "llm_timeout",
        }
    except Exception as exc:
        return {
            "verdict": "ambiguous",
            "reason": f"LLM error: {exc}",
            "method": "llm_error",
        }


def run(
    ollama_url: str = DEFAULT_OLLAMA_URL,
    model: str = DEFAULT_MODEL,
    timeout: float = DEFAULT_TIMEOUT,
    dry_run: bool = False,
) -> dict:
    """Main verification pipeline."""
    if not DIFF_REPORT.exists():
        print(f"ERROR: {DIFF_REPORT} not found — run visual_diff.gd first")
        sys.exit(1)

    report = json.loads(DIFF_REPORT.read_text(encoding="utf-8"))
    entries = report.get("results", [])

    # Only verify FAIL entries (PASS entries are already good)
    fail_entries = [e for e in entries if e.get("status") == "FAIL"]
    no_baseline = [e for e in entries if e.get("status") == "NO_BASELINE"]

    print(f"VISUAL_VERIFY: {len(entries)} total entries, {len(fail_entries)} FAIL to verify")
    if not fail_entries:
        print("VISUAL_VERIFY: nothing to verify — all PASS")
        verdicts = []
    else:
        verdicts = []
        for entry in fail_entries:
            name = entry.get("name", "unknown")
            print(f"  Verifying {name} ({entry.get('changed_pct', 0):.2f}% changed)...")

            if dry_run:
                result = heuristic_verdict(entry)
            else:
                result = llm_verdict(entry, ollama_url, model, timeout)

            verdicts.append({
                "name": name,
                "changed_pct": entry.get("changed_pct", 0),
                "verdict": result["verdict"],
                "reason": result["reason"],
                "method": result["method"],
            })
            print(f"    → {result['verdict'].upper()}: {result['reason']}")

    # Summary counts
    pass_count = sum(1 for v in verdicts if v["verdict"] == "pass")
    fail_count = sum(1 for v in verdicts if v["verdict"] == "fail")
    ambiguous_count = sum(1 for v in verdicts if v["verdict"] == "ambiguous")
    llm_count = sum(1 for v in verdicts if v["method"] == "ollama")
    heuristic_count = sum(1 for v in verdicts if v["method"].startswith("heuristic"))

    output = {
        "tool": "visual_verify",
        "source_report": str(DIFF_REPORT),
        "model": model if not dry_run else "heuristic",
        "dry_run": dry_run,
        "summary": {
            "total_entries": len(entries),
            "pass_auto": len(entries) - len(fail_entries),
            "fail_entries": len(fail_entries),
            "verified_pass": pass_count,
            "verified_fail": fail_count,
            "verified_ambiguous": ambiguous_count,
            "no_baseline": len(no_baseline),
            "llm_calls": llm_count,
            "heuristic_fallbacks": heuristic_count,
        },
        "verdicts": verdicts,
    }

    OUTPUT_PATH.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nVISUAL_VERIFY: report written to {OUTPUT_PATH}")
    print(f"  Auto-PASS: {output['summary']['pass_auto']} | "
          f"Verified PASS: {pass_count} | FAIL: {fail_count} | Ambiguous: {ambiguous_count}")

    return output


def main():
    parser = argparse.ArgumentParser(description="LLM verdict layer for visual QA diffs")
    parser.add_argument("--ollama-url", default=DEFAULT_OLLAMA_URL, help="Ollama API URL")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Ollama model name")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="Request timeout in seconds")
    parser.add_argument("--dry-run", action="store_true", help="Skip LLM, use heuristic analysis only")
    args = parser.parse_args()

    run(
        ollama_url=args.ollama_url,
        model=args.model,
        timeout=args.timeout,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
