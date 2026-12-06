#!/usr/bin/env python3
"""Synthetic sanity test for rpg_trajectory_evaluation (replication, not upstream).

A smooth 6-DoF ground-truth trajectory is generated, then an "estimate" is made by applying a known
transformation (similarity / rigid / yaw+translation) and optionally noise or a scale drift.
The files are written in the toolbox format (stamped_groundtruth.txt, stamped_traj_estimate.txt,
eval_cfg.yaml) and evaluated through the toolbox's own `Trajectory` class (the same path used by
analyze_trajectory_single.py). Checks:
  1. sim3, noise-free:      recovered s, R, t == injected inverse; ATE ~ 0; RE ~ 0
  2. se3, noise-free:       recovered R, t; scale = 1; ATE ~ 0
  3. posyaw (4-DoF):        recovered yaw + t; ATE ~ 0; also first-frame posyaw (align_num_frames=1)
  4. sim3 + white noise:    ATE RMSE ~ sigma*sqrt(3) (position noise injected in the world frame)
  5. se3 + 2% scale error:  relative translation error ~ 2% of the sub-trajectory displacement
  6. none:                  no alignment -> ATE equals the injected offset norm
Prints one line per check and "[test] RESULT: PASS|FAIL"; exit code 0|1.
"""
import os
import sys
import shutil
import tempfile
import io
import contextlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'src', 'rpg_trajectory_evaluation'))
from trajectory import Trajectory  # noqa: E402
import transformations as tf  # noqa: E402

rng = np.random.default_rng(1234)
FAILS = []


def check(name, cond, msg):
    print('[test] {:<4} {:<48} {}'.format('ok' if cond else 'FAIL', name, msg))
    if not cond:
        FAILS.append(name)


def make_gt(n=3000, dt=0.05):
    """Lissajous-like 3D path (~ 100 m) with orientation following the velocity + some roll/pitch."""
    t = np.arange(n) * dt
    p = np.stack([10.0 * np.sin(0.05 * t), 6.0 * np.sin(0.1 * t + 0.3), 1.0 + 0.5 * np.sin(0.13 * t)], 1)
    v = np.gradient(p, dt, axis=0)
    q = []
    for i in range(n):
        yaw = np.arctan2(v[i, 1], v[i, 0])
        pitch = 0.1 * np.sin(0.2 * t[i])
        roll = 0.1 * np.cos(0.17 * t[i])
        q.append(tf.quaternion_from_euler(yaw, pitch, roll, 'rzyx'))  # [x, y, z, w]
    return t + 1.4e9, p, np.array(q)


def write(dirn, fn, t, p, q):
    np.savetxt(os.path.join(dirn, fn), np.column_stack([t, p, q]),
               header='timestamp tx ty tz qx qy qz qw', fmt='%.9f')


def quat_mult_R(R, q):
    T = np.eye(4)
    T[:3, :3] = R.dot(tf.quaternion_matrix(q)[:3, :3])
    return tf.quaternion_from_matrix(T)


def make_estimate(p_gt, q_gt, s, R, t, noise=0.0):
    """Estimate such that gt = s * R * est + t (+ noise in world frame)."""
    p_w = p_gt + (rng.normal(0.0, noise, p_gt.shape) if noise > 0 else 0.0)
    p_es = (R.T.dot((p_w - t).T)).T / s
    q_es = np.array([quat_mult_R(R.T, qi) for qi in q_gt])
    return p_es, q_es


def run_case(name, align_type, p_es, q_es, t_gt, p_gt, q_gt, n_frames=-1, rel_lens=(10.0, 20.0)):
    d = tempfile.mkdtemp(prefix='rpgtraj_' + name + '_')
    write(d, 'stamped_groundtruth.txt', t_gt, p_gt, q_gt)
    write(d, 'stamped_traj_estimate.txt', t_gt, p_es, q_es)
    with open(os.path.join(d, 'eval_cfg.yaml'), 'w') as f:
        f.write('align_type: {}\nalign_num_frames: {}\n'.format(align_type, n_frames))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        traj = Trajectory(d, preset_boxplot_distances=list(rel_lens))
        traj.compute_absolute_error()
        traj.compute_relative_errors()
        traj.write_errors_to_yaml()
    ok_files = os.path.exists(traj.abs_err_stats_fn)
    shutil.rmtree(d)
    return traj, ok_files


def rot_err_deg(Ra, Rb):
    c = (np.trace(Ra.T.dot(Rb)) - 1) / 2
    return np.degrees(np.arccos(np.clip(c, -1, 1)))


def main():
    t_gt, p_gt, q_gt = make_gt()
    length = np.sum(np.linalg.norm(np.diff(p_gt, axis=0), axis=1))
    print('[test] synthetic GT: {} poses, length {:.1f} m'.format(len(p_gt), length))

    R_true = tf.euler_matrix(0.7, -0.2, 0.3, 'rzyx')[:3, :3]
    t_true = np.array([3.0, -2.0, 0.5])
    s_true = 2.5

    # 1. sim3 noise-free
    p_es, q_es = make_estimate(p_gt, q_gt, s_true, R_true, t_true)
    tr, okf = run_case('sim3', 'sim3', p_es, q_es, t_gt, p_gt, q_gt)
    ate = tr.abs_errors['abs_e_trans_stats']['rmse']
    are = tr.abs_errors['abs_e_rot_stats']['rmse']
    re = max(np.max(tr.rel_errors[L]['rel_trans']) for L in tr.rel_errors)
    check('sim3 recovers scale', abs(tr.scale - s_true) < 1e-6, 's={:.6f} (true {})'.format(tr.scale, s_true))
    check('sim3 recovers rotation', rot_err_deg(tr.rot, R_true) < 1e-5,
          'dR={:.2e} deg'.format(rot_err_deg(tr.rot, R_true)))
    check('sim3 recovers translation', np.linalg.norm(tr.trans - t_true) < 1e-5,
          'dt={:.2e} m'.format(np.linalg.norm(tr.trans - t_true)))
    check('sim3 ATE ~ 0', ate < 1e-5 and are < 1e-3, 'ATE trans rmse={:.2e} m, rot rmse={:.2e} deg'.format(ate, are))
    check('sim3 RE ~ 0 (scale-corrected)', re < 1e-4, 'max rel trans err={:.2e} m'.format(re))
    check('stats yaml written', okf, '')

    # 2. se3 noise-free
    p_es, q_es = make_estimate(p_gt, q_gt, 1.0, R_true, t_true)
    tr, _ = run_case('se3', 'se3', p_es, q_es, t_gt, p_gt, q_gt)
    ate = tr.abs_errors['abs_e_trans_stats']['rmse']
    check('se3 recovers R,t (s=1)', rot_err_deg(tr.rot, R_true) < 1e-5 and
          np.linalg.norm(tr.trans - t_true) < 1e-5 and tr.scale == 1.0,
          'dR={:.2e} deg dt={:.2e} m s={}'.format(rot_err_deg(tr.rot, R_true),
                                                 np.linalg.norm(tr.trans - t_true), tr.scale))
    check('se3 ATE ~ 0', ate < 1e-5, 'ATE rmse={:.2e} m'.format(ate))

    # 3. posyaw (VIO: gravity observable -> only yaw + translation unobservable)
    R_yaw = tf.euler_matrix(1.1, 0, 0, 'rzyx')[:3, :3]
    p_es, q_es = make_estimate(p_gt, q_gt, 1.0, R_yaw, t_true)
    tr, _ = run_case('posyaw', 'posyaw', p_es, q_es, t_gt, p_gt, q_gt)
    ate = tr.abs_errors['abs_e_trans_stats']['rmse']
    check('posyaw (all frames) recovers yaw,t', rot_err_deg(tr.rot, R_yaw) < 1e-5 and
          np.linalg.norm(tr.trans - t_true) < 1e-5,
          'dR={:.2e} deg dt={:.2e} m ATE={:.2e} m'.format(rot_err_deg(tr.rot, R_yaw),
                                                          np.linalg.norm(tr.trans - t_true), ate))
    tr, _ = run_case('posyaw1', 'posyaw', p_es, q_es, t_gt, p_gt, q_gt, n_frames=1)
    ate1 = tr.abs_errors['abs_e_trans_stats']['rmse']
    check('posyaw (first frame) recovers yaw,t', rot_err_deg(tr.rot, R_yaw) < 1e-5 and ate1 < 1e-5,
          'dR={:.2e} deg ATE={:.2e} m'.format(rot_err_deg(tr.rot, R_yaw), ate1))

    # 4. sim3 + white position noise
    sigma = 0.05
    p_es, q_es = make_estimate(p_gt, q_gt, s_true, R_true, t_true, noise=sigma)
    tr, _ = run_case('noise', 'sim3', p_es, q_es, t_gt, p_gt, q_gt)
    ate = tr.abs_errors['abs_e_trans_stats']['rmse']
    expected = sigma * np.sqrt(3)
    check('sim3+noise ATE ~ sigma*sqrt(3)', abs(ate - expected) / expected < 0.05,
          'ATE rmse={:.4f} m, expected {:.4f} m; s={:.4f}'.format(ate, expected, tr.scale))

    # 5. se3 + 2% scale error -> relative translation error ~ 2% of the displacement
    p_es, q_es = make_estimate(p_gt, q_gt, 1.0 / 1.02, R_true, t_true)
    tr, _ = run_case('scale', 'se3', p_es, q_es, t_gt, p_gt, q_gt, rel_lens=(5.0,))
    rel = tr.rel_errors[5.0]
    med_perc = np.median(rel['rel_trans_perc'])
    # error = 0.02*|displacement| <= 0.02*distance; on a 5 m sub-trajectory of this smooth path
    # the displacement is close to the travelled distance
    check('se3+2% scale: RE ~ 2%', 1.6 < med_perc <= 2.0 + 0.5,
          'median rel trans err={:.3f}% (n={}), rot err={:.2e} deg'.format(
              med_perc, len(rel['rel_trans_perc']), np.max(rel['rel_rot'])))

    # 6. none: constant offset, no alignment
    off = np.array([0.3, -0.4, 0.0])
    p_es, q_es = make_estimate(p_gt, q_gt, 1.0, np.eye(3), off)
    tr, _ = run_case('none', 'none', p_es, q_es, t_gt, p_gt, q_gt)
    ate = tr.abs_errors['abs_e_trans_stats']['rmse']
    check('none: ATE == offset norm', abs(ate - 0.5) < 1e-6, 'ATE rmse={:.6f} m (expected 0.5)'.format(ate))

    print('[test] RESULT: {} ({} checks failed)'.format('FAIL' if FAILS else 'PASS', len(FAILS)))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
