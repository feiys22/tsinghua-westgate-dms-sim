"""复核确定分段参数时的历史实验（转入比例 0%），不重选正式参数。

传 --rerun 用 Arena 重做候选试验。不会改正式模型或正式实验文件。
"""
import argparse
import csv
import json
from pathlib import Path
import importlib.util
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "processed_data"
OUT = DATA / "queue_calibration_trials.csv"
TMP = DATA / "_tmp_calibration"
N = 30


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def trials(params):
    cal = params["calibration"]
    # 先比较四组配对倍率和原推算值，再固定第一轮中选倍率比较三个整分钟切点。
    for a, b in [(cal["flow_based_factor"], 1.0), (.65, 1.1), (.60, 1.2), (.55, 1.3), (.50, 1.4)]:
        yield "factors", a, b, cal["end_elapsed_min"]
    for minute in [30, 31, 32]:
        yield "end_minute", .55, 1.30, round(minute-params["start_min_after_1300"], 7)


def tabulate(params, snapshots, trajectories):
    records = []
    for (stage, a, b, stop), series in zip(trials(params), trajectories, strict=True):
        values = {r["clock_hms"]: float(v) for r,v in zip(snapshots, series, strict=True)}
        errors = [abs(values[r["clock_hms"]] - int(r["observed_queue"])) for r in snapshots]
        end = int((stop + params["start_min_after_1300"])*60 + 1e-6)
        records.append(dict(stage=stage, replications=N, recovery_factor=a, late_factor=b,
                            end_clock=f"13:{end//60:02}:{end%60:02}", stop_elapsed_min=stop,
                            mae_people=round(mean(errors), 4), **values))
    return records


def write(rows):
    with OUT.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def compare_wait_inputs(runner, replay_folder, replay_name):
    """同一批 14 个时刻，分开比较到达方式和系数，不让等待数据参与队长评分。"""
    timers = read(DATA/"validation_wait_samples.csv")
    old = {r["time"]: float(r["previous_S0"])*60 for r in read(DATA/"baseline_reference_20261213.csv")
           if r["metric"]=="wait_min"}
    records = [dict(entry=r["enter_clock_hms"], observed_sec=float(r["wait_sec"]),
                    previous_sec=round(old[r["enter_clock_hms"]], 1),
                    role="calibration" if int(r["sample_idx"])<=2 else "check") for r in timers]
    for field, folder, name in [
        ("replay_only_sec", replay_folder, replay_name),
        ("refit_only_sec", replay_folder, "Cal_Schedule0"),
        ("replay_and_refit_sec", replay_folder, "Cal_Trial6"),
    ]:
        entry, head = [[runner.expand_counter(s) for s in runner.read_dstat(folder/(name+suffix),N)]
                       for suffix in ("_joins.dat", "_heads.dat")]
        for r, timer in zip(records,timers,strict=True):
            t = float(timer["enter_elapsed_min"])
            groups = [[(h-j)*60 for j,h in zip(arr,dep) if abs(j-t)<=.5] for arr,dep in zip(entry,head)]
            r[field] = round(mean(mean(g) for g in groups if g),1)
    with (DATA/"wait_input_comparison.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)


def simulate(params):
    import win32com.client
    spec = importlib.util.spec_from_file_location("experiments", ROOT/"scripts/04_run_experiments.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    TMP.mkdir(exist_ok=True)
    (TMP/"dat").mkdir(exist_ok=True)
    runner.TMP_DIR = str(TMP)
    runner.DAT_DIR = str(TMP/"dat")
    builder = runner.load_builder()
    app = win32com.client.gencache.EnsureDispatch("Arena.Application")
    app.Visible = True
    first = None
    for idx, (_, a, b, stop) in enumerate(trials(params)):
        name = f"Cal_Trial{idx}"
        controls = {"Ctrl_Recovery": a, "Ctrl_LateFactor": b, "Ctrl_EndRecovery": stop,
                    "Ctrl_RedirectShare": 0}
        _, q = runner.run_one_scenario(app, builder, name, controls, n_reps=N, template=first)
        first = first or str(TMP/(name+".doe"))
        print(name, a, b, stop, flush=True)
        yield q
    # 不混入 04 输出的 10% 转入实验。第六号候选是 13:31 切换的历史定稿。
    runner.run_one_scenario(app, builder, "Cal_Schedule0", {"Ctrl_RedirectShare": 0},
                            n_reps=N, replay=False)
    compare_wait_inputs(runner, TMP, "Cal_Trial0")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rerun", action="store_true")
    args = parser.parse_args()
    params = json.loads((DATA/"arena_model_parameters.json").read_text(encoding="utf8"))
    snaps = read(DATA/"validation_queue_trajectory.csv")[1:-1]
    if args.rerun:
        table = tabulate(params, snaps, simulate(params))
        write(table)
    else:
        saved = read(OUT)
        table = tabulate(params, snaps, [[r[s["clock_hms"]] for s in snaps] for r in saved])
        for old, new in zip(saved, table, strict=True):
            for key, val in new.items():
                if str(val) != old[key]:
                    raise ValueError(f"Different value for {key}, recompute calibration")
    audit = [r for r in read(DATA/"wait_input_comparison.csv") if r["role"]=="check"]
    for field in ("previous_sec","replay_only_sec","refit_only_sec","replay_and_refit_sec"):
        print(field, round(mean(abs(float(r[field])-float(r["observed_sec"])) for r in audit),1))
    best = min(table, key=lambda r:r["mae_people"])
    print("Lowest queue MAE among tested configurations", best["recovery_factor"],
          best["late_factor"], best["end_clock"], best["mae_people"])
    cal = params["calibration"]
    if (best["recovery_factor"], best["late_factor"], best["stop_elapsed_min"]) != (
            cal["recovery_factor"], cal["late_factor"], cal["recovery_stop_min"]):
        raise ValueError("Review updated evidence before changing model coefficients")


if __name__ == "__main__":
    main()
