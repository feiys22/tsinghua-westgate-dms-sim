"""Reassess S0 without person tracking. Fit Sunday counts and test Saturday arrivals."""
import argparse
from bisect import bisect_right
import csv
from datetime import datetime, timedelta, timezone
import importlib
import json
import os
from pathlib import Path
from statistics import mean
import shutil

base = importlib.import_module("12_recalibrate_s0")
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "processed_data"
WORK = DATA / "_tmp_counts"
N = 30
GRID = sorted(set(range(0,101,10)) | set(range(62,80,2)))


def field(day):
    role = "t2_queue" if day == "Sat" else "t3_campus"
    date = "1128" if day == "Sat" else "1129"
    path = next((ROOT / "raw_data").glob(f"*{role}_{date}*.csv"))
    with path.open(encoding="utf-8-sig") as f:
        records = [r for r in csv.DictReader(f) if r["event"] in
                   ("tourist_arrival", "tourist_queue", "tourist_renege")]
    start = int(records[0]["epoch_ms"])
    snaps, arrivals, quits = [], [], []
    for r in records:
        ms = int(r["epoch_ms"])-start
        if r["event"] == "tourist_queue":
            clock = datetime.fromtimestamp(int(r["epoch_ms"])/1000,timezone(timedelta(hours=8)))
            snaps.append((ms,clock.strftime("%H:%M:%S"),int(r["value"])))
        else:
            target = arrivals if r["event"] == "tourist_arrival" else quits
            target.extend([ms]*int(r["batch_size"]))
    config = json.loads((DATA/"arena_model_parameters.json").read_text(encoding="utf8"))
    cutoff = snaps[-1][0] if day == "Sat" else round(config["simulation_length_min"]*60000)
    arrivals = [t for t in arrivals if t <= cutoff]
    if len(snaps)!=18 or len(arrivals)!=(1282 if day=="Sat" else 1386) or arrivals!=sorted(arrivals):
        raise ValueError(f"Check {day} observations")
    return [s for s in snaps if s[0]<=cutoff], arrivals, quits, cutoff


def simulate(day, grid):
    runner = base.load_runner()
    os.environ.update(TEMP=str(WORK), TMP=str(WORK))
    app = runner.win32com.client.gencache.EnsureDispatch("Arena.Application")
    b = runner.load_builder()
    snapshots, arrivals, _, cutoff = field(day)
    b.PARAMS.update(initial_backlog_people=snapshots[0][2],simulation_length_min=cutoff/60000)
    b.replay_arrivals = lambda:arrivals
    stem = f"Count{day}"
    fp = WORK / (stem+".doe")
    m = b.build_master_model(app, str(fp), ctrl_overrides=base.FLAT, n_reps=N, add_animation=False)
    try:
        runner.attach_experiment_probes(b,m,stem)
        base.change_routing(m,b,0,True)
        rules = importlib.import_module("14_global")
        rules.configure_gate_rules(m,rules.policy())
        m.QuietMode = m.BatchMode = m.DisableReportDatabase = True
        for p in grid:
            print(day,p,flush=True)
            base.module(m,"Ctrl_MidOnly").SetData("Initial Value(1)",str(p/100))
            m.SaveAs(str(fp))
            if m.AreDemoLimitsExceeded:
                raise RuntimeError("Student limit before run")
            m.Go(1)
            if m.State != 12:
                raise RuntimeError(fp.with_suffix(".err").read_text(encoding="latin1")[:1000])
            m.End()
            if m.AreDemoLimitsExceeded:
                raise RuntimeError("Student limit after run")
            for suffix in (".out","_joins.dat","_heads.dat","_passed.dat","_rejected.dat","_vis_wait.dat"):
                shutil.copyfile(WORK/(stem+suffix),WORK/(f"{day}_{p:03}"+suffix))
    finally:
        if m.State not in (0,2):
            m.End()
        m.QuietMode=True
        m.Close()
    fp.unlink(missing_ok=True)
    fp.with_suffix(".Backup.doe").unlink(missing_ok=True)


def balances(day):
    snaps, arrivals, quits, _ = field(day)
    rows = []
    for (a, start, q0),(b, end, q1) in zip(snaps,snaps[1:]):
        entered = bisect_right(arrivals,b)-bisect_right(arrivals,a)
        left = bisect_right(quits,b)-bisect_right(quits,a)
        heads = q0 + entered - left - q1
        rows.append(dict(day=day,start=start,end=end,minutes=round((b-a)/60000,5),
                         start_q=q0,arrivals=entered,quit=left,end_q=q1,
                         implied_heads=heads,per_min=round(heads*60000/(b-a),3)))
    return rows


def evaluate(runner, day, p):
    snaps, arrivals, _, _ = field(day)
    name = f"{day}_{p:03}"
    def events(label):
        return [runner.expand_counter(seq)
                for seq in runner.read_dstat(WORK / f"{name}_{label}.dat", N)]
    joins, heads, accepted, refused = map(events,("joins","heads","passed","rejected"))
    reps = runner.parse_out_replications(WORK / f"{name}.out")
    for j,h,ok,no,rep in zip(joins,heads,accepted,refused,reps,strict=True):
        pending = rep["dstat"]["Total_Snake_Queue"]["final"]
        actual = [round(x*60000) for x in j[snaps[0][2]:]]
        if (actual != arrivals or len(j)-len(h) != pending or len(ok)+len(no)>len(h)
                or any(y<x for x,y in zip(j,h))
                or abs(mean(y-x for x,y in zip(j,h))-rep["tally"]["Tally_Vis_TotalWait"]["avg"])>.001):
            raise ValueError(f"Replay or conservation mismatch {name}")
    checks = []
    def add(metric,clock,seen,values):
        avg,hw = runner.mean_hw95(values)
        checks.append(dict(day=day,mid_only=p/100,metric=metric,time=clock,
                           observed=seen,simulated=round(avg,4),hw95=round(hw,4),error=round(avg-seen,4)))
    for ms,clock,q in snaps[1:]:
        t = ms/60000
        add("queue",clock,q,[bisect_right(j,t)-bisect_right(h,t) for j,h in zip(joins,heads)])
    if day=="Sun":
        for row in base.read_csv("split_windows.csv"):
            a,b = float(row["start_elapsed_min"]),float(row["end_elapsed_min"])
            if a<0:
                continue
            add("processed",row["start_hms"],int(row["total_people"]),
                [bisect_right(x,b)-bisect_right(x,a)+bisect_right(y,b)-bisect_right(y,a)
                 for x,y in zip(accepted,refused)])
    stats = dict(day=day,mid_only=p/100,replications=N)
    for metric in ("queue","processed"):
        group = [d for d in checks if d["metric"]==metric]
        if len(group) != (len(snaps)-1 if metric=="queue" else (6 if day=="Sun" else 0)):
            raise ValueError("Check observation windows")
        for subset, part in [("all",group),("early",group[:6 if metric=="queue" else 1]),
                             ("late",group[6 if metric=="queue" else 1:])]:
            if day=="Sat" and subset!="all":
                part=[]
            stats[f"{metric}_{subset}_mae"] = round(mean(abs(d["error"]) for d in part),4) if part else ""
        stats[f"{metric}_relative"] = (sum(abs(d["error"]) for d in group) /
                                       sum(d["observed"] for d in group)) if group else ""
    stats["sun_loss"] = (round((stats["queue_relative"]+stats["processed_relative"])/2,6)
                         if day=="Sun" else "")
    stats["remaining"] = round(mean(len(j)-len(h) for j,h in zip(joins,heads)),2)
    # Simulation output only. No visitor waiting time is used for selection.
    stats["visitor_mean_min"] = round(mean(mean(t-s for s,t in zip(j,h)) for j,h in zip(joins,heads)),3)
    stats["implied_release_per_min"] = round(
        mean(bisect_right(h,snaps[-1][0]/60000) for h in heads)*60000/snaps[-1][0],3)
    right=[rep["output"]["Res_Gate_Right.NumberSeized"] for rep in reps]
    stats.update(right_mean=round(mean(right),2),right_min=min(right),right_max=max(right))
    return stats,checks


def saturday_gate():
    """A lower bound only: timed right-gate passages cannot estimate lane choice shares."""
    path = next((ROOT/"raw_data").glob("*t1_gate_1128*.csv"))
    qpath = next((ROOT/"raw_data").glob("*t2_queue_1128*.csv"))
    with qpath.open(encoding="utf-8-sig") as f:
        stamps = [int(row["epoch_ms"]) for row in csv.DictReader(f) if row["event"]=="tourist_queue"]
    with path.open(encoding="utf-8-sig") as f:
        rows = [row for row in csv.DictReader(f) if row["event"]=="tourist_normal"
                and row["gate"]=="R" and stamps[0] <= int(row["start_epoch_ms"]) < int(row["epoch_ms"]) <= stamps[-1]]
    if any(int(a["epoch_ms"])>int(b["start_epoch_ms"]) for a,b in zip(rows,rows[1:])):
        raise ValueError("Overlapping right gate timings")
    return len(rows)


def sensitivity(details):
    """Keep the selection independent of Saturday. Treat possible count bias as hypothetical."""
    groups = {p:[x for x in details if x["day"]=="Sun" and round(100*x["mid_only"])==p] for p in GRID}
    def score(p,scale,weight,skip):
        vals=[]
        for metric in ("queue","processed"):
            pairs=[]
            for i,d in enumerate(groups[p]):
                if i==skip or d["metric"]!=metric:
                    continue
                actual=d["observed"]
                if metric=="queue" and actual>200:
                    actual*=scale
                pairs.append((abs(d["simulated"]-actual),actual))
            vals.append(sum(x for x,y in pairs)/sum(y for x,y in pairs))
        return weight*vals[0]+(1-weight)*vals[1]
    results=[]
    def test(scale=1,weight=.5,skip=None):
        scores = {p:score(p,scale,weight,skip) for p in GRID}
        chosen=min(scores,key=scores.get)
        omit=groups[0][skip] if skip is not None else None
        results.append(dict(estimate_scale=scale,queue_weight=weight,
                            omitted_metric=omit["metric"] if omit else "",
                            omitted_clock=omit["time"] if omit else "",
                            mid_only=chosen/100,loss=round(scores[chosen],6)))
    for scale in (.80,.90,1,1.1,1.2):
        test(scale=scale)
    for weight in (.25,.75):
        test(weight=weight)
    for index in range(len(groups[0])):
        test(skip=index)
    return results


def analyse():
    runner = base.load_runner()
    results, details = [], []
    for day in ("Sun","Sat"):
        for p in GRID:
            stats, checks = evaluate(runner,day,p)
            results.append(stats)
            details.extend(checks)
    best = min((x for x in results if x["day"]=="Sun"),key=lambda x:x["sun_loss"])
    print("Sunday",best)
    print("Saturday sampled right successes",saturday_gate())
    print("Saturday at Sunday setting",next(x for x in results if x["day"]=="Sat"
                                             and x["mid_only"]==best["mid_only"]))
    base.save_csv("s0_counts_results.csv",results)
    base.save_csv("s0_counts_checks.csv",details)
    base.save_csv("s0_counts_balance.csv",balances("Sun")+balances("Sat"))
    base.save_csv("s0_counts_sensitivity.csv",sensitivity(details))
    return best


def cross_check(reuse):
    # Sunday parameters are locked first. Only the initial queue, horizon and
    # recorded arrivals change. Saturday has no comparable SPLIT windows.
    settings=(0,70)
    if not reuse:
        simulate("Sat",settings)
    runner=base.load_runner()
    rows,points=[],[]
    for p in settings:
        row,data=evaluate(runner,"Sat",p)
        row["recorded_right_successes"]=saturday_gate()
        rows.append(row)
        points.extend(data)
    base.save_csv("policy_saturday.csv",rows)
    base.save_csv("policy_saturday_checks.csv",points)
    for r in rows:
        print(r["mid_only"],r["queue_all_mae"],r["right_mean"])


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse",action="store_true")
    parser.add_argument("--saturday",action="store_true",help="Only test the locked Sunday routing and a no-preference comparison")
    args=parser.parse_args()
    WORK.mkdir(exist_ok=True)
    if args.saturday:
        cross_check(args.reuse)
        raise SystemExit
    if not args.reuse:
        for day in ("Sun","Sat"):
            simulate(day,GRID)
    analyse()
