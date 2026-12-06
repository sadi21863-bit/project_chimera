# Asset Provenance Audit — Project Chimera

**Date:** 2026-10-20 · **Mode:** read-only research + documentation. No Godot run, no build, no
source/asset edits, no commit, no push.
**Scope:** every file that is currently **untracked in git** and is either an asset
(`godot/assets/**`) or an asset-adjacent artifact (QA captures/diffs, Godot resource files that
bind third-party art, asset documentation).
**Machine-readable companion:** [`docs/assets-manifest.json`](./assets-manifest.json) — one entry per
file with `{path, bytes, category, pack, license, license_evidence, generator, commit_recommendation}`.

Source of truth for the research question: `docs/roadmap-research/art.md` §1.10, §2.1
("Audit licensed/CC0 asset provenance …"), §3.1 gap **G8**, and build-list ticket **P1**.

---

## 1. Headline numbers

| Fact | Value |
|---|---|
| Untracked files under `godot/assets/` | **2,045** |
| Audit scope total (assets + asset-adjacent) | **2,073 files / 373.98 MiB** (392,144,290 B) |
| All untracked files in the repo (any path) | ~10.2k (the count drifts because `tools/**/node_modules` and the MCP server directories are being written concurrently; the `godot/assets/` subset is stable at 2,045) |
| Untracked bytes in the whole repo | ~421 MiB |
| Project-generated | **85 files / 14.99 MiB** |
| Third-party pack | **1,988 files / 358.98 MiB** |
| `commit_now` | 1,297 files / 360.47 MiB |
| `commit_with_attribution` | 220 files / 2.64 MiB |
| `hold` | 556 files / 10.87 MiB |
| Third-party packs identified | **11 pack entries across 10 distinct packs** (5 Kenney, 2 Quaternius, 2 PIPOYA, 1 Bitglow; the Kenney Furniture Pack contributes two directory entries) |
| Licence files found inside `godot/assets/` | **5** (4 Kenney + 1 Quaternius) |
| Licence files found outside git (gitignored `asset dump/`) | 6 |

> **Correction to the research doc.** `docs/roadmap-research/art.md` §1.10 says "roughly 199
> untracked entries". That number is the **directory-collapsed** `git status --porcelain` count
> (Git prints one line per untracked *directory*). Enumerated with
> `git ls-files --others --exclude-standard -z` the real file count under `godot/assets/` is
> **2,045**, not 199. The gap is an order of magnitude larger than the research recorded.

### The problem is bigger than assets

A fresh clone of `main` does not merely lose props. **33 untracked *source* files** are referenced
by tracked files and are missing from git — including all 8 autoloads registered in
`godot/project.godot` (`effects.gd`, `evidence_quality.gd`, `mcp_bridge.gd`, `music_manager.gd`,
`notebook.gd`, `npc_relationships.gd`, `scheduled_events.gd`, `tutorial.gd`) and 13 UI scenes
referenced by the tracked `godot/scenes/main.tscn`. **The game does not boot from a clean
checkout.** Those are outside this audit's file scope but are listed in
`assets-manifest.json → untracked_non_asset_blockers` and must be committed in the same
`P1` change-set.

---

## 2. The two asset manifests that already exist

There are **two different JSON manifests** in the repo. Both are relevant; both need filling in.

### 2.1 `godot/assets/asset_manifest.json` — the inventory manifest (tracked, 41,962 B, 124 entries)

* **Generator:** `scripts/asset_manifest.py` (`--scan` writes it, `--generate-script` writes the
  loader).
* **Loader:** `godot/scripts/asset_manifest_loader.gd` — **currently untracked** (1,317 lines).
* **Path semantics:** `scripts/asset_manifest.py:19-20` resolves `assets_dir = <project_root>/assets`
  and `manifest_file = <project_root>/assets/asset_manifest.json`. Because the entries are
  relative to `godot/assets/` (the loader prefixes `"res://assets/" + path`), the script must be
  run with `--project-root <repo>/godot` for the paths to line up.
* **Expected shape** (exactly what `scripts/asset_manifest.py:88-111` emits):

```jsonc
{
  "version": "1.0",
  "generated": "2026-08-11T00:36:17.398115",   // ISO-8601 local timestamp
  "project": "Project Chimera",
  "assets": {
    // KEY = path relative to godot/assets/, BACKSLASH separators (e.g. "audio\\ambient_dorm.ogg")
    "audio\\ambient_dorm.ogg": {
      "path":  "audio\\ambient_dorm.ogg",       // same backslash form as the key
      "type":  "audio",                         // textures|audio|models|fonts|tilesets|other
      "size":  274225,                          // bytes
      "hash":  "7b9ea795dda5bcc89d60cea2754d4369", // md5 hex
      "modified": "2026-06-22T23:50:40.124850", // ISO-8601
      "imported": true,                         // does <file>.import exist next to it
      "format":  ".ogg",                        // textures/audio/models only
      "category": "general"                     // textures/audio/models only
    }
  }
}
```

* **Gotchas:** the keys/paths use **backslashes**, and `load_texture()`/`load_audio()` build
  `"res://assets/" + path`, producing mixed-separator res:// strings. It works on Windows but is
  fragile. There is **no `license` / `pack` field** in this schema — adding one requires
  extending `scripts/asset_manifest.py` and regenerating.
* Current type census: `textures` 107, `audio` 10, `other` 7 — i.e. **no `models`, no `fonts`,
  no `tilesets`**, because the whole 3D tree and the tileset `.tres` files were never scanned in.

### 2.2 `godot/assets/prototypes/asset_manifest.json` — the provenance manifest (tracked, 87 lines)

* **This is the manifest the research doc refers to** — the one whose `external_assets` array is
  empty.

```jsonc
{
  "prototype": "archival_cutaway_hero",
  "status": "prototype",
  "art_direction": "Archival Cutaway",
  "runtime": "Godot 4.7.2 2D",
  "source_renderer": "Blender 5.1.2",
  "assets": [
    {
      "id": "room_day",
      "path": "godot/assets/prototypes/archival_cutaway_room_day.png",
      "source": "tools/blender/generate_archival_cutaway_hero.py",
      "license": "Project-owned generated asset",
      "status": "approved-for-prototype"      // approved-for-prototype | live-crestwood-hall | source | spike-only
    }
  ],
  "external_assets": []                        // <-- EMPTY. this is the provenance hole.
}
```

* **Shape expected by a later commit:** each third-party pack gets an `external_assets` entry with
  the same field vocabulary as the `assets[]` entries — `{id, path (or a path prefix/globs),
  source, license, status}` — where `source` is the pack origin (author + URL) and `license` is the
  SPDX-ish license id. `docs/assets-provenance.md` §7 supplies the exact strings.

---

## 3. Inventory by category

| Category | Files | Bytes | Rule that classified them |
|---|---:|---:|---|
| `project-generated` | 85 | 15,356.9 KB (14.99 MiB) | Produced by a script in this repo, or hand-authored SVG/docs in this repo |
| `third-party-pack` | 1,988 | 367,596.5 KB (358.98 MiB) | Copied out of a downloaded pack (Kenney / Quaternius / PIPOYA / Bitglow) |
| **Total** | **2,073** | **392,144,290 B (373.98 MiB)** | |

### 3.1 Project-generated (85 files) — with the generating script for each

| Path | Files | Bytes | Generator |
|---|---:|---:|---|
| `godot/assets/2d/dorm_props/*.png` | 10 | 91.2 KB | `tools/render_glb_sprites.py` (rasterises `godot/assets/3d/dorm/*.glb`, deterministic orthographic iso) |
| `godot/assets/3d/dorm/*.glb` | 10 | 42.4 KB | `tools/blender/generate_chimera_assets.py` |
| `godot/assets/3d/dorm/ASSET_MANIFEST.md` | 1 | 0.5 KB | hand-authored |
| `godot/assets/2d/location_props/*.svg` | 10 | 5.8 KB | hand-authored SVG (consumed by `godot/scripts/ui/prop_visuals.gd:55`) |
| `godot/assets/2d/investigation/*.svg` | 2 | 0.7 KB | hand-authored SVG |
| `godot/assets/ui/portraits/*.svg` | 7 | 7.9 KB | hand-authored SVG (consumed by `godot/scripts/ui/suspect_portrait_factory.gd:5`) |
| `godot/assets/prototypes/archival_cutaway_room_{day,night}.png` | 2 | 2.24 MB | `tools/blender/generate_archival_cutaway_hero.py` |
| `godot/assets/prototypes/archival_dorm_backdrop_{day,night}.png` | 2 | 1.88 MB | `tools/blender/generate_archival_dorm_backdrop.py` |
| `godot/assets/prototypes/archival_cutaway_hero*_capture.png` | 3 | 2.58 MB | `godot/tools/archival_hero_capture.gd` |
| `godot/assets/prototypes/civic_model_spike_capture.png` | 1 | 105.5 KB | `godot/tools/civic_model_capture.gd` |
| `godot/assets/prototypes/archival_characters_preview.png` | 1 | 11.0 KB | `tools/art/generate_archival_characters.py` |
| `godot/qa/captures/*.png` | 10 | 3.26 MB | `tools/run_visual_shots.py` + `godot/tools/visual_capture.gd` |
| `godot/qa/diffs/*.png` | 10 | 3.26 MB | `godot/tools/visual_diff.gd` |
| `godot/qa/visual_verify_report.json` | 1 | 0.4 KB | `godot/tools/visual_qa.gd` |
| `godot/resources/tilesets/campus_grass_b64.txt` | 1 | 16.0 KB | hand-authored base64 blob — **no generator in repo and referenced by nothing** |
| `godot/assets/{2d,3d,textures,fonts}/README.md` | 4 | 7.2 KB | hand-authored |
| `godot/assets/audio/README_CHIMERA_AUDIO_PASS.md` | 1 | 0.6 KB | hand-authored |
| `godot/README_ENVIRONMENTAL_PASS.md`, `README_ASSET_PASS.md`, `CONSOLIDATED_BUILD.md`, `asset_montage.png` | 4 | 109.9 KB | hand-authored |

**Notes on reproducibility**
* `godot/assets/prototypes/archival_dorm_backdrop_{day,night}_inked.png` and
  `archival_cutaway_room_{day,night}_inked.png` are **already tracked** (6 tracked files in
  `godot/assets/prototypes/`). The *raw* renders in the same folder are not — so the tracked
  inked plates currently have no tracked source render.
* `tools/render_glb_sprites.py` is byte-reproducible (fixed iso matrix, camera-aligned face sort),
  so the 10 dorm prop PNGs can be regenerated exactly.
* The 3 ambient WAVs are classified project-generated **by assertion only** (§6, HOLD-3).

---

## 4. Licence evidence actually found

Nothing below is inferred. Every "in repo" row is a file that exists on disk under
`godot/assets/`; every "outside repo" row is a file in the gitignored `asset dump/` tree
(`.gitignore` line: `# Raw downloaded CC0 asset packs (source zips, not project content …` →
`/asset dump/`).

### 4.1 Licence files located

| # | File | Location | Licence | In git? |
|---|---|---|---|---|
| E1 | `godot/assets/2d/kenney_animals/License.txt` | inside the pack folder | "Animal pack by Kenney Vleugels for Kenney (www.kenney.nl) — License (Creative Commons Zero, CC0) … Credit (Kenney or www.kenney.nl) would be nice but is not mandatory." | **No** (untracked) |
| E2 | `godot/assets/2d/kenney_icons/license.txt` | inside the pack folder | "Game icon pack by Kenney Vleugels (www.kenney.nl) — License (CC0) … Credit … not mandatory." | **No** (untracked) |
| E3 | `godot/assets/2d/kenney_suburban/License.txt` | inside the pack folder | "City Kit Suburban (1.0) — Created/distributed by Kenney (www.kenney.nl) — License: (Creative Commons Zero, CC0) …" | **No** (untracked) |
| E4 | `godot/assets/3d/ultimate_characters/Ultimate Animated Character Pack - Nov 2019/License.txt` | inside the pack folder | "LowPoly Models by @Quaternius … License: CC0 1.0 Universal (CC0 1.0) Public Domain Dedication" | **No** (untracked) |
| E5 | `godot/assets/audio/LICENSE_kenney_rpg_audio.txt` | inside the audio folder | "RPG Audio by Kenney Vleugels (Kenney.nl) — License (Creative Commons Zero, CC0) …" | tracked (audio folder is tracked) |
| E6 | `asset dump/free-packs/kenney_furniture_kit.zip` → `License.txt` | source archive, gitignored | "Furniture Pack (1.0) Exclusive — Created/distributed by Kenney (www.kenney.nl) — License: (Creative Commons Zero, CC0) …" | **No — outside git** |
| E7 | `asset dump/free-packs/extracted/kenney_roguelike_indoor/License.txt` | source tree, gitignored | "Roguelike Indoor pack by Kenney Vleugels for Kenney (www.kenney.nl) — License (Creative Commons Zero, CC0) …" | **No — outside git** |
| E8 | `asset dump/free-packs/extracted/ultimate_house_interior/Ultimate House Interior Pack - June 2020/License.txt` | source tree, gitignored | "LowPoly Models by @Quaternius … License: CC0 1.0 Universal (CC0 1.0)" | **No — outside git** |
| E9 | `asset dump/free-packs/extracted/pixelinterior_{BR_v1.1,LRK_v1.1,BA_v1.0}/license.txt` | source tree, gitignored (3 identical files, md5 `702179cd…`) | "Bitglow Asset Pack – License. Copyright (c) 2025 Bitglow … **You may NOT: Resell the assets … Redistribute the assets as standalone files … Include the assets in another asset pack or resource pack … Share the files with others outside your project team.**" | **No — outside git** |
| E10 | `asset dump/free-packs/pipoya_page.html` | itch.io page capture, gitignored | "**License** — For commercial or personal use. Use and edit freely. **Not redistribute or resell this assets.** It can be used for game development and other productions." (page title: "FREE RPG Tileset 32x32 by Pipoya") | **No — outside git** |
| E11 | `asset dump/free-packs/extracted/chrome-district/LICENSE` | source tree, gitignored | "CC0 1.0 Universal" — *pack is NOT imported into `godot/assets/`; no files to commit* | n/a |

### 4.2 Pack-level summary

| Pack | Files | Bytes | Licence | Evidence | Recommendation |
|---|---:|---:|---|---|---|
| Kenney Furniture Pack (1.0) Exclusive — `godot/assets/2d/kenney_furniture/` | 112 | 262.9 KB | CC0 1.0 | E6 (outside repo) | `commit_with_attribution` |
| Kenney Furniture Pack (1.0) Exclusive, Topdown spritesheets — `godot/assets/2d/furniture_spritesheets/` | 12 | 240.1 KB | CC0 1.0 | E6 (outside repo) | `commit_with_attribution` |
| Kenney Animal Pack — `godot/assets/2d/kenney_animals/` | 116 | 1,507.5 KB | CC0 1.0 | E1 (in repo folder) | `commit_now` |
| Kenney Game Icons — `godot/assets/2d/kenney_icons/` | 434 | 3,975.3 KB | CC0 1.0 | E2 (in repo folder) | `commit_now` |
| Kenney City Kit Suburban (1.0) — `godot/assets/2d/kenney_suburban/` | 402 | 6,490.6 KB | CC0 1.0 | E3 (in repo folder) | `commit_now` |
| Kenney Roguelike Indoor — `godot/assets/2d/kenney_indoor/` | 3 | 38.8 KB | CC0 1.0 | E7 (outside repo) | `commit_with_attribution` |
| Quaternius Ultimate House Interior Pack (June 2020) — `godot/assets/3d/house_interior/` | 93 | 2,164.3 KB | CC0 1.0 | E8 (outside repo) | `commit_with_attribution` |
| Quaternius Ultimate Animated Character Pack (Nov 2019) — `godot/assets/3d/ultimate_characters/` | 264 | **335.29 MiB** | CC0 1.0 | E4 (in repo folder) | `commit_now` — **but see the size warning in §5** |
| PIPOYA Free RPG Character Sprites 32x32 — `godot/assets/2d/pipoya_characters/` | 386 | 1,310.8 KB | itch.io custom — **no redistribution** | E10 (outside repo, tileset page) | **`hold`** |
| PIPOYA RPG Tileset 32x32 — `godot/assets/2d/pipoya_tileset/` + `godot/assets/tilesets/pipoya/` | 154 | 8,165.3 KB | itch.io custom — **no redistribution** | E10 (outside repo) | **`hold`** |
| Bitglow Pixel Interior (BR v1.1 / LRK v1.1 / BA v1.0) — `godot/assets/furniture/` | 12 | 100.3 KB | Bitglow Asset License — **no standalone redistribution** | E9 (outside repo) | **`hold`** |

**No licence evidence in repo** — the following packs have **no** licence/attribution file anywhere
under `godot/assets/`, and their licence text exists only in the gitignored `asset dump/`:

* `Kenney Furniture Pack (1.0) Exclusive` (both copies) → look up `Kenney Furniture Pack (1.0) Exclusive` — CC0 confirmed in E6.
* `Kenney Roguelike Indoor` → CC0 confirmed in E7.
* `Quaternius Ultimate House Interior Pack (June 2020)` → CC0 confirmed in E8.
* `PIPOYA Free RPG Character Sprites 32x32` → **terms NOT captured for this exact pack.** E10 is the
  *tileset* page. The character-sprites page (`pipoya.itch.io/pipoya-free-rpg-character-sprites-32x32`,
  recorded in `scripts/download_itch.py:14`) was never captured locally — look it up before use.
* `PIPOYA RPG Tileset 32x32` → look up `pipoya.itch.io/pipoya-rpg-tileset-32x32` — **not CC0**
  ("Not redistribute or resell").
* `Bitglow Pixel Interior` → look up `bitglow.itch.io/pixelinterior-{livingroomkitchen,bedroom,bathroom}`
  (URLs in `scripts/download_itch.py:11-13`) — **proprietary, redistribution prohibited**.

---

## 5. Recommended commit batches

Ordered so that the earliest batch already makes a fresh clone render the campus / courtyard /
bedroom props. Sizes are the exact byte totals from the manifest.

| # | Batch | Files | Size | What it unblocks |
|---|---|---:|---:|---|
| **B0** | **Untracked source files** (out of asset scope but blocking): 8 autoloads + 13 UI scenes + 4 dorm scenes + 9 scripts/tools | 33+ | ~130 KB | The game **boots**. Without this nothing renders regardless of assets. |
| **B1** | Project-generated runtime assets: `2d/dorm_props/`, `3d/dorm/`, `2d/location_props/`, `ui/portraits/`, `2d/investigation/`, `prototypes/*.png`, `resources/tilesets/campus_grass_b64.txt` | 50 | **6.85 MiB** | Bedroom props, all 10 location props, all 7 suspect portraits, the prototype plates, and the source renders for the already-tracked inked Crestwood plates. |
| **B2** | Kenney Furniture Pack (CC0) — `2d/kenney_furniture/` + `2d/furniture_spritesheets/` **+ copy `License.txt` in from the source zip + CREDITS entry** | 124 (+1) | **0.49 MiB** | `courtyard.tscn` (bench, benchCushion, bear), `bar.tscn`, `library.tscn`, `hospital.tscn`, `server_room.tscn` — **the 14 assets that tracked scenes reference today**. |
| **B3** | Kenney Roguelike Indoor (CC0) — `2d/kenney_indoor/` + `resources/tilesets/kenney_indoor.tres` **+ copy `License.txt` in + CREDITS entry** | 4 (+1) | **0.04 MiB** | The dorm room builder path (`godot/scripts/dorm/dorm_room_builder.gd`, `generate_dorm_rooms.gd`). |
| **B4** | Third-party CC0 bulk, **not referenced by any tracked scene**: `2d/kenney_animals/`, `2d/kenney_icons/`, `2d/kenney_suburban/`, `3d/house_interior/` | 1,045 | **13.81 MiB** | Nothing today. Optional — commit only if the project wants the libraries available to artists. All CC0, all need CREDITS entries. |
| **B4b** | **⚠ Size decision** — `3d/ultimate_characters/` (Quaternius Ultimate Animated Character Pack) | 264 | **335.29 MiB** | Nothing: 3D was rejected on target hardware (`docs/roadmap-research/art.md` §1.1). **Do not commit these into git.** 335 MiB of `.blend`/FBX/glTF/OBJ in history is permanent and unrecoverable. Keep the `License.txt`, gitignore the rest, and re-download from the source pack when needed. |
| **B5** | Visual QA artifacts: `qa/captures/`, `qa/diffs/`, `qa/visual_verify_report.json` | 21 | **6.52 MiB** | Nothing — they are outputs of `tools/run_visual_shots.py`. Note `qa/diffs/*.png` are byte-identical to `qa/captures/*.png` (zero-diff overlays), so B5 can be dropped entirely and regenerated. |
| **B6** | Asset documentation: the 4 asset `README.md`s, `README_CHIMERA_AUDIO_PASS.md`, `godot/README_ENVIRONMENTAL_PASS.md`, `README_ASSET_PASS.md`, `CONSOLIDATED_BUILD.md`, `asset_montage.png` | 9 | **0.11 MiB** | Documentation only. |
| **B7** | **Attribution + manifest fill-in** (new files, not in this audit): `THIRD_PARTY_NOTICES.md`, `godot/assets/asset_manifest.json` regeneration, `godot/assets/prototypes/asset_manifest.json → external_assets`, `godot/scripts/asset_manifest_loader.gd` | — | < 0.1 MiB | Makes the release checklist item "Assets/licenses/third-party notices packaged" (`docs/roadmap-research/art.md` §2.3) satisfiable. |
| **H** | **HOLD — do not commit** (§6) | 556 | 10.87 MiB | — |

**Cumulative repository impact of the recommended set (B0 → B3, B5, B6, B7):**

| | Files | Size |
|---|---:|---:|
| B1 | 50 | 6.85 MiB |
| B2 | 124 | 0.49 MiB |
| B3 | 4 | 0.04 MiB |
| B5 | 21 | 6.52 MiB |
| B6 | 9 | 0.11 MiB |
| **Total (recommended)** | **208** | **≈ 14.0 MiB** |
| B4 (optional libraries) | 1,045 | 13.81 MiB |
| B4b (**not recommended**) | 264 | 335.29 MiB |
| HOLD (never, without clearance) | 556 | 10.87 MiB |

With B1–B3 + B6 the git repository grows by **≈ 7.5 MiB** — small enough for direct commit, no LFS
needed. Only B4b is a LFS/never-commit problem.

---

## 6. DO NOT COMMIT without clarification

Everything below is `commit_recommendation: "hold"` in the manifest. Per-file paths are in
`docs/assets-manifest.json`.

### HOLD-1 — PIPOYA art (541 files, 9.25 MiB) — licence forbids redistribution

* `godot/assets/2d/pipoya_characters/` — 386 files, 1,310.8 KB
* `godot/assets/2d/pipoya_tileset/` — 152 files, 6,388.0 KB
* `godot/assets/tilesets/pipoya/` — 2 files (`LightShadow_pipo.png` 6,134 B, `samplemap.png` 1,813,835 B)
* `godot/resources/tilesets/pipoya_outdoor.tres` — 1 file, 707 B

**Why:** PIPOYA's itch.io terms (E10) are *"For commercial or personal use. Use and edit freely.
**Not redistribute or resell this assets.**"* Committing them to a public repository is
redistribution. **Do not commit.**

**Consequence:** the tracked scene `godot/scenes/locations/campus.tscn:6` references
`res://resources/tilesets/pipoya_outdoor.tres`, which in turn references
`res://assets/2d/pipoya_tileset/[Base]BaseChip_pipo.png` and
`res://assets/2d/pipoya_tileset/[A]_type1/[A]Grass1_pipo.png`. **The campus grass will stay broken
from a clean clone until this is resolved.** Options, in order of preference:

1. **Replace** the campus tileset with project-generated grass (the pipeline already exists:
   `tools/blender/generate_archival_dorm_backdrop.py` / `tools/render_glb_sprites.py`), and re-point
   `campus.tscn` at the new `.tres`. Then commit the replacement — no licence issue at all.
2. Obtain written permission from PIPOYA to redistribute, and keep the files local-only
   (add to `.gitignore`).
3. Find a CC0 tileset with the same tile shape (e.g. `godot/assets/2d/kenney_suburban/` path tiles
   or Kenney Tileset Pack) and swap it in.

### HOLD-2 — Bitglow Pixel Interior (12 files, 100.3 KB) — redistribution explicitly prohibited

* `godot/assets/furniture/bathroom/cabinets_BA.png` (1,034 B), `fixtures_BA.png` (2,982 B), `textiles_BA.png` (3,828 B)
* `godot/assets/furniture/bedroom/beds_BR.png` (5,087 B), `decorations_BR.png` (3,196 B), `wardrobes_BR.png` (10,592 B)
* `godot/assets/furniture/living_kitchen/cabinets_LRK.png` (19,150 B), `decorations_LRK.png` (4,500 B), `doorswindowsstairs_LRK.png` (13,973 B), `floorswalls_LRK.png` (3,214 B), `kitchen_LRK.png` (15,939 B), `livingroom_LRK.png` (19,202 B)

**Why:** the Bitglow Asset License (E9) states *"You may NOT: Resell the assets (original or
modified) · Redistribute the assets as standalone files · Include the assets in another asset pack or
resource pack · Share the files with others outside your project team."* Committing them to a
repository — and especially shipping them in a release build — violates the licence on its face.
This is the **most serious licensing finding in the audit**. Do not commit, do not ship.

**Consequence:** `godot/scripts/ui/furniture_extractor.gd` and
`godot/scripts/ui/wall_texture_manager.gd` (both untracked) load these sheets. Either replace them
with the Kenney furniture pack (already CC0 and already in the tree) or with project-generated
props, or keep them local-only behind a licence check.

### HOLD-3 — Ambient WAVs (3 files, 1.51 MiB) — attributed but not reproducible

* `godot/assets/audio/ambient_dorm_loop.wav` (529,244 B)
* `godot/assets/audio/ambient_server_loop.wav` (529,244 B)
* `godot/assets/audio/ambient_outdoor_loop.wav` (529,244 B)

**Why:** `godot/assets/audio/README_CHIMERA_AUDIO_PASS.md` asserts *"three small seamless ambient
loops generated for the project"*, but **no generating script exists anywhere in the repo**, the
files have no RIFF/INFO metadata naming a tool, and they have never been committed
(`git log --all -- 'godot/assets/audio/ambient_*_loop.wav'` is empty). A prose assertion is weaker
than the standard applied to every other asset here. Also note
`godot/autoload/music_manager.gd:215` points at the **tracked** `res://assets/audio/ambient_dorm.ogg`,
not at these WAVs — these three are effectively orphaned.

**Resolution:** either add the generator script that produced them (then they become
`commit_now`), or regenerate them from a committed procedural-audio script, or delete them.

---

## 7. Attribution / credits text that must be added

CC0 does not legally require attribution, but every Kenney licence file says *"Credit (Kenney or
www.kenney.nl) would be nice but is not mandatory"* and the release checklist requires
*"Assets/licenses/third-party notices packaged"*. Add a `THIRD_PARTY_NOTICES.md` at the repo root
containing, verbatim, the following blocks — each line is taken from the pack's own licence file.

### Kenney (five packs)

```
Kenney (www.kenney.nl) — Kenney Furniture Pack (1.0) Exclusive
Kenney (www.kenney.nl) — Kenney Animal Pack
Kenney (www.kenney.nl) — Kenney Game Icons
Kenney (www.kenney.nl) — City Kit Suburban (1.0)
Kenney (www.kenney.nl) — Roguelike Indoor Pack

License: Creative Commons Zero (CC0 1.0) — http://creativecommons.org/publicdomain/zero/1.0/
"Credit (Kenney or www.kenney.nl) would be nice but is not mandatory."
```

Per-pack licence files that must be copied **into** the pack folders (they are currently only in
the gitignored `asset dump/`):

| Destination | Copy from |
|---|---|
| `godot/assets/2d/kenney_furniture/License.txt` | `asset dump/free-packs/kenney_furniture_kit.zip` → `License.txt` |
| `godot/assets/2d/furniture_spritesheets/License.txt` | same |
| `godot/assets/2d/kenney_indoor/License.txt` | `asset dump/free-packs/extracted/kenney_roguelike_indoor/License.txt` |
| `godot/assets/3d/house_interior/License.txt` | `asset dump/free-packs/extracted/ultimate_house_interior/Ultimate House Interior Pack - June 2020/License.txt` |

### Quaternius (two packs)

```
LowPoly Models by @Quaternius — Ultimate House Interior Pack (June 2020)
LowPoly Models by @Quaternius — Ultimate Animated Character Pack (Nov 2019)

License: CC0 1.0 Universal (CC0 1.0) — Public Domain Dedication
https://creativecommons.org/publicdomain/zero/1.0/
```

### Where the notice must reach the player

`godot/scripts/ai/attribution.gd` already exists as the project's "single source of truth" for
attribution notices, and `godot/scenes/ui/settings_screen.gd:10,155-166` renders them. That script's
own header says *"the project has no credits screen"*. Two options, both consistent with the
existing code:

1. Add `asset_attribution()` (mirroring `runtime_attribution()` / `model_attribution()`) to
   `godot/scripts/ai/attribution.gd`, and a third `Label` on the settings screen — the same pattern
   the AI stack already uses.
2. Ship `THIRD_PARTY_NOTICES.md` as a file next to the executable and link it from the settings
   screen.

### PIPOYA and Bitglow — **do not add attribution lines yet**

Adding a credit line implies the assets are being shipped. Both packs forbid redistribution, so
they must be **replaced**, not credited, until cleared.

---

## 8. Fresh-clone dependency map (what breaks and why)

`res://` references from **tracked** files into **untracked** files, produced by scanning every
tracked and untracked `.tscn/.tres/.gd/.json/.godot/.cfg` under `godot/`
(full list in `assets-manifest.json → untracked_non_asset_blockers`).

### Assets (17 distinct files — all third-party Kenney + PIPOYA)

| Missing | Referenced by |
|---|---|
| `assets/2d/kenney_furniture/bathroomCabinet_SE.png` | `godot/scenes/locations/hospital.tscn` |
| `assets/2d/kenney_furniture/bathroomSink_SE.png` | `godot/scenes/locations/hospital.tscn` |
| `assets/2d/kenney_furniture/bear_SE.png` | `godot/scenes/locations/courtyard.tscn` |
| `assets/2d/kenney_furniture/bedSingle_SE.png` | `godot/scenes/locations/hospital.tscn` |
| `assets/2d/kenney_furniture/bench_SE.png` | `godot/scenes/locations/courtyard.tscn` |
| `assets/2d/kenney_furniture/benchCushion_SE.png` | `bar.tscn`, `courtyard.tscn` |
| `assets/2d/kenney_furniture/bookcaseClosed_SE.png` | `godot/scenes/locations/library.tscn` |
| `assets/2d/kenney_furniture/bookcaseOpen_SE.png` | `godot/scenes/locations/library.tscn` |
| `assets/2d/kenney_furniture/cabinetBedDrawerTable_SE.png` | `godot/scenes/locations/server_room.tscn` |
| `assets/2d/kenney_furniture/cabinetTelevision_SE.png` | `godot/scenes/locations/server_room.tscn` |
| `assets/2d/kenney_furniture/cabinetTelevisionDoors_SE.png` | `godot/scenes/locations/bar.tscn` |
| `assets/2d/kenney_furniture/chairDesk_SE.png` | `library.tscn`, `server_room.tscn` |
| `assets/2d/kenney_furniture/chairRounded_SE.png` | `godot/scenes/locations/bar.tscn` |
| `resources/tilesets/pipoya_outdoor.tres` | `godot/scenes/locations/campus.tscn` |
| `assets/prototypes/archival_cutaway_hero_capture.png` | `godot/tools/archival_hero_capture.gd` |
| `assets/prototypes/archival_cutaway_hero_night_capture.png` | `godot/tools/archival_hero_capture.gd` |
| `assets/prototypes/archival_cutaway_hero_prompt_capture.png` | `godot/tools/archival_hero_capture.gd` |
| `assets/prototypes/civic_model_spike_capture.png` | `godot/tools/civic_model_capture.gd` |

**Every one of the 14 Kenney PNGs is cleared (CC0) → B2 fixes them.**
**The campus tileset is PIPOYA → HOLD-1, needs a replacement, not a commit.**

### Resources (32 more, all untracked source files)

* 8 autoloads referenced by `godot/project.godot`
* 13 UI scenes referenced by `godot/scenes/main.tscn`
* 4 dorm scenes referenced by `godot/autoload/location_manager.gd`
* `godot/scenes/debug/asset_gallery.tscn` (tests), `godot/scripts/ui/scene_decorator.gd`
  (referenced by the tracked `crestwood_hall.tscn`), `godot/scripts/ai/attribution.gd`
  (referenced by the tracked `settings_screen.gd`), `godot/scripts/audio/procedural_sfx.gd`,
  `godot/scripts/interrogation/{enhanced_interrogation_data.gd,free_text_router.gd}`,
  `godot/scenes/ui/dialogue_panel.gd`.

### The dorm props / portraits are NOT broken

`godot/scripts/ui/prop_visuals.gd:4` loads `res://assets/2d/dorm_props/` at **runtime** (a string
constant, not a scene `ext_resource`), and `godot/scripts/ui/suspect_portrait_factory.gd:5` does the
same for `res://assets/ui/portraits/`. Those references do **not** appear in the dependency scan
above because they are string-built, not `ext_resource` entries — but the files are still missing
from a clone, so every bedroom renders bare and every dialogue box shows no portrait. B1 covers
them.

---

## 9. How to fill in the manifests in a later commit

1. **Regenerate the inventory manifest** after committing the assets:
   `python scripts/asset_manifest.py --project-root godot --scan` → writes
   `godot/assets/asset_manifest.json` with `path` keys relative to `godot/assets/` and backslash
   separators. Then `python scripts/asset_manifest.py --project-root godot --generate-script` →
   rewrites `godot/scripts/asset_manifest_loader.gd` (also currently untracked — commit it).
   **Caveat:** `--generate-script` embeds the manifest inline into the `.gd` file, so the JSON and
   the GDScript must be regenerated together or they drift.
2. **Extend the schema** with `license`, `pack`, and `source` fields if per-file provenance is
   wanted in the loader. `scripts/asset_manifest.py:91-109` is the single place to add them;
   `scripts/asset_manifest.py` currently has **no** notion of a pack or a licence.
3. **Fill `external_assets`** in `godot/assets/prototypes/asset_manifest.json`. One entry per pack
   (not per file) using the same field vocabulary as `assets[]`:
   `{id, path, source, license, status}`. Suggested content, using only licence text that exists in
   the repo or in `asset dump/`:

   ```jsonc
   "external_assets": [
     { "id": "kenney_furniture",   "path": "godot/assets/2d/kenney_furniture/",
       "source": "Kenney — Furniture Pack (1.0) Exclusive (www.kenney.nl)",
       "license": "CC0-1.0", "status": "live" },
     { "id": "kenney_furniture_topdown", "path": "godot/assets/2d/furniture_spritesheets/",
       "source": "Kenney — Furniture Pack (1.0) Exclusive (Topdown) (www.kenney.nl)",
       "license": "CC0-1.0", "status": "unused" },
     { "id": "kenney_animals",     "path": "godot/assets/2d/kenney_animals/",
       "source": "Kenney — Animal Pack (www.kenney.nl)", "license": "CC0-1.0", "status": "unused" },
     { "id": "kenney_icons",        "path": "godot/assets/2d/kenney_icons/",
       "source": "Kenney — Game Icons (www.kenney.nl)", "license": "CC0-1.0", "status": "unused" },
     { "id": "kenney_city_suburban","path": "godot/assets/2d/kenney_suburban/",
       "source": "Kenney — City Kit Suburban (1.0) (www.kenney.nl)", "license": "CC0-1.0", "status": "unused" },
     { "id": "kenney_roguelike_indoor", "path": "godot/assets/2d/kenney_indoor/",
       "source": "Kenney — Roguelike Indoor Pack (www.kenney.nl)", "license": "CC0-1.0", "status": "unused" },
     { "id": "quaternius_house_interior", "path": "godot/assets/3d/house_interior/",
       "source": "Quaternius — Ultimate House Interior Pack (June 2020)",
       "license": "CC0-1.0", "status": "unused" },
     { "id": "quaternius_ultimate_characters", "path": "godot/assets/3d/ultimate_characters/",
       "source": "Quaternius — Ultimate Animated Character Pack (Nov 2019)",
       "license": "CC0-1.0", "status": "spike-only" }
   ]
   ```

   **Do not** add `pipoya_*` or `bitglow_*` entries until the licence situation is resolved — listing
   them would document a distribution the licence does not permit.

4. **Add the automated reference scan** the roadmap asks for (Step 4 of the asset production route,
   `docs/roadmap-research/art.md` §2.2): a script that walks every `res://` reference in tracked
   `.tscn`/`.tres`/`.gd` files and asserts each one is in `git ls-files`. The audit above already
   contains a working implementation of that scan; promote it to `godot/tools/assert_asset_refs.py`
   and wire it into CI (`.github/workflows/ci.yml` currently has **no** visual-diff or asset job).
   Note that it must also cover **string-built** paths such as `prop_visuals.gd:4` and
   `suspect_portrait_factory.gd:5`, which a naive `ext_resource` scan misses.

---

## 10. Open questions / decisions needed from the project owner

| # | Question | Why it blocks | Suggested default |
|---|---|---|---|
| Q1 | Is the campus grass replaced by project-generated tiles, or is PIPOYA permission obtained? | `campus.tscn` stays broken from a clean clone until answered | **Replace** with project-generated grass (no licence risk) |
| Q2 | Are the Bitglow sheets replaced with Kenney CC0 furniture, or kept local-only? | `furniture_extractor.gd` / `wall_texture_manager.gd` load them; the licence forbids redistribution | **Replace** with Kenney CC0 + project-generated props |
| Q3 | Are the 3 ambient WAVs regenerated from a committed script, or dropped? | They are attributed but unreproducible and unreferenced | **Regenerate** from a committed procedural-audio script; the project already has `godot/scripts/audio/procedural_sfx.gd` |
| Q4 | Does `godot/assets/3d/ultimate_characters/` (335 MiB) get committed? | Permanent git history bloat for a rejected 3D direction | **No** — gitignore it, keep only `License.txt` |
| Q5 | Are the unreferenced CC0 libraries (Kenney Animals / Icons / Suburban, Quaternius house interior) committed at all? | +13.9 MiB for assets no scene uses | **No** — keep them in `asset dump/` and out of the repo until an artist needs them |
| Q6 | Where do asset notices live — `THIRD_PARTY_NOTICES.md`, the settings screen, or both? | Release checklist item "Assets/licenses/third-party notices packaged" | **Both** — file for packaging, settings-screen line via `godot/scripts/ai/attribution.gd` for reach |

---

## 11. Reproducing this audit

```powershell
# every untracked file (NUL-separated; -uall equivalent that does not collapse directories)
git ls-files --others --exclude-standard -z

# licence / credits files inside the asset tree
Get-ChildItem godot/assets -Recurse -File |
  Where-Object { $_.Name -match 'licen|credit|copying|readme|attribut' }

# res:// references from tracked files into untracked files
#   (implementation used for §8 — see assets-manifest.json -> untracked_non_asset_blockers)

# sizes
Get-ChildItem godot/assets -Recurse -File | Measure-Object Length -Sum
```

`docs/assets-manifest.json` contains the machine-readable result of the above: `by_category`,
`by_commit_recommendation`, `packs[]` (licence + evidence + recommendation per pack),
`untracked_non_asset_blockers[]`, and `files[]` (one entry per file).
