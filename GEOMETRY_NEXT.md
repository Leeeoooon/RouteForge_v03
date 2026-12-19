# Geometry iteration
Based on latest pushed codex/carroz-integration, including dev/check_ac_package.py.
PR11 is separate: retain Steam discovery and bounded tests; directory sanity check complements but does not replace the newer KN5 archive checker. Do not duplicate codec checks.
Run python -m unittest test_geometry_qa_next. Then dev/scene_metrics.py on extracted scene.json; only output summary. Use measured visual triangle counts before deciding LOD. Numeric mesh prefixes are treated conservatively as physical; nonnumeric meshes still need semantic review.
dev/guardrail_candidates.py accepts actual surveyed or mapped barrier polylines in same metric CRS as axis. It screens offset and splits gaps; no fabricated geometry. Source ID must be retained. Confirm carriageway edge, elevation and direction before extrusion. No barrier source included.
Next: obtain spatial evidence, add mesh generation behind opt-in, preserve physical geometry, validate clearance and export parity. For mobile LiDAR, align passes with independent control points, report residuals and unknown coverage. Do not treat aerial occlusion as empty space.
No tests executed in connector session; run targeted tests before merge. Never modify master. Game validation remains pending.
