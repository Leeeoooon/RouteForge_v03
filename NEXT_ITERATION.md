# Next iteration — read this first
Base: codex/carroz-integration; PR #10 already integrated. Never merge old PRs again or modify master.
Baseline reported: 144 Python tests, 7 JS checks, KN5 roundtrip only. No game validation.
New independent helpers (not yet executed):
- python dev/ac_discover.py [--steam D:/Steam] : read-only Steam registry/VDF discovery.
- python dev/ac_stage_check.py PATH_TO_AC_TEMPLATE : model references, KN5 magic, surfaces, UI.
- python dev/codex_checks.py --test MODULE or --full : bounded output; full logs under outputs/codex_checks.
P0: test helpers; locate AC; inspect existing local carroz_falaise_decor_AC.zip before rebuilding. If AC absent, report once and proceed offline. No install or game launch without user approval. Practice acceptance: load, spawn heading, timing gates, drive entire route, collisions, shaders, FPS; record actual results.
P1: glissières only from supported spatial data; preserve gaps and label estimates. LOD only for visual meshes, preserve collision and markers. Measure before/after. P2: mobile LiDAR registration with independent checkpoints, uncertainty and overlap residuals; do not infer hidden geometry.
Token protocol: read this file + PROJECT_STATE.md only initially. AGENTS.md historical baseline is superseded by PROJECT_STATE. Use git status --short, git diff --stat, rg -l then targeted excerpts. Never dump scene JSON, raster, LAZ, OBJ, KN5 or full logs. Reuse local artifacts and cache; do not repeat successful expensive acquisition. Run targeted tests per change and full suite at milestone. Keep a compact checkpoint (commit, tests, blocker, next command) in PROJECT_STATE.md. No repetitive plans or summaries. No claims of validation without evidence.
