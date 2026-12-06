# CLAUDE.md

## What this is

`rpg_trajectory_evaluation` is the toolbox accompanying Zhang & Scaramuzza, "A Tutorial on Quantitative
Trajectory Evaluation for Visual(-Inertial) Odometry" (IROS 2018). It aligns an estimated trajectory to
ground truth (`sim3` for monocular VO, `se3` for stereo VO, `posyaw` = 4-DoF yaw+translation for VIO,
or `none`) and computes the absolute trajectory error (ATE) and the KITTI-style relative / odometry
error (RE) over sub-trajectories of given lengths, producing YAML statistics, plots and LaTeX tables.
Pure Python (numpy, matplotlib, colorama, PyYAML, ruamel.yaml). Upstream says "python2 only", but the
current code runs unchanged on Python 3.10. An optional catkin package wrapper exists
(`package.xml`, `CMakeLists.txt`, `setup.py`); ROS is not needed.

## Build / run (no Docker)

```
pip install numpy matplotlib colorama pyyaml ruamel.yaml   # + a LaTeX install (plots use usetex)
python3 scripts/analyze_trajectory_single.py results/euroc_mono_stereo/laptop/vio_mono/laptop_vio_mono_MH_05 --png
python3 scripts/analyze_trajectories.py euroc_vio_mono_stereo.yaml --output_dir=./results/euroc_mono_stereo \
    --results_dir=./results/euroc_mono_stereo --platform laptop --odometry_error_per_dataset \
    --plot_trajectories --rmse_table --rmse_boxplot --png
```

Outputs are written *inside* the result folders (`saved_results/`, `plots/`) and are git-ignored
(`results/.gitignore`). Relative errors are cached in `saved_results/<est_type>/cached/*.pickle`
(use `--recalculate_errors` to recompute).

## Architecture

- `scripts/analyze_trajectory_single.py`: one result folder (optionally `--mul_trials N` with
  `stamped_traj_estimate{0..N-1}.txt`); plots trajectory top/side, ATE vs distance, RE boxplots.
- `scripts/analyze_trajectories.py`: many algorithms x datasets from a config in
  `analyze_trajectories_config/*.yaml`; folder layout `<results_dir>/<platform>/<alg>/<platform>_<alg>_<dataset>`.
- `scripts/add_path.py` puts `src/rpg_trajectory_evaluation` on `sys.path` (modules are imported flat).
- `src/rpg_trajectory_evaluation/`
  - `trajectory.py` `Trajectory`: loads + associates (`associate_timestamps.py`, 0.02 s tolerance),
    reads `eval_cfg.yaml` (align_type, align_num_frames) and `start_end_time.yaml`, aligns, ATE, RE, caching.
  - `align_utils.py` / `align_trajectory.py`: Umeyama (sim3/se3/yaw-only) and first-frame alignment.
  - `compute_trajectory_errors.py`: ATE (trans, rot, "scale") and RE (trans, %, yaw, gravity, rot, deg/m).
  - `multiple_traj_errors.py`, `results_writer.py`, `plot_utils.py`, `transformations.py` (Gohlke).
- Data format: `timestamp tx ty tz qx qy qz qw` (space separated, w last).
- Bundled examples (`results/`, 212 MB): EuRoC VIO mono/stereo (6 sequences, single run) and
  VI-SLAM mono real-time vs BA (11 sequences x 10 runs).

## Docker (replication)

- `Dockerfile` (Ubuntu 22.04, Python 3.10, distro numpy/matplotlib, minimal TeX Live for `usetex`,
  no-op `notify-send`). CPU-only, headless (`MPLBACKEND=Agg`).
- `docker/run_demo.sh` (default CMD): copies `results/` to `$DEMO_OUT` (/out), runs the two README
  examples (single: vio_mono MH_05, vio_stereo V2_03; multi: euroc_vio_mono_stereo), optionally
  (`DEMO_FULL=1`) the 10-trial euroc_vislam_mono comparison, then `docker/test_synthetic.py`; prints
  `[demo] RESULT: PASS|FAIL`.
- `docker/test_synthetic.py`: synthetic trajectory with a known sim3/se3/posyaw transform, white noise,
  2 % scale error and a fixed offset; checks the toolbox recovers them through the `Trajectory` class.

```
docker build --progress=plain -t osrr/uzh-rpg__rpg_trajectory_evaluation:demo .
docker run --rm --cpus=3 -u $(id -u):$(id -g) -v $PWD/demo_out:/out osrr/uzh-rpg__rpg_trajectory_evaluation:demo
```

Note: `compute_absolute_error` uses `np.diff(p, 0)` (order 0 = no difference), so the reported
"scale" error is the ratio of aligned position norms, not of per-step motions (upstream behaviour, kept).

<!-- osrr-prebuilt-image -->
- Prebuilt image (instead of building): the fork's GitHub Actions workflow (`.github/workflows/osrr-docker.yml`)
  builds this Dockerfile on every push to `osrr-replication` and publishes it as a public package (linux/amd64):
  `docker pull ghcr.io/opensourceroboticsrepos/uzh-rpg__rpg_trajectory_evaluation:demo`
  `docker tag ghcr.io/opensourceroboticsrepos/uzh-rpg__rpg_trajectory_evaluation:demo osrr/uzh-rpg__rpg_trajectory_evaluation:demo`
  then use the same `docker run` command as above. The demo itself still runs locally (data/GPU as noted above).
