# -*- coding: utf-8 -*-
"""Supplementary Arena 16.20 stress & operational-boundary experiments (30 reps each).

Runs completely isolated from the 31 core policy scenarios in processed_data/_tmp_stress/
and writes processed_data/policy_stress.csv without modifying WestGate_Baseline.doe,
WestGate_Optimized.doe, or policy_results.csv.
"""

import csv
import importlib
import math
import os
import shutil
import time
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "processed_data"
WORK = DATA / "_tmp_stress"
WORK.mkdir(parents=True, exist_ok=True)
os.environ.update(TEMP=str(WORK), TMP=str(WORK), MPLCONFIGDIR=str(WORK))

g = importlib.import_module("14_global")
runner = g.runner
base = g.base
b = g.b
N = g.N


def extract_summary(sid, group, vis_scale, cam_scale, arrival_mode, params, out_path, vis_dat, cam_dat, tidal_dat):
    reps = runner.parse_out_replications(out_path)
    vis_vals = g.series(vis_dat)
    cam_vals = g.series(cam_dat)
    tidal_hist = runner.read_dstat(tidal_dat, N)
    if len(reps) != N or len(vis_vals) != N or len(cam_vals) != N:
        raise ValueError(f"Replication count mismatch in {sid}")

    over30 = [r["tally"]["Tally_Campus_Over30s"]["avg"] * 100.0 for r in reps]
    pos_pct = [r["tally"]["Campus_Positive"]["avg"] * 100.0 for r in reps]
    if_q = [c / (p / 100.0) if p > 0 else 0.0 for c, p in zip(cam_vals, pos_pct)]
    avg_q = [r["dstat"]["Total_Snake_Queue"]["avg"] for r in reps]
    rem_q = [r["dstat"]["Total_Snake_Queue"]["final"] for r in reps]
    active = [r["dstat"]["Tidal_Gate_Active"]["avg"] * 100.0 for r in reps]
    openings = [
        sum(int(a[1] == 0 and b_[1] == 1) for a, b_ in zip(ts, ts[1:]))
        for ts in tidal_hist
    ]
    shared = [r["output"]["Out_Vis_UsedTidal_Cnt"] for r in reps]
    util_mid = [r["dstat"]["Res_Gate_Mid.Utilization"]["avg"] * 100.0 for r in reps]
    util_right = [r["dstat"]["Res_Gate_Right.Utilization"]["avg"] * 100.0 for r in reps]
    util_c1 = [r["dstat"]["Res_Campus_Fixed.Utilization"]["avg"] * 100.0 for r in reps]
    util_c2 = [r["dstat"]["Res_Campus_Tidal.Utilization"]["avg"] * 100.0 for r in reps]

    v_mu, v_hw = runner.mean_hw95(vis_vals)
    c_mu, c_hw = runner.mean_hw95(cam_vals)
    o_mu, o_hw = runner.mean_hw95(over30)
    q_mu, q_hw = runner.mean_hw95(avg_q)
    r_mu, r_hw = runner.mean_hw95(rem_q)

    ideal_runs = sum(c <= 10.0 and o <= 3.0 for c, o in zip(cam_vals, over30))
    accept_runs = sum(c <= 15.0 and o <= 5.0 for c, o in zip(cam_vals, over30))

    return dict(
        scenario=sid,
        group=group,
        arrival_mode=arrival_mode,
        visitor_scale=vis_scale,
        campus_scale=cam_scale,
        borrow=params["Ctrl_BorrowMode"],
        open_th=params["Ctrl_TidalOpen"],
        close_th=params["Ctrl_TidalClose"],
        visitor=round(v_mu, 4),
        visitor_hw=round(v_hw, 4),
        campus=round(c_mu, 4),
        campus_hw=round(c_hw, 4),
        over30=round(o_mu, 4),
        over30_hw=round(o_hw, 4),
        queued_pct=round(mean(pos_pct), 2),
        if_queued=round(mean(if_q), 3),
        queue=round(q_mu, 3),
        queue_hw=round(q_hw, 3),
        remaining=round(r_mu, 2),
        remaining_hw=round(r_hw, 2),
        active=round(mean(active), 2),
        openings=round(mean(openings), 2),
        shared=round(mean(shared), 2),
        util_mid=round(mean(util_mid), 2),
        util_right=round(mean(util_right), 2),
        util_campus_fixed=round(mean(util_c1), 2),
        util_campus_tidal=round(mean(util_c2), 2),
        ideal_runs=ideal_runs,
        acceptable_runs=accept_runs,
        ideal_means=int(c_mu <= 10.0 and o_mu <= 3.0),
        acceptable_means=int(c_mu <= 15.0 and o_mu <= 5.0),
    )


def run_batch(app, replay, vis_scale, cases):
    """Build one clean batch model for a given (replay, vis_scale) and run all cases."""
    stem = f"Stress_{'Rep' if replay else 'Sch'}_{int(round(vis_scale * 100))}"
    fp = WORK / f"{stem}.doe"
    m = b.build_master_model(
        app,
        str(fp),
        ctrl_overrides=base.FLAT,
        demand_scale=vis_scale,
        n_reps=N,
        add_animation=False,
        replay=replay,
    )
    rows = []
    walk_base = 60.0 / b.PARAMS["campus_walk_batches_per_hr"]
    bike_base = 60.0 / b.PARAMS["campus_bike_batches_per_hr"]
    try:
        runner.attach_experiment_probes(b, m, stem)
        g.prepare(m, True)
        base.module(m, "DStat_Tidal_Active").SetData("DOutputFile", f"{stem}_tidal.dat")
        m.BatchMode = m.QuietMode = m.DisableReportDatabase = True

        for sid, group, cam_scale, params in cases:
            t0 = time.time()
            g.configure_gate_rules(m, params)
            for k, v in params.items():
                base.module(m, k).SetData("Initial Value(1)", str(v))
            base.module(m, "Campus Walk").SetData("Value", f"{walk_base / cam_scale:.6f}")
            base.module(m, "Campus Bike").SetData("Value", f"{bike_base / cam_scale:.6f}")
            m.SaveAs(str(fp))
            if m.AreDemoLimitsExceeded:
                raise RuntimeError(f"Demo limit exceeded before {sid}")
            m.Go(1)
            if m.State != 12:
                err = fp.with_suffix(".err")
                raise RuntimeError(f"{sid} failed: {err.read_text(encoding='latin1')[:1200] if err.exists() else m.State}")
            m.End()
            if m.AreDemoLimitsExceeded:
                raise RuntimeError(f"Demo limit exceeded after {sid}")

            row = extract_summary(
                sid=sid,
                group=group,
                vis_scale=vis_scale,
                cam_scale=cam_scale,
                arrival_mode="replay" if replay else "schedule",
                params=params,
                out_path=WORK / f"{stem}.out",
                vis_dat=WORK / f"{stem}_vis_wait.dat",
                cam_dat=WORK / f"{stem}_campus_wait.dat",
                tidal_dat=WORK / f"{stem}_tidal.dat",
            )
            rows.append(row)
            print(
                f"  [{sid:16s}] vis={row['visitor']:.2f}±{row['visitor_hw']:.2f}m | "
                f"cam={row['campus']:.2f}±{row['campus_hw']:.2f}s (>30s={row['over30']:.2f}%, "
                f"ideal={row['ideal_runs']}/30, acc={row['acceptable_runs']}/30) | "
                f"rem={row['remaining']:.1f} | act={row['active']:.1f}% | {time.time()-t0:.1f}s",
                flush=True,
            )
    finally:
        if m.State not in (0, 2):
            m.End()
        m.QuietMode = True
        m.Close()
    for ext in (".doe", ".Backup.doe", ".p", ".opw", ".out", ".dsn", ".err"):
        (WORK / f"{stem}{ext}").unlink(missing_ok=True)
    return rows


def main():
    t_all = time.time()
    app = runner.win32com.client.gencache.EnsureDispatch("Arena.Application")
    all_rows = []

    # 1. Exact Sunday replay: combined dynamic threshold check + campus traffic surge matrix
    replay_cases = [
        ("Comb_T20_5", "combined_threshold", 1.0, g.policy(0.1, True, (20, 5))),
        ("Comb_T40_15", "combined_threshold", 1.0, g.policy(0.1, True, (40, 15))),
    ]
    for cam_scale in (1.5, 1.8, 2.0, 2.2):
        tag = f"Cam{int(round(cam_scale * 100))}"
        replay_cases.extend([
            (f"{tag}_Both", "campus_surge", cam_scale, g.policy(0.1, True, None)),
            (f"{tag}_Dynamic", "campus_surge", cam_scale, g.policy(0.1, True, (10, 5))),
            (f"{tag}_Full", "campus_surge", cam_scale, g.policy(0.1, True, (0, 0))),
        ])
    print("=== Batch 1: Replay (Combined Thresholds + Campus Surge) ===", flush=True)
    all_rows.extend(run_batch(app, replay=True, vis_scale=1.0, cases=replay_cases))

    # 2. Stochastic NHPP batch Schedule: 1.0x cross-check + 1.2x / 1.3x visitor demand surge
    for vis_scale in (1.0, 1.2, 1.3):
        tag = f"Vis{int(round(vis_scale * 100))}"
        vis_cases = [
            (f"{tag}_S0", "visitor_surge", 1.0, g.policy()),
            (f"{tag}_Both", "visitor_surge", 1.0, g.policy(0.1, True, None)),
            (f"{tag}_Dynamic", "visitor_surge", 1.0, g.policy(0.1, True, (10, 5))),
            (f"{tag}_Full", "visitor_surge", 1.0, g.policy(0.1, True, (0, 0))),
        ]
        print(f"=== Batch Visitor Surge {vis_scale:.1f}x (NHPP Schedule) ===", flush=True)
        all_rows.extend(run_batch(app, replay=False, vis_scale=vis_scale, cases=vis_cases))

    out_csv = DATA / "policy_stress.csv"
    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    print(f"Saved {len(all_rows)} stress scenarios to {out_csv} in {time.time() - t_all:.1f}s")


if __name__ == "__main__":
    main()
