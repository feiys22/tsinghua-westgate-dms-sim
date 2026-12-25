"""只读核验发布的两份模型与全部策略。--reports 另查本机 Arena 运行输出。"""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import statistics
import struct

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"processed_data"
WORK=DATA/"_tmp_global"
MODELS=ROOT/"arena_model"
WORK.mkdir(exist_ok=True)
os.environ.update(TMP=str(WORK), TEMP=str(WORK))
import olefile
from arena_animation import bitmap


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(name):
    with (DATA/name).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def dat(name,kind):
    raw=(DATA/"policy_dat"/f"{name}_{kind}_wait.dat").read_bytes().split(b"\x1a",1)[1]
    pts=[(x,y) for x,y in struct.iter_unpack("<dd",raw) if x>0]
    require([x for x,_ in pts]==list(range(1,31)),f"replication order {name}")
    return [y for _,y in pts]


def check_map(path,scenario):
    expected=bitmap(scenario)
    with olefile.OleFileIO(str(path)) as doc:
        graphics=[k for k in doc.listdir() if doc.get_size(k)==len(expected)]
        require(any(doc.openstream(k).read()[54:]==expected[54:] for k in graphics),f"map {path}")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports",action="store_true")
    args=parser.parse_args()
    choice=json.loads((DATA/"policy_choice.json").read_text())
    table=read("policy_results.csv")
    results={x["scenario"]:x for x in table}
    raw=read("policy_replications.csv")
    grid={f"T{x}_{y}" for x in (10,20,40,60,80) for y in (0,5,10,15) if y<x}
    expected=grid|{"S0","S1","S2","S3","Both","Full","Dynamic","Gain5","Gain15","Gain20","Bias60","Bias80"}
    expected.add("Separate")
    require(set(results)==expected and len(table)==31 and len(raw)==930,"policy coverage")
    require(choice["replications"]==30 and choice["scenarios"]==31,"experiment count")
    for key in results["Full"]:
        if key.startswith("Ctrl_") and key!="Ctrl_RedirectShare":
            require(results["Full"][key]==results["Separate"][key],"booking comparison "+key)
    def winner(names):
        return min((s for s in names if float(results[s]["campus"])<=15 and
                    float(results[s]["over30"])<=5),key=lambda s:float(results[s]["visitor"]))
    require(choice["dynamic"]==winner(grid),"S4 selection")
    require(choice["optimized"]==winner(["S0","S1","S2","S3",choice["dynamic"],"Both","Full","Dynamic"]),
            "combined selection")
    for name,r in results.items():
        direct=name in ("Full","Dynamic")
        require(float(r["Ctrl_RedirectShare"])==(0 if direct else .1),name+" redirect policy")
        items=[q for q in raw if q["scenario"]==name]
        require([int(i["rep"]) for i in items]==list(range(1,31)),name)
        if name in grid:
            op,cl=map(int,name[1:].split("_"))
            require((int(r["Ctrl_TidalOpen"]),int(r["Ctrl_TidalClose"]))==(op,cl),name)
        for i in items:
            require(float(i["denied"])==float(i["denied_exit"])+float(i["rerouted"])
                    and 0<=float(i["host_done"])<=float(i["rerouted"]),name+" host bookings")
            require(float(i["passed"])+float(i["denied"])+float(i["gate_pending"])==float(i["heads"])
                    and float(i["gate_pending"])>=0,name+" gate count")
            if direct:
                require(float(i["rerouted"])==0,name+" unexpected duck transfer")
            require(float(i["heads"])+float(i["remaining"])==1652 and
                    float(i["passed"])+float(i["denied"])<=float(i["heads"]),f"balance {name}")
            if name in ("S3","Full","Separate"):
                require(float(i["active"])==100 and float(i["openings"])==1,name)
            if r["Ctrl_BorrowMode"]=="0":
                require(float(i["active"])==float(i["shared"])==0,name)
        for key in items[0]:
            if key in ("scenario","rep"):
                continue
            vals=[float(i[key]) for i in items]
            require(abs(statistics.mean(vals)-float(r[key]))<1e-6,f"mean {name} {key}")
            if key+"_hw" in r:
                hw=statistics.stdev(vals)*2.0452/math.sqrt(30)
                require(abs(hw-float(r[key+"_hw"]))<1e-6,f"interval {name} {key}")
            if key in ("visitor","campus"):
                native=dat(name,"vis" if key=="visitor" else "campus")
                require(vals==native,f"dat {name} {key}")
    for row in read("policy_paired.csv"):
        def col(n):
            return [float(r[row["metric"]]) for r in raw if r["scenario"]==n]
        diff=[a-b for a,b in zip(col(row["a"]),col(row["b"]),strict=True)]
        require(abs(statistics.mean(diff)-float(row["mean_diff"]))<1e-9,"pair difference")
        require(abs(statistics.stdev(diff)*2.0452/math.sqrt(30)-float(row["hw95"]))<1e-9,"pair interval")
    require(len(read("policy_field_checks.csv"))==22,"16 queue counts and six windows")
    cal=read("policy_calibration.csv")
    require(len(cal)==11 and float(min(cal,key=lambda a:float(a["score"]))["mid_only"])==
            float(results["S0"]["Ctrl_MidOnly"]),"routing calibration")
    sat=read("policy_saturday.csv")
    samples=read("policy_saturday_checks.csv")
    require([float(row["mid_only"]) for row in sat]==[0.0,0.7],"Saturday controls")
    for row in sat:
        subset=[p for p in samples if p["mid_only"]==row["mid_only"]]
        require(len(subset)==17 and int(row["replications"])==30 and
                abs(statistics.mean(abs(float(p["error"])) for p in subset)-
                    float(row["queue_all_mae"]))<.0001,"Saturday MAE")
    files={"WestGate_Baseline":"S0","WestGate_Optimized":choice["optimized"]}
    require({p.stem for p in MODELS.glob("*.doe") if not p.name.endswith(".Backup.doe")}==set(files),"two models")
    for stem,sid in files.items():
        check_map(MODELS/(stem+".doe"),sid)
    if args.reports:
        import importlib
        evaluator=importlib.import_module("15_evaluate")
        for row in sat:
            rebuilt,_=evaluator.counts.evaluate(evaluator.runner,"Sat",round(100*float(row["mid_only"])))
            require(all(str(v)==row[k] for k,v in rebuilt.items()),"Saturday replay")
        for name,row in results.items():
            rebuilt,_=evaluator.evaluate(name)
            require(all(str(v)==row[k] for k,v in rebuilt.items()),name)
        parse=evaluator.runner.parse_out_replications
        for stem,sid in files.items():
            demo=parse(WORK/(stem+".out"))
            batch=parse(WORK/(sid+".out"))
            require(len(demo)==1,stem)
            for kind,keys in (("tally",("Tally_Vis_TotalWait","Tally_Campus_WaitSec","Tally_Campus_Over30s","Campus_Positive")),
                              ("dstat",("Total_Snake_Queue","Tidal_Gate_Active","Res_Gate_Mid.Utilization","Res_Gate_Right.Utilization"))):
                for key in keys:
                    require(demo[0][kind][key]==batch[0][kind][key],f"{stem} {key}")
    print("PASS: 2 models, 31 scenarios, 930 replications, 62 DAT files, 18 valid threshold pairs, 60 Saturday checks.")


if __name__=="__main__":
    main()
