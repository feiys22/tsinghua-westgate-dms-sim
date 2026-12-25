"""Rebuild the West Gate policy experiment, with no fitted time multipliers."""
import argparse
import csv
import importlib
import json
import os
from pathlib import Path
import shutil
import struct
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/"processed_data"
WORK = DATA/"_tmp_global"
WORK.mkdir(exist_ok=True)
os.environ.update(TEMP=str(WORK),TMP=str(WORK),MPLCONFIGDIR=str(WORK))
base = importlib.import_module("12_recalibrate_s0")
runner = importlib.import_module("04_run_experiments")
b = runner.load_builder()
N = 30
MID = .70
GRID = [(x,y) for x in (10,20,40,60,80) for y in (0,5,10,15) if y<x]
SUFFIXES = (".out","_joins.dat","_heads.dat","_passed.dat","_rejected.dat","_vis_wait.dat","_campus_wait.dat","_tidal.dat")
def policy(gain=0, guide=False, share=None, p=MID):
    # Open=0 makes every review authorize sharing, including the review at t=0.
    return dict(Ctrl_MidOnly=0 if guide else p,Ctrl_MidTie=.5 if guide else .7,
                Ctrl_MidLonger=0 if guide else .2,Ctrl_ReminderGain=gain,
                Ctrl_BorrowMode=int(share is not None),Ctrl_TidalOpen=share[0] if share else 40,
                Ctrl_TidalClose=share[1] if share else 15,
                Ctrl_RedirectShare=0 if guide and share is not None else b.REDIRECT_SHARE)


def configure_gate_rules(m,params):
    # Idle gate first. Both gates occupied: choose fewer waiting, fixed breaks ties.
    base.module(m,"Choose Campus Gate").SetData("Value",
        "(NR(Res_Campus_Fixed)==0) || ((NR(Res_Campus_Tidal)>0) && "
        "(NQ(Campus Fixed Turnstile.Queue)<=NQ(Tidal Shared Turnstile.Queue)))")
    # Draw one type per person before the picture and upstream FIFO are assigned.
    # The final 10% of the old booking-issue interval has a valid host booking.
    # Under interoperable checks this subgroup gets an ordinary scan, not a denial.
    typ=b.PARAMS["visitor_type_disc"]
    if not params["Ctrl_RedirectShare"]:
        end=1-b.PARAMS["visitor_type_shares"]["5_Rejected_Unclassified"]*b.REDIRECT_SHARE
        typ=typ.rsplit(",",2)[0]+f", {end:.6f}, 5, 1.0, 1)"
    reg=base.module(m,"Register Visitor")
    if reg.Data("AName(4)")!="Attr_VisitorType":
        raise RuntimeError("Visitor type assignment changed")
    reg.SetData("Value(4)",typ)

def prepare(m,batch):
    base.change_routing(m,b,MID,batch)
    # Original S0 blocks a committed head when the middle is full. A usable
    # third gate can also release this head, but only with both lanes busy.
    hold=base.module(m,"South Snake Queue")
    extra="((Var_TidalOpen==1)&&(NQ(Right ID Turnstile.Queue)>0)&&(Var_InTransit+NQ(Tidal Shared Turnstile.Queue)<3))"
    hold.SetData("Condition",hold.Data("Condition")+" || "+extra)
    for name in ("Mid ID Turnstile","Right ID Turnstile","Tidal Shared Turnstile"):
        proc=base.module(m,name)
        expr=proc.Data("Expression")
        # Remove the original time factor, keeping the right-lane expression's outer parenthesis.
        k=expr.index("*(1+(TNOW")
        proc.SetData("Expression",expr[:k]+(")" if name.startswith("Tidal") else ""))
    m.ProjectTitle="West Gate - Visitor and campus access"
    # Mean among campus users with a positive wait, excluding numerical noise.
    sub=m.Submodels.Item(2).Model
    sub.Show()
    rec=base.module(sub,"Record Campus Stats")
    for key,v in [("Type(3)","Expression"),("Value(3)","60*Attr_WaitMin > 0.001"),("Tally Name(3)","Campus_Positive")]:
        rec.SetData(key,v)
    m.Show()
    if batch:
        base.module(m,"DStat_Tidal_Active").SetData("DOutputFile","Global_tidal.dat")

def series(fp):
    raw=Path(fp).read_bytes().split(b"\x1a",1)[1]
    pairs=[(i,x) for i,x in struct.iter_unpack("<dd",raw) if i>0]
    if [i for i,_ in pairs]!=list(range(1,len(pairs)+1)):
        raise ValueError(fp)
    return [x for _,x in pairs]

def run():
    app=runner.win32com.client.gencache.EnsureDispatch("Arena.Application")
    path=WORK/"Global.doe"
    m=b.build_master_model(app,str(path),ctrl_overrides=base.FLAT,n_reps=N,add_animation=False)
    scores={}
    def trial(name,params):
        print("Run",name,flush=True)
        target=WORK/name
        # A marker is written only after all files passed the per-run checks.
        marker=target.with_suffix(".json")
        if marker.exists() and args.resume and json.loads(marker.read_text())==params:
            scores[name]=objective(name)
            return
        marker.unlink(missing_ok=True)
        configure_gate_rules(m,params)
        for k,v in params.items():
            base.module(m,k).SetData("Initial Value(1)",str(v))
        m.SaveAs(str(path))
        if m.AreDemoLimitsExceeded:
            raise ValueError("Demo limit before run")
        m.Go(1)
        if m.State!=12:
            raise RuntimeError(path.with_suffix(".err").read_text(encoding="latin1")[:1500])
        m.End()
        if m.AreDemoLimitsExceeded:
            raise ValueError("Demo limit after run")
        for ext in SUFFIXES:
            shutil.copyfile(WORK/("Global"+ext),WORK/(name+ext))
        scores[name]=objective(name)
        print(name,scores[name],flush=True)
        marker.write_text(json.dumps(params))
    try:
        runner.attach_experiment_probes(b,m,"Global")
        prepare(m,True)
        m.BatchMode=m.QuietMode=m.DisableReportDatabase=True
        trial("S0",policy())
        trial("S1",policy(.1))
        trial("S2",policy(guide=True))
        trial("S3",policy(share=(0,0)))
        trial("Both",policy(.1,True))
        trial("Full",policy(.1,True,(0,0)))
        for op,cl in GRID:
            trial(f"T{op}_{cl}",policy(share=(op,cl)))
        dyn=min((s for s in scores if s.startswith("T")),key=scores.get)
        opt=tuple(map(int,dyn[1:].split("_")))
        trial("Dynamic",policy(.1,True,opt))
        for gain in (5,15,20):
            trial(f"Gain{gain}",policy(gain/100))
        for p in (60,80):
            trial("Bias"+str(p),policy(p=p/100))
        trial("Separate", dict(policy(.1,True,(0,0)),Ctrl_RedirectShare=b.REDIRECT_SHARE))
        print("S4:",dyn,"Best:",min(["S0","S1","S2","S3",dyn,"Full","Both","Dynamic"],key=scores.get))
    finally:
        if m.State not in (0,2):
            m.End()
        m.QuietMode=True
        m.Close()
    path.unlink(missing_ok=True)
    path.with_suffix(".Backup.doe").unlink(missing_ok=True)

def objective(name):
    reps=runner.parse_out_replications(WORK/(name+".out"))
    v,c=[series(WORK/(name+"_"+k+"_wait.dat")) for k in ("vis","campus")]
    if len(v)!=N or len(c)!=N or len(reps)!=N:
        raise ValueError(name)
    tail=mean(x["tally"]["Tally_Campus_Over30s"]["avg"] for x in reps)*100
    return (int(mean(c)>15 or tail>5),mean(v),mean(c),tail)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--resume",action="store_true")
    args=parser.parse_args()
    run()
