"""核对提交文件。默认只读，不会启动 Arena。--reports 另查本次构建的本地报告。"""
import argparse
import csv
import json
import math
import runpy
import statistics
import struct
from pathlib import Path

import olefile

from arena_animation import bitmap

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "processed_data"
MODELS = ROOT / "arena_model"
ANALYZER = DATA / "output_analyzer_dat"
DEMO_FILES = {"S0": "S0_Baseline", "S4": "S4_Combined"}


def rows(filename):
    with (DATA / filename).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_dat(name, metric, expected, n):
    path = ANALYZER / f"{name}_{metric}_wait.dat"
    payload = path.read_bytes().split(b"\x1a", 1)[1]
    obs = [(x, y) for x, y in struct.iter_unpack("<dd", payload) if x > 0]
    require([x for x, _ in obs] == list(range(1, n + 1)), f"Replication order: {path}")
    require(abs(statistics.mean(v for _, v in obs) - expected) < .00065, f"Mean: {path}")


def check_map(scenario, name):
    fp = MODELS / f"WestGate_{name}.doe"
    expected = bitmap(scenario)
    with olefile.OleFileIO(str(fp)) as doc:
        graphics = [k for k in doc.listdir() if doc.get_size(k) == len(expected)]
        require(any(doc.openstream(k).read()[54:] == expected[54:] for k in graphics),
                f"Embedded map missing or out of date: {fp}")


def check_run_reports(results):
    parse = runpy.run_path(str(ROOT / "scripts" / "04_run_experiments.py"))["parse_out_replications"]
    for name, row in results.items():
        reps = parse(DATA / "_tmp_exp_run" / (name + ".out"))
        require(len(reps) == int(row["replications"]), f"Missing replications for {name}")
        diverted = rejected = 0
        for rep in reps:
            ds, tally = rep["dstat"], rep["tally"]
            arrivals = ds["CountJoinsHistory"]["final"]
            waiting = ds["Total_Snake_Queue"]["final"]
            finished = tally["Tally_Vis_TotalWait"]["obs"]
            require(arrivals == finished + waiting, f"Visitor balance for {name}")
            no = ds["CountRejectionsHistory"]["final"]
            redirected = rep["output"]["Out_Redirected_Cnt"]
            require(0 <= redirected <= no <= finished, f"Refusal balance for {name}")
            diverted += redirected
            rejected += no
        require(abs(100 * diverted / rejected - float(row["realized_redirect_pct"])) <= .0051,
                f"Realized redirect share for {name}")
        if name in DEMO_FILES.values():
            demo = parse(MODELS / "_tmp_build" / f"WestGate_{name}.out")
            require(len(demo) == 1, f"Expected one demo replication for {name}")
            for group, keys in [
                ("tally", ["Tally_Vis_TotalWait", "Tally_Campus_WaitSec", "Tally_Stroller_Wait",
                           "Tally_Campus_Over30s"]),
                ("dstat", ["Total_Snake_Queue", "Tidal_Gate_Active", "Res_Gate_Mid.Utilization",
                           "Res_Gate_Right.Utilization"]),
            ]:
                for key in keys:
                    require(demo[0][group][key] == reps[0][group][key],
                            f"Demo / experiment disagreement for {name}: {key}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", action="store_true")
    args = parser.parse_args()
    params = json.loads((DATA / "arena_model_parameters.json").read_text(encoding="utf-8"))
    default, high = params["redirect_share"], params["redirect_share_high"]
    require(0 <= default < high <= 1, "Check redirection probabilities")
    table = rows("arena_multi_rep_results.csv")
    results = {row["scenario"]: row for row in table}
    q = json.loads((DATA / "arena_q_trajectories.json").read_text(encoding="utf-8"))
    stress = {"Sens_Redirect30", "Sens_Redirect30_S4"}
    require(len(table) == len(results) == 16 and set(results) == set(q) and stress <= set(results),
            "Missing or duplicate scenario")
    for name, row in results.items():
        p = high if name in stress else default
        require(float(row["redirect_share"]) == p, f"Wrong redirect probability for {name}")
        require(len(q[name]) == 16 and int(row["replications"]) == 30, f"Run size for {name}")
        require(math.isclose(float(row["vis_redirected"]) + float(row["vis_leaving"]),
                             float(row["vis_rejected"]), abs_tol=.061), f"Exit balance for {name}")
        for metric, unit in (("vis", "min"), ("campus", "sec")):
            check_dat(name, metric, float(row[f"{metric}_wait_avg_{unit}"]), 30)
    for scenario, name in DEMO_FILES.items():
        check_map(scenario, name)
    require(len(rows("wait_validation_comparison.csv")) == 14, "Waiting times")
    require(len(rows("split_validation_comparison.csv")) == 7, "Counting windows")
    require(len(rows("queue_validation_comparison.csv")) == 16, "Queue snapshots")
    if args.reports:
        check_run_reports(results)
    print(f"Verified two maps, {len(results)} scenarios, {2*len(results)} DAT files and field comparisons.")


if __name__ == "__main__":
    main()
