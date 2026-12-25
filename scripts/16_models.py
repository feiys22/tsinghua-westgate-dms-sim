"""Publish the two checked, self-contained Arena demonstrations."""
import importlib
import json
import shutil
from pathlib import Path
import arena_animation as art

g=importlib.import_module("14_global")
W=g.WORK
MODELS=g.ROOT/"arena_model"
BASE="WestGate_Baseline.doe"
OPT="WestGate_Optimized.doe"


def set_controls(m,params,fp):
    g.configure_gate_rules(m,params)
    for key,v in params.items():
        g.base.module(m,key).SetData("Initial Value(1)",str(v))
    for name,kind in [("Out_Vis_Wait_Avg","vis"),("Out_Campus_Wait_Avg","campus")]:
        g.base.module(m,name).SetData("DOutputFile",f"{fp.stem}_{kind}_wait.dat")
    m.BatchMode=False
    m.NumberOfReplications=1
    m.DisableReportDatabase=True
    m.DisplayDefaultReport=0
    art.overview(m)
    m.SaveAs(str(fp))


def build(app,tag,fp):
    params=json.loads((W/(tag+".json")).read_text())
    baseline=tag=="S0"
    if baseline:
        source=MODELS/BASE
        if not source.exists():
            source=MODELS/"WestGate_S0_Baseline.doe"
    else:
        source=W/BASE
    if source.exists():
        shutil.copyfile(source,fp)
        art.replace_background(fp,"S0" if baseline else tag)
        m=app.Models.Open(str(fp))
    else:
        m=g.b.build_master_model(app,str(fp),ctrl_overrides=g.base.FLAT,add_animation=True)
    m.QuietMode=True
    try:
        if baseline and m.Modules.FindByData("Name","Ctrl_MidOnly")<=0:
            g.prepare(m,False)
        if not baseline:
            art.sharing_indicators(m,continuous=tag=="Full")
            # Remove only the three old refusal-to-campus animation routes.
            view=m.ActiveView
            view.SetLayer(16,True)
            try:
                for i in range(m.Routes.Count,0,-1):
                    route=m.Routes.Item(i)
                    if route.Destination.Identifier=="Sta_Campus_Entry":
                        view.Selection.DeselectAll()
                        view.Selection.Add(route.shape)
                        if view.Selection.Count!=1:
                            raise ValueError("Could not select redirect route")
                        view.Selection.Delete()
            finally:
                view.SetLayer(16,False)
        for name in ("Mid ID Turnstile","Right ID Turnstile","Tidal Shared Turnstile"):
            if "TNOW" in g.base.module(m,name).Data("Expression"):
                raise ValueError("Unexpected time multiplier")
        set_controls(m,params,fp)
    finally:
        m.QuietMode=True
        m.Close()
    g.b.verify_model_on_disk(app,fp,{**params,**g.base.FLAT})
    demo=g.runner.parse_out_replications(fp.with_suffix(".out"))
    batch=g.runner.parse_out_replications(W/(tag+".out"))
    if len(demo)!=1 or len(batch)!=30:
        raise ValueError("Replication count")
    for kind,keys in [("tally",["Tally_Vis_TotalWait","Tally_Campus_WaitSec","Campus_Positive","Tally_Campus_Over30s"]),
                      ("dstat",["Total_Snake_Queue","Tidal_Gate_Active","Res_Gate_Mid.Utilization","Res_Gate_Right.Utilization"])]:
        for key in keys:
            if demo[0][kind][key]!=batch[0][kind][key]:
                raise ValueError(f"{fp} first run mismatch {key}")
    print("First replication matches all eight checks:",tag,flush=True)


def main():
    out=json.loads((g.DATA/"policy_choice.json").read_text())
    selected=out["optimized"]
    if selected not in ("Full","Dynamic"):
        raise ValueError("The selected policy requires a different animation")
    app=g.runner.win32com.client.gencache.EnsureDispatch("Arena.Application")
    for i in range(1,app.Models.Count+1):
        m=app.Models.Item(i)
        if m.Name in (BASE,OPT) or m.State!=0:
            raise RuntimeError("Close the running or target model first")
    build(app,"S0",W/BASE)
    build(app,selected,W/OPT)
    for name in (BASE,OPT):
        shutil.copyfile(W/name,MODELS/name)
        for f in (W/name,W/(Path(name).stem+".Backup.doe")):
            f.unlink(missing_ok=True)


if __name__=="__main__":
    main()
