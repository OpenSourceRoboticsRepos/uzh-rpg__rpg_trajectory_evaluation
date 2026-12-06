#!/usr/bin/env bash
# Headless demo of rpg_trajectory_evaluation (replication, not upstream).
#  1. copies the bundled example results (results/) to $DEMO_OUT (so the image stays read-only)
#  2. single-trajectory analysis (README example): vio_mono MH_05 (posyaw alignment) and
#     vio_stereo V2_03 -> saved_results/*.yaml + plots/*.png; then a 10-trial single analysis
#     (vislam_rp MH_01, --mul_trials 10)
#  3. multi-trajectory analysis (README example): euroc_vio_mono_stereo.yaml, vio_mono vs vio_stereo
#     on 6 EuRoC sequences -> per-dataset RE boxplots, trajectory plots, ATE latex table
#  4. (DEMO_FULL=1) euroc_vislam_mono.yaml with --mul_trials=10 (11 sequences x 2 algs x 10 runs, hours)
#  5. synthetic sanity test (docker/test_synthetic.py): known sim3/se3/posyaw transform, noise and
#     scale drift are recovered by the toolbox
# Prints "[demo] RESULT: PASS|FAIL".
set -u
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
OUT="${DEMO_OUT:-/out}"
FULL="${DEMO_FULL:-0}"
export MPLBACKEND=Agg
FAIL=0
cd "$ROOT"

mkdir -p "$OUT"
rm -rf "$OUT/results"
cp -r "$ROOT/results" "$OUT/results"
R="$OUT/results"

stat_line() {  # print ATE (trans rmse / rot rmse) from an absolute_err_statistics yaml
    python3 - "$1" <<'EOF'
import sys, yaml
d = yaml.safe_load(open(sys.argv[1]))
print('  ATE trans rmse = {:.4f} m  (mean {:.4f}, max {:.4f}, n={});  rot rmse = {:.3f} deg;  scale rmse = {:.3f} %'.format(
    d['trans']['rmse'], d['trans']['mean'], d['trans']['max'], d['trans']['num_samples'],
    d['rot']['rmse'], d['scale']['rmse']))
EOF
}

echo "[demo] ===== 1. single trajectory analysis ====="
for case in vio_mono/laptop_vio_mono_MH_05 vio_stereo/laptop_vio_stereo_V2_03; do
    dir="$R/euroc_mono_stereo/laptop/$case"
    echo "[demo] analyze_trajectory_single.py $case"
    if python3 scripts/analyze_trajectory_single.py "$dir" --png > "$OUT/single_$(basename $case).log" 2>&1; then
        y=$(ls "$dir"/saved_results/traj_est/absolute_err_statistics_*.yaml 2>/dev/null | head -1)
        np=$(ls "$dir"/plots/traj_est/*.png 2>/dev/null | wc -l)
        if [[ -n "$y" && "$np" -ge 8 ]]; then
            echo "[demo]   ok: $(basename $y), $np plots"; stat_line "$y"
            for f in "$dir"/saved_results/traj_est/relative_error_statistics_*.yaml; do
                python3 -c "import sys,yaml;d=yaml.safe_load(open(sys.argv[1]));print('  RE {}: trans median {:.3f} m ({:.2f} %), yaw median {:.3f} deg'.format(sys.argv[1].split('statistics_')[1][:-5].replace('_','.'), d['trans']['median'], d['trans_perc']['median'], d['yaw']['median']))" "$f"
            done
        else
            echo "[demo]   FAIL: missing outputs (yaml='$y', plots=$np)"; FAIL=1
        fi
    else
        echo "[demo]   FAIL: script error"; tail -20 "$OUT/single_$(basename $case).log"; FAIL=1
    fi
done

echo "[demo] ===== 1b. single dataset, 10 trials (vislam_rp MH_01, --mul_trials 10) ====="
dir="$R/euroc_vislam_mono/laptop/vislam_rp/laptop_vislam_rp_MH_01"
if python3 scripts/analyze_trajectory_single.py "$dir" --png --mul_trials 10 > "$OUT/single_mt_vislam_rp_MH_01.log" 2>&1; then
    n=$(ls "$dir"/saved_results/traj_est/absolute_err_statistics_*_#*.yaml 2>/dev/null | wc -l)
    mt=$(ls "$dir"/saved_results/traj_est/mt_* 2>/dev/null | wc -l)
    echo "[demo]   ok: $n per-trial ATE yaml files, $mt mt_* summary files"
    python3 - "$dir"/saved_results/traj_est <<'EOF'
import sys, glob, yaml, numpy as np
r = [yaml.safe_load(open(f))['trans']['rmse'] for f in sorted(glob.glob(sys.argv[1] + '/absolute_err_statistics_*_#*.yaml'))]
print('  ATE trans rmse over {} trials: mean {:.4f} m, median {:.4f} m, min {:.4f}, max {:.4f}'.format(
    len(r), np.mean(r), np.median(r), np.min(r), np.max(r)))
EOF
    [[ "$n" -eq 10 ]] || { echo "[demo]   FAIL: expected 10 trials"; FAIL=1; }
else
    echo "[demo]   FAIL: script error"; tail -20 "$OUT/single_mt_vislam_rp_MH_01.log"; FAIL=1
fi

echo "[demo] ===== 2. multiple trajectories: euroc_vio_mono_stereo ====="
if python3 scripts/analyze_trajectories.py euroc_vio_mono_stereo.yaml \
        --output_dir="$R/euroc_mono_stereo" --results_dir="$R/euroc_mono_stereo" --platform laptop \
        --odometry_error_per_dataset --plot_trajectories --rmse_table --rmse_boxplot --png \
        > "$OUT/multi_mono_stereo.log" 2>&1; then
    tex=$(ls "$R"/euroc_mono_stereo/laptop_translation_rmse_*.txt 2>/dev/null | head -1)
    nplots=$(find "$R/euroc_mono_stereo" -name '*.png' -path '*_results/*' | wc -l)
    echo "[demo]   ok: $nplots summary plots"
    [[ -n "$tex" ]] && { echo "[demo]   ATE table ($tex):"; cat "$tex"; }
    [[ "$nplots" -ge 6 && -n "$tex" ]] || { echo "[demo]   FAIL: missing plots or ATE table"; FAIL=1; }
else
    echo "[demo]   FAIL: script error"; tail -30 "$OUT/multi_mono_stereo.log"; FAIL=1
fi

if [[ "$FULL" == "1" ]]; then
    echo "[demo] ===== 3. multiple trajectories, 10 trials: euroc_vislam_mono ====="
    if python3 scripts/analyze_trajectories.py euroc_vislam_mono.yaml \
            --output_dir="$R/euroc_vislam_mono" --results_dir="$R/euroc_vislam_mono" --platform laptop \
            --odometry_error_per_dataset --plot_trajectories --rmse_table --rmse_boxplot --mul_trials=10 --png \
            > "$OUT/multi_vislam.log" 2>&1; then
        tex=$(ls "$R"/euroc_vislam_mono/laptop_translation_rmse_*.txt 2>/dev/null | head -1)
        echo "[demo]   ok"; [[ -n "$tex" ]] && { echo "[demo]   ATE table ($tex):"; cat "$tex"; }
    else
        echo "[demo]   FAIL: script error"; tail -30 "$OUT/multi_vislam.log"; FAIL=1
    fi
fi

echo "[demo] ===== 4. synthetic sanity test ====="
python3 docker/test_synthetic.py || FAIL=1

if [[ "$FAIL" == "0" ]]; then echo "[demo] RESULT: PASS"; else echo "[demo] RESULT: FAIL"; fi
exit $FAIL
