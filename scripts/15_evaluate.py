"""Summarize counts, service constraints, pairwise uncertainty and the S0 replay."""
from bisect import bisect_right
import importlib
import json
import math
from statistics import mean
from pathlib import Path
import shutil
g=importlib.import_module("14_global")
counts=importlib.import_module("13_s0_counts")
runner=g.runner
W=g.WORK
D=g.DATA
N=g.N
SAVE=D/"policy_dat"
save=g.base.save_csv


def evaluate(sid):
    def history(name):
        return runner.read_dstat(W/(sid+"_"+name+".dat"),N)
    def counter(name):
        return [runner.expand_counter(rep) for rep in history(name)]
    par=json.loads((W/(sid+".json")).read_text())
    if par.get("Ctrl_RedirectShare") != (0 if sid in ("Full","Dynamic") else .1):
        raise ValueError(f"{sid}: stale or inconsistent routing parameters")
    heads,joins,passed,reject=map(counter,("heads","joins","passed","rejected"))
    users,campus=[g.series(W/f"{sid}_{k}_wait.dat") for k in ("vis","campus")]
    reps=runner.parse_out_replications(W/f"{sid}.out")
    expected=g.b.replay_arrivals()
    records=[]
    inputs=zip(joins,heads,passed,reject,users,campus,reps,history("tidal"),strict=True)
    for i,(j,h,ok,no,v,c,r,ts) in enumerate(inputs,1):
        if [round(t*60000) for t in j[266:]] != expected or len(j)!=1652:
            raise ValueError(f"{sid} {i} arrivals")
        waits=[y-x for x,y in zip(j,h)]
        d=r["dstat"]
        t=r["tally"]
        left=d["Total_Snake_Queue"]["final"]
        if len(j)-len(h)!=left or len(h)!=t["Tally_Vis_TotalWait"]["obs"] or len(ok)+len(no)>len(h):
            raise ValueError(f"{sid} {i} conservation")
        if min(waits)<-1e-6 or abs(mean(waits)-v)>.001 or abs(t["Tally_Campus_WaitSec"]["avg"]-c)>.001:
            raise ValueError(f"{sid} {i} wait")
        if t["Tally_Campus_WaitSec"]["obs"]!=t["Campus_Positive"]["obs"]:
            raise ValueError("Campus denominators")
        positive=t["Campus_Positive"]["avg"]
        rerouted=int(r["output"]["Out_Redirected_Cnt"])
        if not 0<positive<=1 or not 0<=rerouted<=len(no):
            raise ValueError("Campus fraction or rerouting")
        # A host transfer retains the visitor entity type. Count campus completions
        # against direct campus completions and transfers, never twice.
        host_done=int(t["Tally_Campus_WaitSec"]["obs"]-r["output"]["Campus User.NumberOut"])
        if not 0 <= host_done <= rerouted or (par["Ctrl_RedirectShare"]==0 and rerouted):
            raise ValueError(f"{sid} {i} side-gate transfer mismatch")
        if not len(ok)==d["CountGatePassHistory"]["final"] or not len(no)==d["CountRejectionsHistory"]["final"]:
            raise ValueError("Gate event histories disagree with Arena")
        if r["output"]["Out_Passed"]>len(ok):
            raise ValueError("Exit animation completed before gate check")
        # Integrals of inventory through the observation cutoff. No assumption of
        # FCFS across parallel gates. Include elapsed waits for unfinished visitors.
        horizon=g.b.PARAMS["simulation_length_min"]
        def area(seq):
            return sum(horizon-x for x in seq)/60
        front_hours=area(h)-area(ok)-area(no)
        main_hours=area(j)-area(h)
        # Independently check the event integral against completed waits in
        # the double-precision .dat and accrued waits of the unfinished FIFO tail.
        accrued=(v*len(h)+sum(horizon-x for x in j[len(h):]))/60
        if front_hours<0 or abs(main_hours-accrued)>1e-8:
            raise ValueError(f"{sid} {i} invalid queue integrals")
        # Arena .out truncates rather than rounds to five significant digits.
        # Check in people at the displayed precision, not in person-hours.
        avg_q=main_hours*60/horizon
        shown=d["Total_Snake_Queue"]["avg"]
        unit=10**(math.floor(math.log10(max(shown,1)))-4)
        if abs(avg_q-shown)>unit:
            raise ValueError(f"{sid} {i} queue integral disagrees with .out: {avg_q} vs {shown}")
        if any(bisect_right(h,t)<bisect_right(ok,t)+bisect_right(no,t) for t in ok+no):
            raise ValueError("Completion overtook release count")
        op=sum(int(a[1]==0 and b[1]==1) for a,b in zip(ts,ts[1:]))
        if sid in ("S3","Full","Separate"):
            if d["Tidal_Gate_Active"]["avg"]!=1:
                raise ValueError("Full access was not enabled for the full horizon")
        if not par["Ctrl_BorrowMode"] and (op or r["output"]["Out_Vis_UsedTidal_Cnt"]):
            raise ValueError("Unexpected sharing")
        early=mean(w for w,x in zip(waits,j) if 4<=x+2.5423<=7)
        records.append(dict(scenario=sid,rep=i,visitor=v,early=early,campus=c,
            over30=t["Tally_Campus_Over30s"]["avg"]*100,queued_pct=positive*100,
            if_queued=c/positive,queue=avg_q,
            person_hours=main_hours,remaining=left,
            active=d["Tidal_Gate_Active"]["avg"]*100,openings=op,
            shared=r["output"]["Out_Vis_UsedTidal_Cnt"],middle=d["Res_Gate_Mid.Utilization"]["avg"]*100,
            right=d["Res_Gate_Right.Utilization"]["avg"]*100,
            campus2=d["Res_Campus_Tidal.Utilization"]["avg"]*100,
            heads=len(h),passed=len(ok),denied=len(no),rerouted=rerouted,
            denied_exit=len(no)-rerouted,host_done=host_done,gate_pending=len(h)-len(ok)-len(no),
            front_hours=front_hours,total_hours=main_hours+front_hours))
    if len(records)!=N:
        raise ValueError(sid)
    summary=dict(scenario=sid,**par)
    for key in list(records[0])[2:]:
        mu,hw=runner.mean_hw95([rr[key] for rr in records])
        summary[key]=round(mu,6)
        if key in ("visitor","early","campus","over30","queue","remaining","total_hours","front_hours"):
            summary[key+"_hw"]=round(hw,6)
    for name,sec,pct in (("ideal",10,3),("acceptable",15,5)):
        summary[name+"_runs"]=sum(rr["campus"]<=sec and rr["over30"]<=pct for rr in records)
        summary[name+"_means"]=int(summary["campus"]<=sec and summary["over30"]<=pct)
    if sid=="S0":
        checks=[]
        for ms,clock,q in counts.field("Sun")[0][1:]:
            tm=ms/60000
            sim=mean(bisect_right(j,tm)-bisect_right(h,tm) for j,h in zip(joins,heads))
            checks.append(dict(metric="queue",time=clock,observed=q,simulated=round(sim,4),error=round(sim-q,4)))
        for a in g.base.read_csv("split_windows.csv"):
            lo,hi=float(a["start_elapsed_min"]),float(a["end_elapsed_min"])
            if lo<0:
                continue
            sim=mean(bisect_right(x,hi)+bisect_right(y,hi)-bisect_right(x,lo)-bisect_right(y,lo)
                     for x,y in zip(passed,reject))
            act=int(a["total_people"])
            checks.append(dict(metric="processed",time=a["start_hms"],observed=act,simulated=round(sim,4),error=round(sim-act,4)))
        save("policy_field_checks.csv",checks)
    if sid in ("S0","Full","Dynamic"):
        points=[]
        for minute in range(3,91):
            t=minute-2.5423
            qc=[bisect_right(j,t)-bisect_right(h,t) for j,h in zip(joins,heads)]
            avg,hw=runner.mean_hw95(qc)
            points.append(dict(minute=minute,queue=avg,hw95=hw))
        save(f"policy_trace_{sid}.csv",points)
    return summary,records


def calibration():
    # Re-score the 11 fixed-service experiments from stage 12. No wait field is used.
    source=g.base.read_csv("s0_routing_checks.csv")
    scores=[]
    for pct in range(0,101,10):
        s=f"S0_M{pct:03}"
        parts=[]
        errors=[]
        for k in ("queue","processed"):
            group=[r for r in source if r["metric"]==k and r["scenario"]==s]
            errors.append(mean(abs(float(r["error"])) for r in group))
            parts.append(errors[-1]/mean(float(r["observed"]) for r in group))
        scores.append(dict(mid_only=pct/100,queue_mae=round(errors[0],4),processed_mae=round(errors[1],4),
                           score=round(mean(parts),6)))
    if min(scores,key=lambda x:x["score"])["mid_only"]!=g.MID:
        raise ValueError("Baseline calibration changed")
    save("policy_calibration.csv",scores)
    save("policy_balance.csv",counts.balances("Sat")+counts.balances("Sun"))


def analyse():
    calibration()
    SAVE.mkdir(exist_ok=True)
    by_id={}
    raw={}
    tags=["S0","S1","S2","S3","Both","Full"]+[f"T{x}_{y}" for x,y in g.GRID]+[
        "Dynamic","Gain5","Gain15","Gain20","Bias60","Bias80","Separate"]
    for name in tags:
        by_id[name],raw[name]=evaluate(name)
        for kind in ("vis","campus"):
            fn=f"{name}_{kind}_wait.dat"
            shutil.copyfile(W/fn,SAVE/fn)
    def pick(opts):
        eligible=[name for name in opts if by_id[name]["acceptable_means"]]
        if not eligible:
            raise ValueError("No feasible policy")
        return min(eligible,key=lambda sid:mean(r["visitor"] for r in raw[sid]))
    dyn=pick([s for s in tags if s.startswith("T")])
    if any(by_id["Dynamic"][key]!=by_id[dyn][key] for key in ("Ctrl_TidalOpen","Ctrl_TidalClose")):
        raise ValueError("Combined threshold pair differs from selected S4")
    main=["S0","S1","S2","S3",dyn,"Both","Full","Dynamic"]
    best=pick(main)
    save("policy_results.csv",list(by_id.values()))
    save("policy_replications.csv",[v for rows in raw.values() for v in rows])
    paired=[]
    for x,y in [("S0",s) for s in main[1:]]+[("S3",dyn),("Full","Dynamic"),("Both",best),("Separate","Full")]:
        for k in ("visitor","campus","over30","total_hours"):
            delta=[a[k]-b[k] for a,b in zip(raw[x],raw[y])]
            avg,hw=runner.mean_hw95(delta)
            paired.append(dict(a=x,b=y,metric=k,mean_diff=avg,hw95=hw,lower=avg-hw,upper=avg+hw))
    save("policy_paired.csv",paired)
    out=dict(dynamic=dyn,optimized=best,main=main,scenarios=len(tags),replications=N)
    (D/"policy_choice.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf8")
    print(out)
    for sid in main:
        a=by_id[sid]
        print(sid,*[a[k] for k in ("visitor","campus","over30","remaining","active","openings")])
    return out

if __name__=="__main__":
    analyse()
