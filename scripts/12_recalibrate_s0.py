"""S0-only experiment. Keep fitted service times and vary one FIFO routing rule."""
import argparse
from bisect import bisect_right
import csv
import importlib.util
import json
import os
from pathlib import Path
import shutil
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "processed_data"
WORK = DATA / "_tmp_s0"
N = 30
FLAT = dict(Ctrl_PeakFactor=1, Ctrl_Recovery=1, Ctrl_LateFactor=1)
GRID = list(range(0, 101, 10))
MODEL = "WestGate_S0_Routing"
REFIT = "WestGate_S0_Refit"


def load_runner():
    WORK.mkdir(parents=True, exist_ok=True)
    os.environ.update(TEMP=str(WORK), TMP=str(WORK), MPLCONFIGDIR=str(WORK / "mpl"))
    spec = importlib.util.spec_from_file_location("experiments", ROOT / "scripts/04_run_experiments.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    runner.TMP_DIR = str(WORK)
    runner.DAT_DIR = str(WORK / "dat")
    Path(runner.DAT_DIR).mkdir(parents=True, exist_ok=True)
    return runner


def module(m, name):
    i = m.Modules.FindByData("Name", name)
    if i <= 0:
        raise KeyError(name)
    return m.Modules.Item(i)


def change_routing(m, builder, p, batch):
    """One preference per FIFO head, never redraw on a Hold condition scan."""
    for key, val in FLAT.items():
        module(m, key).SetData("Initial Value(1)", str(val))
    builder.create_var(m, "Ctrl_MidOnly", init_val=p)
    # The very first visitor sees two empty gates. Subsequent draws use stream 8.
    builder.create_var(m, "Var_NextPref", init_val=1)
    hold = module(m, "South Snake Queue")
    mid = "(NQ(Mid ID Turnstile.Queue) + NR(Res_Gate_Mid))"
    right = "(NQ(Right ID Turnstile.Queue) + NR(Res_Gate_Right))"
    hold.SetData("Condition", f"({mid} < 3) || (({right} < 3) && (Var_NextPref >= Ctrl_MidOnly))")
    stamp = module(m, "Measure Sidewalk Wait")
    # The batch model already has a second assignment to count departures.
    i = 3 if batch else 2
    stamp.SetData(f"Type({i})", "Attribute")
    stamp.SetData(f"AName({i})", "Attr_Choice")
    stamp.SetData(f"Value({i})", "Var_NextPref")
    stamp.SetData(f"Type({i+1})", "Variable")
    stamp.SetData(f"VName({i+1})", "Var_NextPref")
    stamp.SetData(f"Value({i+1})", "UNIF(0,1,8)")
    # Zero always selects the middle when it has room under S0's original rule.
    module(m, "Draw Gate Choices").SetData(
        "Value(2)", "(Attr_Choice >= Ctrl_MidOnly) * UNIF(0,1,8)")
    m.ProjectTitle = "West Gate S0 - fixed service distributions, FIFO routing experiment"


def template(app, builder):
    base = WORK / "S0_Original.doe"
    path = WORK / "Template.doe"
    shutil.copyfile(base, path)
    m = app.Models.Open(str(path))
    m.QuietMode = True
    try:
        change_routing(m, builder, 0, True)
        m.SaveAs(str(path))
    finally:
        m.Close()
    return str(path)


def run_grid(runner):
    builder = runner.load_builder()
    app = runner.win32com.client.gencache.EnsureDispatch("Arena.Application")
    print("Arena ready", app.Models.Count, flush=True)
    rows = []
    def run(name, controls, src):
        print("Running", name, flush=True)
        row, _ = runner.run_one_scenario(app, builder, name, controls, n_reps=N, template=src)
        print(name, row["queue_mae"], row["vis_wait_avg_min"], row["util_mid"], row["util_right"], flush=True)
        rows.append(row)
        (WORK / "runs.json").write_text(json.dumps(rows), encoding="utf8")
    run("S0_Original", {}, None)
    run("S0_Flat", FLAT, str(WORK / "S0_Original.doe"))
    src = template(app, builder)
    for percent in GRID:
        run(f"S0_M{percent:03}", {**FLAT, "Ctrl_MidOnly": percent / 100}, src)


def read_csv(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def save_csv(name, rows):
    with (DATA / name).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def evaluate(runner, row):
    sid = row["scenario"]
    def times(key):
        return [runner.expand_counter(s) for s in runner.read_dstat(WORK / f"{sid}_{key}.dat", N)]
    joins, heads, passed, rejected = map(times, ("joins", "heads", "passed", "rejected"))
    reps = runner.parse_out_replications(WORK / f"{sid}.out")
    for j, h, ok, no, rep in zip(joins, heads, passed, rejected, reps, strict=True):
        tally = rep["tally"]["Tally_Vis_TotalWait"]
        waits = [b-a for a, b in zip(j, h)]
        if (len(j) != 1652 or len(h) != tally["obs"] or min(waits) < -1e-6
                or abs(mean(waits)-tally["avg"]) > .001 or len(ok)+len(no) > len(h)):
            raise ValueError(f"FIFO or gate count mismatch in {sid}")
    details = []
    def add(kind, when, obs, vals, t):
        # Do not silently average across the few replications that finish a late cohort.
        complete = len(vals) == N
        if complete:
            avg, hw = runner.mean_hw95(vals)
        details.append(dict(scenario=sid, metric=kind, time=when,
                            sample="fit" if t < 33 else "check", observed=obs,
                            complete_reps=len(vals), simulated=round(avg, 4) if complete else "",
                            hw95=round(hw, 4) if complete else "",
                            error=round(avg-obs, 4) if complete else ""))
    offset = json.loads((DATA / "arena_model_parameters.json").read_text(encoding="utf8"))["start_min_after_1300"]
    for r in read_csv("validation_queue_trajectory.csv")[1:-1]:
        t = float(r["elapsed_min"])
        add("queue", r["clock_hms"], int(r["observed_queue"]),
            [bisect_right(j,t)-bisect_right(h,t) for j,h in zip(joins,heads)], t+offset)
    timers = read_csv("validation_wait_samples.csv")
    for r in timers:
        t = float(r["enter_elapsed_min"])
        vals = []
        for j,h in zip(joins,heads):
            cohort = [i for i,x in enumerate(j) if abs(x-t) <= .5]
            if cohort and cohort[-1] < len(h):
                vals.append(mean((h[i]-j[i])*60 for i in cohort))
        add("wait_sec", r["enter_clock_hms"], float(r["wait_sec"]), vals, t+offset)
    for r in read_csv("split_windows.csv"):
        a, b = float(r["start_elapsed_min"]), float(r["end_elapsed_min"])
        if a < 0:
            continue
        vals = [bisect_right(x,b)-bisect_right(x,a)+bisect_right(y,b)-bisect_right(y,a)
                for x,y in zip(passed,rejected)]
        add("processed", r["start_hms"], int(r["total_people"]), vals, b+offset)
    stats = dict(scenario=sid, mid_only=int(sid[4:])/100 if sid.startswith("S0_M") else "",
                 replications=N)
    # The flow implied by two FIFO ranks can be compared with the SAME duration
    # under guaranteed backlog, without using the original long-queue estimate.
    a, b = (float(timers[i]["exit_elapsed_min"]) for i in (1,2))
    for key, start in (("track23", a), ("backlog", .5)):
        vals = [bisect_right(h,start+b-a)-bisect_right(h,start) for h in heads]
        if key == "backlog" and any(bisect_right(h,start+b-a) >= 266 for h in heads):
            raise ValueError("Initial backlog exhausted during diagnostic")
        stats[key+"_heads_mean"] = round(mean(vals),2)
        stats[key+"_heads_min"] = min(vals)
        stats[key+"_heads_max"] = max(vals)
    # Equal weight by metric. Normalize each training MAE by its own observed mean.
    loss, full = [], []
    for kind, counts in [("queue",(6,10)), ("wait_sec",(4,10)), ("processed",(1,5))]:
        for sample, size in zip(("fit","check","all"), (*counts, sum(counts))):
            group = [d for d in details if d["metric"] == kind and
                     (sample == "all" or d["sample"] == sample)]
            if len(group) != size:
                raise ValueError(f"Unexpected {kind} {sample} count")
            if any(d["complete_reps"] < N for d in group):
                if sample == "fit":
                    raise ValueError("Training cohort censored")
                stats[f"{kind}_{sample}_mae"] = ""
                continue
            mae = mean(abs(d["error"]) for d in group)
            stats[f"{kind}_{sample}_mae"] = round(mae,3)
            if sample == "fit":
                loss.append(mae/mean(d["observed"] for d in group))
            if sample == "all":
                full.append(mae/mean(d["observed"] for d in group))
    stats["fit_loss"] = round(mean(loss),6)
    stats["all_loss"] = round(mean(full),6) if len(full) == 3 else ""
    # Common comparison before the final tracking observation at 14:25:51.
    checks = [d for d in details if d["metric"] == "wait_sec" and d["sample"] == "check"][:-1]
    stats["wait_sec_first9_check_mae"] = (round(mean(abs(d["error"]) for d in checks),3)
                                          if all(d["complete_reps"] == N for d in checks) else "")
    for field in ("vis_wait_avg_min","vis_wait_hw95_min","vis_early_wait_min",
                  "remaining_sidewalk","util_mid","util_right","campus_wait_avg_sec"):
        stats[field] = row[field]
    return stats, details


def analyse(runner):
    summary, details = [], []
    for row in json.loads((WORK / "runs.json").read_text(encoding="utf8")):
        stats, entries = evaluate(runner, row)
        summary.append(stats)
        details.extend(entries)
        print(stats["scenario"], stats["fit_loss"], stats["queue_all_mae"],
              stats["wait_sec_all_mae"], stats["processed_all_mae"])
    trials = [s for s in summary if s["mid_only"] != ""]
    best = min(trials, key=lambda x:x["fit_loss"])
    # Exploratory only. This reuses the checks, so they no longer validate this fit.
    refit = min((s for s in trials if s["all_loss"] != ""), key=lambda x:x["all_loss"])
    if [s["scenario"] for s in summary] != ["S0_Original","S0_Flat"] + [f"S0_M{p:03}" for p in GRID]:
        raise ValueError("Grid incomplete")
    save_csv("s0_routing_results.csv", summary)
    save_csv("s0_routing_checks.csv", details)
    return best, refit


def make_demo(runner, best, stem):
    """Work on a copy, keep original animation and check against the batch run."""
    app = runner.win32com.client.gencache.EnsureDispatch("Arena.Application")
    builder = runner.load_builder()
    models = ROOT / "arena_model"
    fp = WORK / (stem + ".doe")
    shutil.copyfile(models / "WestGate_S0_Baseline.doe", fp)
    m = app.Models.Open(str(fp))
    m.QuietMode = True
    try:
        change_routing(m, builder, best["mid_only"], False)
        for name, kind in (("Out_Vis_Wait_Avg", "vis"), ("Out_Campus_Wait_Avg", "campus")):
            module(m, name).SetData("DOutputFile", f"{stem}_{kind}_wait.dat")
        m.SaveAs(str(fp))
    finally:
        m.Close()
    builder.verify_model_on_disk(app, fp, {**FLAT, "Ctrl_MidOnly": best["mid_only"],
        "Ctrl_RedirectShare": builder.REDIRECT_SHARE, "Ctrl_ReminderGain": 0,
        "Ctrl_MidTie": .7, "Ctrl_MidLonger": .2, "Ctrl_BorrowMode": 0})
    demo = runner.parse_out_replications(fp.with_suffix(".out"))
    batch = runner.parse_out_replications(WORK / (best["scenario"] + ".out"))
    if len(demo) != 1:
        raise ValueError("Expected a single animation replication")
    for category, keys in [("tally", ("Tally_Vis_TotalWait","Tally_Campus_WaitSec","Tally_Campus_Over30s")),
                           ("dstat", ("Total_Snake_Queue","Res_Gate_Mid.Utilization","Res_Gate_Right.Utilization"))]:
        for key in keys:
            if demo[0][category][key] != batch[0][category][key]:
                raise ValueError(f"First replication mismatch: {key}")
    shutil.copyfile(fp, models / fp.name)
    print("Verified", fp.name)


def plot(best, refit):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    import numpy as np
    rows = read_csv("s0_routing_checks.csv")
    def series(key, sid):
        return [r for r in rows if r["metric"] == key and r["scenario"] == sid]
    navy = "#172e43"
    plt.rcParams.update({"font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
                         "text.color": navy, "xtick.color": "#495e70", "ytick.color": "#495e70",
                         "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                         "axes.spines.bottom": False, "axes.axisbelow": True, "xtick.major.size": 0,
                         "ytick.major.size": 0, "axes.unicode_minus": False})
    fig = plt.figure(figsize=(14, 8))
    spec = fig.add_gridspec(2, 2, left=.055, right=.975, bottom=.145, top=.79, hspace=.50, wspace=.16)
    axes = [fig.add_subplot(spec[0,:]), fig.add_subplot(spec[1,0]), fig.add_subplot(spec[1,1])]
    cases = [("S0_Original","原三段倍率","#bd6335"), ("S0_Flat","只取消倍率","#8491a7"),
             (best["scenario"],f"早段选参  p = {best['mid_only']:.0%}","#7661a6"),
             (refit["scenario"],f"全段拟合  p = {refit['mid_only']:.0%}","#007f7b")]
    fig.text(.05,.922,"西门 S0    固定实测服务分布后，选道偏好能解释队伍变化吗？",fontsize=19,weight="bold")
    keys = [Line2D([],[],color=navy,marker="o",linestyle="",label="现场记录")]
    keys += [Line2D([],[],color=c,lw=3,label=label) for _,label,c in cases]
    fig.legend(handles=keys, ncol=5, loc="upper left", bbox_to_anchor=(.044,.902),frameon=False,fontsize=11)
    for ax, key, title in zip(axes, ("queue","wait_sec","processed"),
                              ("人行道队长（人）","跟踪游客等待（分钟，按入队时刻）","约五分钟内通过与劝离合计（人）")):
        ax.set_title(title, loc="left", weight="bold", pad=10, fontsize=12)
        data = series(key,"S0_Original")
        x = np.arange(len(data))
        n = sum(r["sample"]=="fit" for r in data)
        scale = 60 if key == "wait_sec" else 1
        ax.axvspan(-.5,n-.5,color="#f2f5f9",zorder=0)
        for j,(sid,label,c) in enumerate(cases):
            vals = [float(r["simulated"])/scale if r["simulated"] else np.nan for r in series(key,sid)]
            if key == "queue":
                ax.plot(x,vals,lw=2.6,color=c)
            else:
                ax.bar(x+(j-1.5)*.20,vals,.19,color=c)
        ax.scatter(x,[float(r["observed"])/scale for r in data],s=42,color=navy,edgecolors="white",zorder=4)
        ax.set_xticks(x,[r["time"][:5] for r in data],rotation=42 if key=="wait_sec" else 0,fontsize=9)
        ax.set_xlim(-.5,len(x)-.5)
        ax.set_ylim(bottom=0,top=ax.get_ylim()[1]*1.06)
        ax.grid(axis="y",color="#dce4eb",lw=.7)
    fig.text(.05,.045,"灰底为早段，白底仅用于检验早段选参方案。全段拟合使用两段数据。按观测顺序等距排布，柱与线为 30 轮均值，等待组未全部到达队首时留空。",fontsize=10)
    fig.savefig(ROOT / "report/figures/s0_routing_check.png", dpi=155)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse", action="store_true", help="Use the last complete local 12 grid")
    parser.add_argument("--analyse-only", action="store_true", help="Skip animation rebuild")
    args = parser.parse_args()
    runner = load_runner()
    if not args.reuse:
        run_grid(runner)
    best, refit = analyse(runner)
    print("Selected on early records", best)
    print("Exploratory full fit", refit)
    plot(best, refit)
    if not args.analyse_only:
        make_demo(runner, best, MODEL)
        make_demo(runner, refit, REFIT)


if __name__ == "__main__":
    main()
