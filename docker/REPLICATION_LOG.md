---
venue: IROS
year: 2018
repo: uzh-rpg__rpg_trajectory_evaluation
url: https://github.com/uzh-rpg/rpg_trajectory_evaluation
commit: 8c8ceec
paper: A Tutorial on Quantitative Trajectory Evaluation for Visual(-Inertial) Odometry
languages: Python
ros: none (optional catkin package, not used)
upstream_docker: none
replication_files: CLAUDE.md, Dockerfile, docker/run_demo.sh, docker/test_synthetic.py
base_image: ubuntu:22.04
gpu_required: "no"
data: bundled (results/, EuRoC estimates + ground truth of VIO mono/stereo and VI-SLAM, 212 MB); synthetic trajectories for the sanity test
demo: "README examples on the bundled EuRoC results: single-trajectory analysis (vio_mono MH_05, vio_stereo V2_03, posyaw), 10-trial analysis (vislam_rp MH_01), multi-trajectory comparison vio_mono vs vio_stereo on 6 sequences (RE boxplots, trajectory plots, ATE LaTeX table), plus a synthetic test with a known sim3/se3/posyaw transform, noise and scale drift"
run_command: docker build --progress=plain -t osrr/uzh-rpg__rpg_trajectory_evaluation:demo . && docker run --rm --cpus=3 --name osrr_rpgtraj -u $(id -u):$(id -g) -v $PWD/demo_out:/out osrr/uzh-rpg__rpg_trajectory_evaluation:demo
result: success
result_detail: "MH_05 vio_mono ATE 0.2145 m and ATE/RE plots matching the README figures; ATE table mono/stereo 0.210/0.094 (MH_01) ... 0.628/0.245 m (V2_03); 10-trial MH_01 ATE median 0.179 m; synthetic test 13/13 (sim3/se3/posyaw transforms recovered to 1e-5, noise ATE 0.0868 vs 0.0866 m expected, 2% scale gives RE 1.96%); RESULT: PASS in 12 min on 3 CPUs"
fixes: none to upstream code (runs unchanged on Python 3.10); TeX Live + cm-super + dvipng installed because the plots force usetex; no-op notify-send provided (scripts call it at the end and Python 3 raises if missing); outputs written to a copy of results/ in /out
image_size: 1.66 GB
build_minutes: 2
work_minutes: 45
date: "2026-12-06"
---

## Summary

`rpg_trajectory_evaluation` is the toolbox that comes with the IROS 2018 tutorial on trajectory evaluation. It aligns an estimate to ground truth with sim3, se3, posyaw (4-DoF) or no alignment. It then computes the absolute trajectory error (ATE) and the KITTI-style relative error (RE) on sub-trajectories at 10/20/30/40/50 % of the trajectory length, and writes YAML statistics, plots and LaTeX tables.

Upstream says "python2 only", but the current master runs unchanged on Python 3.10 (Ubuntu 22.04 distro packages). A CPU-only Docker image runs both README examples on the bundled EuRoC results, a 10-trial analysis and a synthetic sanity test. The single-trajectory plots for MH_05 match the figures bundled in `doc/` and the README. The V2_03 trajectories match `doc/V203_trajectory_top.png`. The synthetic test recovers injected transforms, noise and scale drift exactly or to the expected accuracy. Result: `[demo] RESULT: PASS`.

## Repository

- Pure Python: `scripts/analyze_trajectory_single.py` (one result folder, optional `--mul_trials`) and `scripts/analyze_trajectories.py` (algorithms x datasets, from `analyze_trajectories_config/*.yaml`). The library code is in `src/rpg_trajectory_evaluation/`: `Trajectory`, Umeyama alignment, ATE/RE, caching and plotting.
- Bundled data `results/` (212 MB): `euroc_mono_stereo` (vio_mono and vio_stereo, 6 EuRoC sequences, 1 run each, `posyaw`) and `euroc_vislam_mono` (vislam_rp and vislam_ba, 11 sequences x 10 runs).
- Reference figures in `doc/` (MH_05 top view, ATE and RE boxplot; V2_03 top view; MH_03). The repository has no reference numbers. The paper's own figures/tables are examples of the same kind, but the paper does not tabulate this exact data.
- No Dockerfile, no tests. Optional catkin wrapper (not needed).

## Steps

1. Read the README and the code. Everything already uses `print()`, `yaml.load(..., Loader=FullLoader)`, `ruamel.yaml.YAML()` and list-wrapped `dict.keys()`, so the code is effectively Python 3-ready. `python3 -m py_compile` gives only `SyntaxWarning`s (`is` with literals). The plotting sets `rc('text', usetex=True)` with the font Cardo. At the end, the scripts call `subprocess.call(['notify-send', ...])`, which raises `FileNotFoundError` on Python 3 if the binary is missing.
2. Wrote the `Dockerfile` on `ubuntu:22.04`: python3-numpy 1.21, matplotlib 3.5, colorama, PyYAML, ruamel.yaml, plus texlive-latex-base/extra, texlive-fonts-recommended, cm-super, dvipng and ghostscript for usetex. It adds a no-op `/usr/local/bin/notify-send` and sets `MPLBACKEND=Agg`. The build took about 2 min and the image is 1.66 GB.
3. `docker/run_demo.sh` copies `results/` to `/out/results`, because the scripts write `saved_results/` and `plots/` inside the result folders. It then runs:
   - the README single example (vio_mono MH_05) and vio_stereo V2_03, with `--png`;
   - `--mul_trials 10` on vislam_rp MH_01;
   - the README multi example (`euroc_vio_mono_stereo.yaml --odometry_error_per_dataset --plot_trajectories --rmse_table --rmse_boxplot --png`);
   - optionally (`DEMO_FULL=1`) the 10-trial `euroc_vislam_mono` comparison. Not run here: the RE computation is pure Python, about 30 s per trajectory on one core, so 220 trajectories would take hours;
   - `docker/test_synthetic.py`.
4. `docker/test_synthetic.py` generates an 80 m, 3000-pose 6-DoF trajectory and makes estimates with `gt = s R est + t` (s=2.5, R from yaw/pitch/roll 0.7/-0.2/0.3 rad, t=(3,-2,0.5)). It writes them in the toolbox format with `eval_cfg.yaml` and evaluates them through the toolbox's `Trajectory` class. Checks: sim3 noise-free; se3; posyaw (all frames and first frame only); sim3 with 5 cm white noise per axis; se3 with a 2 % scale error; and `none` with a 0.5 m offset.
5. First run (6m46s): all PASS. The ATE-table detection in the script was fragile and was fixed. The multi-trial step was added and the image rebuilt. The second run (12m04s, below) also gave all PASS. Peak CPU was about 1.2 cores (single-threaded numpy loops), well under `--cpus=3`.

## Result

```
[demo] analyze_trajectory_single.py vio_mono/laptop_vio_mono_MH_05
[demo]   ok: absolute_err_statistics_posyaw_-1.yaml, 8 plots
  ATE trans rmse = 0.2145 m  (mean 0.2063, max 0.3807, n=2217);  rot rmse = 1.194 deg;  scale rmse = 2.588 %
  RE 9.8: trans median 0.148 m (1.52 %), yaw median 0.347 deg
  RE 19.5: trans median 0.262 m (1.34 %) ... RE 48.8: trans median 0.339 m (0.69 %)
[demo] analyze_trajectory_single.py vio_stereo/laptop_vio_stereo_V2_03
  ATE trans rmse = 0.2452 m  (mean 0.2184, max 0.3983, n=1890);  rot rmse = 3.163 deg;  scale rmse = 3.803 %
[demo] ===== 1b. single dataset, 10 trials (vislam_rp MH_01, --mul_trials 10) =====
[demo]   ok: 10 per-trial ATE yaml files, 11 mt_* summary files
  ATE trans rmse over 10 trials: mean 0.2049 m, median 0.1789 m, min 0.1228, max 0.4077
[demo] ===== 2. multiple trajectories: euroc_vio_mono_stereo =====
[demo]   ok: 42 summary plots
      &      MH_01 & MH_03 & MH_05 & V2_01 & V2_02 &  V2_03
vio_mono &     0.210 & 0.146 & 0.214 & 0.085 & 0.106 &  0.628
vio_stereo &     0.094 & 0.113 & 0.181 & 0.064 & 0.142 &  0.245
[demo] ===== 4. synthetic sanity test =====
[test] synthetic GT: 3000 poses, length 80.2 m
[test] ok   sim3 recovers scale                              s=2.500000 (true 2.5)
[test] ok   sim3 recovers rotation                           dR=0.00e+00 deg
[test] ok   sim3 recovers translation                        dt=1.59e-11 m
[test] ok   sim3 ATE ~ 0                                     ATE trans rmse=1.34e-09 m, rot rmse=8.08e-08 deg
[test] ok   sim3 RE ~ 0 (scale-corrected)                    max rel trans err=5.30e-08 m
[test] ok   stats yaml written
[test] ok   se3 recovers R,t (s=1)                           dR=2.41e-06 deg dt=1.62e-11 m s=1
[test] ok   se3 ATE ~ 0                                      ATE rmse=6.98e-10 m
[test] ok   posyaw (all frames) recovers yaw,t               dR=0.00e+00 deg dt=7.87e-12 m ATE=5.74e-10 m
[test] ok   posyaw (first frame) recovers yaw,t              dR=0.00e+00 deg ATE=1.08e-08 m
[test] ok   sim3+noise ATE ~ sigma*sqrt(3)                   ATE rmse=0.0868 m, expected 0.0866 m; s=2.4998
[test] ok   se3+2% scale: RE ~ 2%                            median rel trans err=1.961% (n=2837), rot err=3.19e-06 deg
[test] ok   none: ATE == offset norm                         ATE rmse=0.500000 m (expected 0.5)
[test] RESULT: PASS (0 checks failed)
[demo] RESULT: PASS
```

Comparison with the bundled reference figures:
- `plots/traj_est/translation_error_posyaw_-1.png` for MH_05 matches `doc/mh05_trans_err_vio_mono.png` curve for curve: x/y/z drift in mm vs distance, with the same peaks (about +290 mm y at 85 m and -300 mm x at 49 m).
- The RE boxplot matches `doc/mh05_rel_translation_error.png`: medians about 0.15/0.26/0.27/0.30/0.34 m. Only the x labels differ: 9.75/19.51/... instead of 9/19/..., because the current code truncates the sub-trajectory lengths to 2 decimals.
- The V2_03 top views (single and multi) show the same trajectories as `doc/V203_trajectory_top.png`.

## How to reproduce

```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/uzh-rpg__rpg_trajectory_evaluation.git
cd uzh-rpg__rpg_trajectory_evaluation
docker build --progress=plain -t osrr/uzh-rpg__rpg_trajectory_evaluation:demo .
mkdir -p demo_out
docker run --rm --cpus=3 --name osrr_rpgtraj -u $(id -u):$(id -g) -v $PWD/demo_out:/out \
    osrr/uzh-rpg__rpg_trajectory_evaluation:demo
# outputs: demo_out/results/**/saved_results, plots, laptop_*_results/, laptop_translation_rmse_*.txt
# optional, hours: add -e DEMO_FULL=1 for the 10-trial euroc_vislam_mono comparison
# your own data:  docker run --rm --cpus=3 -v <result_folder>:/data osrr/uzh-rpg__rpg_trajectory_evaluation:demo \
#                   python3 scripts/analyze_trajectory_single.py /data --png
```

## Limitations / notes

- Upstream is documented as Python 2 only. I did not test Python 2.7: Python 3.10 works without code changes and gives the same plots as the bundled figures. The only Python 3 issues are `SyntaxWarning`s (`is` / `is not` with string/int literals), which behave correctly in CPython.
- Cosmetic upstream bug with matplotlib 3.x: in `analyze_trajectories.py --plot_trajectories`, the combined per-dataset top/side plots (e.g. `V2_03_trajectory_top.png`) pass the PALLETE RGB array as the positional format argument of `ax.plot`. Matplotlib plots it as an extra 3-point data series, which adds a short spurious polyline near the origin and duplicate legend entries. The trajectories themselves are correct. I left it unpatched because tracked files must not be edited.
- Upstream quirk, kept: `compute_absolute_error` uses `np.diff(p, 0)`, which is a zeroth-order difference and so a no-op. The reported "scale" ATE statistic is therefore the ratio of aligned position norms, not of per-step motions.
- The RE computation is pure-Python loops: about 30 s per trajectory. The full 220-trajectory VI-SLAM comparison (`DEMO_FULL=1`) was not run.
- The paper itself only gives illustrative figures (no table of numbers for the bundled data), so the check is against the repo's `doc/` figures plus the synthetic ground-truth test.
- CPU-only and headless (Agg); no GPU used or needed.
