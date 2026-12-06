"""Tool paths for Project Chimera. Import from scripts to get canonical paths."""

from pathlib import Path

# Tool paths (Windows)
GODOT_EXE = Path(r"C:\Users\aditya\Desktop\Godot_v4.7-stable_win64.exe")
GODOT_CONSOLE_EXE = Path(r"C:\Users\aditya\Desktop\Godot_v4.7-stable_win64_console.exe")
BLENDER_EXE = Path(r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe")

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
GODOT_PROJECT = PROJECT_ROOT / "godot"
AI_SERVER = PROJECT_ROOT / "ai-server"
ASSET_DUMP = PROJECT_ROOT / "asset dump"


def verify_tools():
    """Check that required tools are installed."""
    issues = []
    if not GODOT_EXE.exists():
        issues.append(f"Godot not found: {GODOT_EXE}")
    if not BLENDER_EXE.exists():
        issues.append(f"Blender not found: {BLENDER_EXE}")
    if not GODOT_PROJECT.exists():
        issues.append(f"Godot project not found: {GODOT_PROJECT}")
    return issues


if __name__ == "__main__":
    issues = verify_tools()
    if issues:
        print("Issues found:")
        for issue in issues:
            print(f"  - {issue}")
    else:
        print("All tools found:")
        print(f"  Godot:   {GODOT_EXE}")
        print(f"  Blender: {BLENDER_EXE}")
        print(f"  Project: {GODOT_PROJECT}")
