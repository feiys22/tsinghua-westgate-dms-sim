"""Figures and Markdown for the audited two-model submission. Run 11 for Word."""
import csv
import json
import os
from pathlib import Path
from statistics import mean
import shutil
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/"processed_data"
REPORT=ROOT/"report"
FIG=REPORT/"figures"
TMP=D/"_tmp_global"
TMP.mkdir(exist_ok=True)
os.environ.update(TEMP=str(TMP),TMP=str(TMP),MPLCONFIGDIR=str(TMP))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
from PIL import Image
from scipy import stats

NAVY="#19344d"
TEAL="#00796d"
PLUM="#673685"
RUST="#b84d29"
GRAY="#75879c"
plt.rcParams.update({"font.sans-serif":["Microsoft YaHei","SimHei","DejaVu Sans"],"font.size":11,
 "axes.unicode_minus":False,"axes.spines.top":False,"axes.spines.right":False,
 "axes.spines.bottom":False,"axes.spines.left":False,"axes.axisbelow":True,
 "xtick.major.size":0,"ytick.major.size":0,"text.color":NAVY,"axes.labelcolor":NAVY,
 "axes.titlecolor":NAVY,"xtick.color":NAVY,"ytick.color":NAVY,
 "axes.titlelocation":"left","axes.titleweight":"bold","axes.titlepad":12})

def read(file):
    with (D/file).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def save(fig,name):
    fig.savefig(FIG/("policy_"+name+".png"),dpi=220,bbox_inches="tight",pad_inches=.12)
    plt.close(fig)

def static():
    for tag in ("S0","Full"):
        with Image.open(ROOT/"arena_model"/"assets"/"animation"/(tag+".png")) as im:
            im.crop((0,0,1600,900)).save(FIG/f"policy_{tag}.png")
    buckets=read("visitor_arrival_schedule_5min.csv")
    xs=np.arange(len(buckets))
    nums=[int(a["observed_people"]) for a in buckets]
    fig,ax=plt.subplots(figsize=(10,3.45))
    ax.bar(xs,nums,color=[GRAY]+[PLUM if v>100 else TEAL for v in nums[1:]],width=.75)
    for i,v in enumerate(nums):
        ax.text(i,v+3,str(v),ha='center',fontsize=10)
    ax.set_xticks(xs[1::2],[a["time_window"][:5] for a in buckets[1::2]])
    ax.set_xlim(-.7,17.7)
    ax.set_ylim(0,135)
    ax.set_title("周日各时间段记录的到达人数（人）")
    ax.grid(axis="y",color="#e6eaef")
    save(fig,"arrivals")
    fig,axes=plt.subplots(1,2,figsize=(10,3.6),layout="constrained")
    grid=np.linspace(.01,29,400)
    for ax,gate,cn,col in zip(axes,("mid","right"),("中道","右道"),(TEAL,PLUM)):
        obs=np.loadtxt(D/"input_analyzer_txt"/f"sun_gate_{gate}_normal.txt",encoding="utf-8-sig")
        mu,sd=5.958,3.632
        shape=np.sqrt(np.log1p((sd/mu)**2))
        dist=stats.gamma(4.871,scale=.940) if gate=="mid" else stats.lognorm(shape,scale=mu*np.exp(-.5*shape**2))
        ax.hist(obs,bins=np.arange(0,31,1.5),density=True,color=col,alpha=.30,label="实测")
        ax.plot(grid,dist.pdf(grid),lw=2.6,color=col,label="拟合")
        ax.set_title(f"{cn}    n = {len(obs)}")
        ax.set(xlim=(0,30),ylim=(0,.31),xlabel="相邻通过间隔（秒）")
        ax.grid(axis="y",color="#edf0f2")
        ax.legend(frameon=False)
    axes[0].set_ylabel("概率密度")
    save(fig,"fit")

def plots(data,choice):
    field=read("policy_field_checks.csv")
    fig,ax=plt.subplots(figsize=(10,3.8))
    for sid,label,col in (("S0","现状",PLUM),("Full","全时组合",TEAL)):
        trace=read("policy_trace_"+sid+".csv")
        x=np.array([int(a["minute"]) for a in trace])
        y=np.array([float(a["queue"]) for a in trace])
        err=np.array([float(a["hw95"]) for a in trace])
        ax.plot(x,y,lw=2.3,label=label,color=col)
        ax.fill_between(x,np.maximum(y-err,0),y+err,color=col,alpha=.17)
    q=[r for r in field if r["metric"]=="queue"]
    times=[(int(r["time"][:2])-13)*60+int(r["time"][3:5])+int(r["time"][6:])/60 for r in q]
    ax.scatter(times,[int(r["observed"]) for r in q],s=32,color=RUST,label="现场快照",zorder=5)
    ax.set_xticks(range(5,91,10),[f'{13+i//60}:{i%60:02}' for i in range(5,91,10)])
    ax.set(xlim=(2,91),ylim=(0,290))
    ax.set_title("人行道主队人数（人）")
    ax.grid(axis='y',color="#e1e8ed")
    ax.legend(frameon=False,ncol=3)
    save(fig,"queue")
    fig,ax=plt.subplots(figsize=(10,3.5))
    flow=[a for a in field if a["metric"]=="processed"]
    for j,(key,label,col) in enumerate([("observed","现场记录",NAVY),("simulated","S0 均值",PLUM)]):
        xs=np.arange(6)+(j-.5)*.35
        vals=[float(a[key]) for a in flow]
        ax.bar(xs,vals,width=.32,color=col,label=label)
        for x,y in zip(xs,vals):
            ax.text(x,y+2,f"{y:.0f}" if j==0 else f"{y:.1f}",ha="center")
    ax.set_xticks(range(6),[a["time"][:5] for a in flow])
    ax.set_ylim(0,130)
    ax.legend(frameon=False,ncol=2)
    ax.set_title("各计数窗内完成核验和劝离的总人数（人）")
    ax.grid(axis="y",color="#e1e8ed")
    save(fig,"throughput")
    fig,axes=plt.subplots(1,2,figsize=(10,4.35),layout="constrained")
    labels=["S0 现状","S1 提醒","S2 引导","S3 全时共享","S4 动态共享","提醒和引导","动态组合","全时组合"]
    order=["S0","S1","S2","S3",choice["dynamic"],"Both","Dynamic","Full"]
    for ax,metric,name,mx,color in zip(axes,("visitor","campus"),("游客主队等待（分钟）","师生排队等待（秒）"),(3.95,4.8),(TEAL,PLUM)):
        ax.set_title(name)
        for i,s in enumerate(order):
            v=data[s][metric]
            hw=data[s][metric+"_hw"]
            ax.barh(i,v,color=color if i in (6,7) else NAVY if i==0 else "#96aabd",height=.58)
            ax.errorbar(v,i,xerr=hw,color="#172536",capsize=3,lw=1.5)
            ax.text(v+hw+.06,i,f"{v:.2f}",va='center',fontsize=10)
        ax.set_yticks(range(8),labels if metric=="visitor" else [""]*8)
        ax.set_xlim(0,mx)
        ax.invert_yaxis()
        ax.grid(axis="x",color="#e1e8ed")
    save(fig,"policies")
    fig,axes=plt.subplots(1,2,figsize=(10,4.1),layout="constrained")
    for ax,k,title,tint in zip(axes,("visitor","campus"),("游客均值（分钟）","师生均值（秒）"),(TEAL,PLUM)):
        mat=np.full((5,4),np.nan)
        for ix,x in enumerate((10,20,40,60,80)):
            for iy,y in enumerate((0,5,10,15)):
                if y<x:
                    mat[ix,iy]=data[f"T{x}_{y}"][k]
        cmap=LinearSegmentedColormap.from_list("m",["#eff6f7",tint])
        ax.imshow(mat,cmap=cmap,aspect="auto")
        for (i,j),v in np.ndenumerate(mat):
            ax.text(j,i,("—" if np.isnan(v) else f"{v:.3f}"),ha='center',va='center',
                    color='white' if v>(np.nanmin(mat)+np.nanmax(mat))*.5 else NAVY)
        ax.set_xticks(range(4),[0,5,10,15])
        ax.set_yticks(range(5),[10,20,40,60,80])
        ax.set(xlabel="关闭阈值（人）",ylabel="开启阈值（人）")
        ax.set_title(title)
    save(fig,"matrix")
    fig,ax=plt.subplots(figsize=(10,3.1))
    for i,s in enumerate(["S0","Both","Dynamic","Full"]):
        allh=data[s]["total_hours"]
        other=data[s]["front_hours"]
        ax.barh(i,allh-other,height=.55,color=TEAL,label="人行道主队" if i==0 else None)
        ax.barh(i,other,left=allh-other,height=.55,color=PLUM,label="队首至首次通行或劝离" if i==0 else None)
        ax.text(allh+1,i,f"{allh:.1f}",va="center")
    ax.set_yticks(range(4),["现状","提醒和引导","动态组合","全时组合"])
    ax.set_xlim(0,100)
    ax.invert_yaxis()
    ax.grid(axis='x',color='#e1e8ed')
    ax.legend(loc="lower right",frameon=False,fontsize=10)
    ax.set_title("观察期内游客累计在系统中停留的时间（人·小时）")
    save(fig,"hours")
    shutil.copyfile(D/"output_analyzer_S0_Full.png",FIG/"policy_output.png")


def numrow(row):
    return {k:(float(v) if k!="scenario" else v) for k,v in row.items()}

def compose(data,choice,pairs):
    from string import Template
    t=choice["dynamic"]
    order=["S0","S1","S2","S3",t,"Both","Dynamic","Full"]
    labels=["S0 现状","S1 提醒","S2 引导","S3 全时","S4 动态","提醒和引导","动态组合","全时组合"]
    lines=[]
    for lab,key in zip(labels,order):
        r=data[key]
        lines.append(f"| {lab} | {r['visitor']:.2f} ± {r['visitor_hw']:.2f} | {r['early']:.2f} | "
                     f"{r['campus']:.2f} ± {r['campus_hw']:.2f} | {r['over30']:.2f}% | {r['remaining']:.1f} |")
    both=data["Full"]
    sat=read("policy_saturday.csv")
    sat_peak=next(r for r in read("policy_saturday_checks.csv") if r["time"]=="15:10:57" and float(r["mid_only"])==.7)
    time=data[t]
    d=data["Dynamic"]
    sep=data["Separate"]
    book=next(r for r in pairs if r["a"]=="Separate" and r["metric"]=="visitor")
    low,high,mu=[float(book[key])*60 for key in ("lower","upper","mean_diff")]
    fields=dict(sat_zero=f"{float(sat[0]['queue_all_mae']):.2f}",sat_mid=f"{float(sat[1]['queue_all_mae']):.2f}",
                sat_peak=f"{float(sat_peak['simulated']):.1f}",policy_rows="\n".join(lines),
                threshold="开线 %d 人、关线 %d 人"%(time["Ctrl_TidalOpen"],time["Ctrl_TidalClose"]),
                t_vis=f"{time['visitor']:.3f}",t_active=f"{time['active']:.1f}%",t_open=f"{time['openings']:.2f}",
                t40_vis=f"{data['T40_15']['visitor']:.3f}",t40_open=f"{data['T40_15']['openings']:.2f}",
                d_active=f"{d['active']:.2f}%",diff_vis=f"{(d['visitor']-both['visitor'])*60:.2f}",
                diff_cam=f"{both['campus']-d['campus']:.2f}",sep_vis=f"{sep['visitor']:.3f}",
                sep_cam=f"{sep['campus']:.2f}",sep_denied=f"{sep['denied']:.2f}",sep_redirect=f"{sep['rerouted']:.2f}",
                book_diff=f"{mu:.2f}",book_ci=f"[{low:.2f}, {high:.2f}]",
                book_text=("区间包含零，不能确定互通本身能缩短主队等待。它最直接的作用是避免有效预约访客折返。"
                           if low<=0<=high else "这一差值只涉及主队，互通还使原本需要转道的人免于二次排队。"))
    for sid in ("Gain5","Gain15","Gain20","Bias60","Bias80"):
        fields[sid.lower()]=f"{data[sid]['visitor']:.2f}"
    text=Template(Path(__file__).with_name("policy_report.md.in").read_text(encoding="utf8")).substitute(fields)
    return text


def main():
    data={r["scenario"]:numrow(r) for r in read("policy_results.csv")}
    choice=json.loads((D/"policy_choice.json").read_text(encoding="utf8"))
    # A revised experiment must not silently retain claims specific to this run.
    for sid,vis,cam,red in (("S0",2.962833,2.166821,25.6),("Full",.695802,3.301609,0)):
        r=data[sid]
        if (r["visitor"],r["campus"],r["rerouted"])!=(vis,cam,red):
            raise ValueError("Update interpretation for the changed experiment before publishing")
    if choice["optimized"]!="Full" or len(data)!=31 or data["Dynamic"]["rerouted"]!=0:
        raise ValueError("Check the policy selection and paths")
    text=compose(data,choice,read("policy_paired.csv"))
    static()
    plots(data,choice)
    (REPORT/"清华大学西门周末排队系统仿真与优化研究报告.md").write_text(text.rstrip()+"\n",encoding="utf8")

if __name__=="__main__":
    main()
