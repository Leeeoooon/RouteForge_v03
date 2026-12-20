# ICP iteration
Stacked on PR13 (which depends on PR12). PR11 separate. Integrate each once.
Run python -m unittest test_lidar_icp_next (requires NumPy and SciPy). No tests executed in connector session.
Use lidar_registration.fit for coarse control alignment, then lidar_icp.align for local refinement on prealigned metric XYZ clouds. Transform independent holdout source into same initial frame. Compose row-vector transforms correctly: R=R0@R1, t=t0@R1+t1.
Defaults: 1 m correspondence radius, 80% trimming, 40 iterations, 100k points per cloud. These are engineering defaults, not survey accuracy claims. Spatially balance samples before calling. Report overlap, holdout horizontal/vertical errors and convergence; reject poor or ambiguous alignment. Never use the same points for fitting and holdout. No real data tested.
Do not apply a single rigid transform to correct time-dependent GNSS drift. Preserve unknown overhang coverage. Next: voxel sampling, tiled alignment, independent controls and measured runtime/memory. Master untouched.
