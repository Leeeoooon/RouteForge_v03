# Stacked iteration
Includes PR12 branch. Merge PR12 first or integrate this branch once, not both independently. PR11 remains separate.
Run python -m unittest test_geometry_qa_next test_barrier_registration.
barrier_mesh.ribbon accepts reviewed local XYZ base points; generates separate visual strips with UV, default estimated 0.75 m height and 0.15 m strip depth. No posts, thickness, collision, material registration or source acquisition yet. Integrate guardrail material and double-sided rendering only after verifying engine/KN5 export. Never apply to unreviewed 2D candidates.
lidar_registration.fit aligns matched XYZ controls with proper rigid transform; reports fit and independent holdout residuals. Caller must verify distinct control provenance. No automatic ICP, GNSS trajectory correction or real survey accuracy established.
Tests written but not run. Preserve master. Use existing scene metrics and archive checker; no duplicate acquisition or full logs.
