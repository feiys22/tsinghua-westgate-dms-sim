# -*- coding: utf-8 -*-
"""清华西门周末入校。双模型共用一套逻辑，参数切换提醒、引导与动态共享。"""

import csv
import io
import json
import os
import shutil
import sys
import time
import pythoncom
import win32clipboard
import win32com.client
from PIL import Image

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "processed_data")
MODEL_DIR = os.path.join(BASE_DIR, "arena_model")
os.makedirs(MODEL_DIR, exist_ok=True)

PARAMS = json.load(open(os.path.join(PROC_DIR, "arena_model_parameters.json"), "r", encoding="utf-8"))


CAL = PARAMS["calibration"]
PEAK_FACTOR = CAL["initial_factor"]
RECOVERY_FACTOR = CAL["recovery_factor"]
LATE_FACTOR = CAL["late_factor"]


def replay_arrivals():
    """同批游客的间隔为 0，时刻表嵌入 .doe，演示时不依赖外部 CSV。"""
    with open(os.path.join(PROC_DIR, "visitor_arrival_replay.csv"), encoding="utf-8-sig") as fh:
        return [int(row["elapsed_ms"]) for row in csv.DictReader(fh)
                for _ in range(int(row["people"]))]


REMINDER = {"Ctrl_ReminderGain": 0.10}
GUIDANCE = {"Ctrl_MidTie": 0.50, "Ctrl_MidLonger": 0}
SHARING = {"Ctrl_BorrowMode": 1}
COMBINED = {**REMINDER, **GUIDANCE, **SHARING}


def rgb(r, g, b):
    return r + (g << 8) + (b << 16)


def style_shape(m, sh, fill_col=None, line_col=None, lw=1, brush=1, txt_col=None):
    sel = m.ActiveView.Selection
    sel.DeselectAll()
    sel.Add(sh)
    if fill_col is not None:
        sel.BrushPattern = brush
        sel.FillColor = fill_col
    elif brush == 0:
        sel.BrushPattern = 0
    if line_col is not None:
        sel.LineColor = line_col
        sel.LineWidth = lw
    if txt_col is not None:
        sel.TextColor = txt_col
    sel.DeselectAll()
    return sh


def draw_box(m, x1, y1, x2, y2, fill_col, line_col, lw=1, brush=1):
    sh = m.Shapes.CreateBox(x1, y1, x2, y2)
    return style_shape(m, sh, fill_col=fill_col, line_col=line_col, lw=lw, brush=brush)


def draw_ellipse(m, x1, y1, x2, y2, fill_col, line_col, lw=1):
    sh = m.Shapes.CreateEllipse(x1, y1, x2, y2)
    return style_shape(m, sh, fill_col=fill_col, line_col=line_col, lw=lw, brush=1)


def draw_line(m, x1, y1, x2, y2, line_col, lw=1):
    sh = m.Shapes.CreateLine(x1, y1, x2, y2)
    return style_shape(m, sh, line_col=line_col, lw=lw)


def draw_text(m, x, y, text, size=72, bold=False, color=0):
    sh = m.Shapes.CreateText(x, y, text, "Arial", size, 0, bold, False, False)
    return style_shape(m, sh, txt_col=color)


def connect(target_m, src, dst, src_op="Next Label", dst_op="Label"):
    target_m.Connections.Create(src, dst, src_op, dst_op)


def create_var(m, name, init_val=None, rows=None, clear_opt="System"):
    v = m.Modules.Create("BasicProcess", "Variable", 240, 12800)
    v.SetData("Name", name)
    if rows is not None:
        v.SetData("Rows", str(rows))
    v.SetData("Clear Option", clear_opt)
    if init_val is not None:
        v.SetData("Initial Value(1)", str(init_val))
    return v


def create_attr(m, name):
    a = m.Modules.Create("BasicProcess", "Attribute", 600, 12800)
    a.SetData("Name", name)
    return a


def create_res(m, name, cap=1):
    r = m.Modules.Create("BasicProcess", "Resource", 960, 12800)
    r.SetData("Name", name)
    r.SetData("Capacity", str(cap))
    return r


def create_entity(m, name, pic):
    e = m.Modules.Create("BasicProcess", "Entity", 1320, 12800)
    e.SetData("Name", name)
    e.SetData("Picture", pic)
    return e


def create_decide(tm, name, expr, pos):
    d = tm.Modules.Create("BasicProcess", "Decide", pos[0], pos[1])
    d.SetData("Name", name)
    d.SetData("Type", "2-way by Condition")
    d.SetData("If", "Expression")
    d.SetData("Value", expr)
    return d


def create_assign(tm, name, items, pos):
    a = tm.Modules.Create("BasicProcess", "Assign", pos[0], pos[1])
    a.SetData("Name", name)
    for idx, it in enumerate(items, start=1):
        kind = it[0]
        if kind == "var":
            a.SetData(f"Type({idx})", "Variable")
            a.SetData(f"VName({idx})", it[1])
            a.SetData(f"Value({idx})", it[2])
        elif kind == "arr1d":
            a.SetData(f"Type({idx})", "Variable Array (1D)")
            a.SetData(f"VName({idx})", it[1])
            a.SetData(f"Row({idx})", it[2])
            a.SetData(f"Value({idx})", it[3])
        elif kind == "attr":
            a.SetData(f"Type({idx})", "Attribute")
            a.SetData(f"AName({idx})", it[1])
            a.SetData(f"Value({idx})", it[2])
        elif kind == "pic":
            a.SetData(f"Type({idx})", "Entity Picture")
            a.SetData(f"PicName({idx})", it[1])
        elif kind == "other":
            a.SetData(f"Type({idx})", "Other")
            a.SetData(f"OtherName({idx})", it[1])
            a.SetData(f"Value({idx})", it[2])
    return a


def create_process(tm, name, res_name, expr, units, pos):
    p = tm.Modules.Create("BasicProcess", "Process", pos[0], pos[1])
    p.SetData("Name", name)
    p.SetData("Action", "Seize Delay Release")
    p.SetData("Resource Type(1)", "Resource")
    p.SetData("Resource Name(1)", res_name)
    p.SetData("Quantity(1)", "1")
    p.SetData("DelayType", "Expression")
    p.SetData("Units", units)
    p.SetData("Expression", expr)
    return p


def create_station(tm, name, statn, pos):
    st = tm.Modules.Create("DiscreteProcessing", "Station", pos[0], pos[1])
    st.SetData("Name", name)
    st.SetData("Statn", statn)
    return st


def create_route(tm, name, dest_statn, expr, units, pos):
    rt = tm.Modules.Create("DiscreteProcessing", "Route", pos[0], pos[1])
    rt.SetData("Name", name)
    rt.SetData("RouteTime", expr)
    rt.SetData("Units", units)
    rt.SetData("SG", "Station")
    rt.SetData("Station", dest_statn)
    return rt


def create_record(tm, name, entries, pos):
    r = tm.Modules.Create("BasicProcess", "Record", pos[0], pos[1])
    r.SetData("Name", name)
    for idx, (val_expr, tname) in enumerate(entries, start=1):
        r.SetData(f"Type({idx})", "Expression")
        r.SetData(f"Value({idx})", val_expr)
        r.SetData(f"Tally Name({idx})", tname)
    return r


def create_clone(tm, name, dest_label, pos):
    cl = tm.Modules.Create("BasicProcess", "Clone", pos[0], pos[1])
    cl.SetData("Name", name)
    cl.SetData("Number(1)", "1")
    cl.SetData("Destination(1)", dest_label)
    return cl


def create_label(tm, lbl_name, pos):
    lb = tm.Modules.Create("BasicProcess", "Label", pos[0], pos[1])
    lb.SetData("Label Name", lbl_name)
    return lb


def create_goto(tm, lbl_name, pos):
    gt = tm.Modules.Create("BasicProcess", "Go to Label", pos[0], pos[1])
    gt.SetData("Label Name", lbl_name)
    return gt


def create_dispose(tm, name, pos):
    d = tm.Modules.Create("BasicProcess", "Dispose", pos[0], pos[1])
    d.SetData("Name", name)
    return d


def draw_light_zone(m, x1, y1, x2, y2, accent_rgb, title):
    """极简轻盈浅灰线框分区 (brush=0 绝不遮挡底层模块, 左上角细色块+小标题)。"""
    draw_box(m, x1, y1, x2, y2, None, rgb(203, 213, 225), lw=2, brush=0)
    draw_box(m, x1, y1, x1 + 95, y1 + 150, accent_rgb, accent_rgb, lw=1)
    draw_text(m, x1 + 150, y1 + 115, title, size=76, bold=True, color=accent_rgb)


def gxy(bx, by, col, row=0.0):
    return int(round(bx + col * 920)), int(round(by + row * 640))


def build_master_model(
    app,
    save_path,
    ctrl_overrides=None,
    demand_scale=1.0,
    n_reps=1,
    add_animation=True,
    scenario_badge="BASELINE (S0)",
    replay=True,
):
    ctrl = {
        "Ctrl_ReminderGain": 0,  # 正常扫码节省比例，仅为情景假设
        "Ctrl_MidTie": 0.70,     # 两边人数相同，选中道
        "Ctrl_MidLonger": 0.20,  # 右侧人少，仍选中道
        "Ctrl_BorrowMode": 0,    # 0 师生专用，1 允许动态共享
        "Ctrl_TidalOpen": 40,
        "Ctrl_TidalClose": 15,
        "Ctrl_PeakFactor": PEAK_FACTOR,  # 各段均为等效工作量，不能解释为设备变速
        "Ctrl_Recovery": RECOVERY_FACTOR,
        "Ctrl_LateFactor": LATE_FACTOR,
        "Ctrl_EndRecovery": CAL["recovery_stop_min"],
        "Ctrl_RedirectShare": 0,  # 未知身份，单独做敏感性分析
    }
    if ctrl_overrides:
        unknown = set(ctrl_overrides) - set(ctrl)
        if unknown:
            raise ValueError(f"Unknown controls: {unknown}")
        ctrl.update(ctrl_overrides)

    m = app.Models.Add()
    m.BatchMode = True
    m.QuietMode = True
    m.DisableReportDatabase = True
    m.DisplayDefaultReport = 0
    m.ActiveView.AutoConnect = False
    m.ActiveView.SmartConnections = True

    m.BaseTimeUnits = 2  # Minutes
    m.ReplicationLength = PARAMS["simulation_length_min"]
    m.ReplicationLengthTimeUnits = 2
    m.WarmUpPeriod = 0
    m.NumberOfReplications = n_reps
    m.ProjectTitle = "West Gate - Visitor Queues and Campus Access"
    m.AnalystName = "DMS Group 2026"

    # 注册 6 套独立名称透明角色图标 (多数人群保持精致人物 + 少数吸睛彩蛋换成皮卡丘/可达鸭/萌系小熊猫!)
    plb_chars = os.path.join(MODEL_DIR, "assets", "WestGate_Characters.plb")
    if os.path.exists(plb_chars):
        ep = m.EntityPictures.Item(1)
        for st_name, pic_idx in [
            ("Picture.WG_Normal",   3),   # 蓝背包普通游客 (人物主体)
            ("Picture.WG_Stroller", 4),   # 推车/拉杆箱萌系小熊猫 (吸睛彩蛋)
            ("Picture.WG_Reject",   12),  # 抱头红问号可达鸭 (吸睛彩蛋)
            ("Picture.WG_Walk",     15),  # 清华紫抱书步行师生 (人物主体)
            ("Picture.WG_Bike",     16),  # 清华紫骑车师生 (人物主体)
            ("Picture.WG_Photo",    17),  # 挂相机比耶皮卡丘 (吸睛彩蛋)
        ]:
            ep.SetPicture(st_name, plb_chars, pic_idx)

    # ---------------------------------------------------------
    # 1. 全局数据定义 (Entity / Attribute / Variable / Resource / Set / Schedule / Statistic)
    # ---------------------------------------------------------
    create_entity(m, "Visitor", "Picture.WG_Normal")
    create_entity(m, "Campus User", "Picture.WG_Walk")
    create_entity(m, "Control Token", "Picture.WG_Normal")
    create_entity(m, "Photo Visitor", "Picture.WG_Photo")

    for aname in [
        "Attr_ArriveTime",
        "Attr_WaitMin",
        "Attr_VisitorType",
        "Attr_IsBike",
        "Attr_CampusSec",
        "Attr_ScanFail",
        "Attr_Prio",
        "Attr_EntityKind",
        "Attr_Choice",
    ]:
        create_attr(m, aname)

    create_var(m, "Arr_EnterTime", rows=3500)
    create_var(m, "Arr_VType", rows=3500)
    create_var(m, "Var_Head", init_val=1)
    create_var(m, "Var_Tail", init_val=0)
    create_var(m, "Var_Upstream_Q", init_val=0)
    create_var(m, "Var_TidalOpen", init_val=0)
    create_var(m, "Var_InTransit", init_val=0)
    create_var(m, "Var_Vis_Passed", init_val=0)
    create_var(m, "Var_Vis_Rejected", init_val=0)
    create_var(m, "Var_Vis_UsedTidal", init_val=0)
    create_var(m, "Var_Vis_StrollerPass", init_val=0)
    create_var(m, "Var_Campus_Passed", init_val=0)
    create_var(m, "Var_Joined", init_val=0)

    for rname in [
        "Res_Gate_Mid", "Res_Gate_Right", "Res_Gate_Left",
        "Res_Campus_Fixed", "Res_Campus_Tidal", "Res_Photo_Spot",
    ]:
        create_res(m, rname, cap=1)

    pic_set = m.Modules.Create("BasicProcess", "Set", 2340, 12800)
    pic_set.SetData("Name", "Set_Visitor_Pics")
    pic_set.SetData("Type", "Entity Picture")
    for idx_p, pname in enumerate(
        [
            "Picture.WG_Normal",   # 1: 普通刷证游客
            "Picture.WG_Stroller", # 2: 推车/拉杆箱游客 (萌系熊猫)
            "Picture.WG_Normal",   # 3: 人工/护照核验游客
            "Picture.WG_Normal",   # 4: 免票儿童
            "Picture.WG_Reject",   # 5: 未预约劝离 (抱头可达鸭)
        ],
        start=1,
    ):
        pic_set.SetData(f"Picture Name({idx_p})", pname)

    q_tidal = m.Modules.Create("BasicProcess", "Queue", 2640, 12800)
    q_tidal.SetData("Name", "Tidal Shared Turnstile.Queue")
    q_tidal.SetData("Type", "Lowest Attribute Value")
    q_tidal.SetData("Attribute", "Attr_Prio")

    if not replay:
        sched = m.Modules.Create("BasicProcess", "Schedule", 3240, 12800)
        sched.SetData("Name", "Sched_Visitor_Arrival")
        sched.SetData("Type", "Arrival")
        sched.SetData("Units", "Minutes")
        for i, row in enumerate(PARAMS["arrival_schedule_5min"], start=1):
            rate = round(float(row["arena_schedule_batches_per_hr"]) * demand_scale, 2)
            sched.SetData(f"Capacity({i})", str(rate))
            sched.SetData(f"Duration({i})", str(5 - PARAMS["start_min_after_1300"]) if i == 1 else "5")

    # Time-Persistent + Frequency (5 档拥堵频次) + Output (Output Analyzer .dat)
    st_q = m.Modules.Create("AdvancedProcess", "Statistic", 4200, 12800)
    st_q.SetData("Name", "DStat_Total_Snake_Q")
    st_q.SetData("Type", "Time-Persistent")
    st_q.SetData("DExp", "Var_Upstream_Q + NQ(South Snake Queue.Queue)")
    st_q.SetData("DLabel", "Total_Snake_Queue")

    st_t = m.Modules.Create("AdvancedProcess", "Statistic", 4600, 12800)
    st_t.SetData("Name", "DStat_Tidal_Active")
    st_t.SetData("Type", "Time-Persistent")
    st_t.SetData("DExp", "Var_TidalOpen")
    st_t.SetData("DLabel", "Tidal_Gate_Active")

    st_freq = m.Modules.Create("AdvancedProcess", "Statistic", 5000, 12800)
    st_freq.SetData("Name", "Freq_Sidewalk_Congestion")
    st_freq.SetData("Type", "Frequency")
    st_freq.SetData("ValueState", "Value")
    st_freq.SetData("FValue", "Var_Upstream_Q + NQ(South Snake Queue.Queue)")
    st_freq.SetData("FLabel", "Sidewalk_Congestion_Level")
    for c_idx, (vr, v1, v2, clbl) in enumerate(
        [
            ("Constant", "0", "", "Empty_0"),
            ("Range", "0", "45", "Front_1_45"),
            ("Range", "45", "100", "Moderate_46_100"),
            ("Range", "100", "200", "Heavy_101_200"),
        ],
        start=1,
    ):
        st_freq.SetData(f"ValueRange({c_idx})", vr)
        st_freq.SetData(f"Value1({c_idx})", v1)
        if v2:
            st_freq.SetData(f"Value2({c_idx})", v2)
        st_freq.SetData(f"Category({c_idx})", clbl)
        st_freq.SetData(f"ExcInc({c_idx})", "Include")

    scen_stem = os.path.splitext(os.path.basename(save_path))[0]
    st_out_vis = m.Modules.Create("AdvancedProcess", "Statistic", 5400, 12800)
    st_out_vis.SetData("Name", "Out_Vis_Wait_Avg")
    st_out_vis.SetData("Type", "Output")
    st_out_vis.SetData("DExp", "TAVG(Tally_Vis_TotalWait)")
    st_out_vis.SetData("DLabel", "Out_Vis_Wait_Min")
    st_out_vis.SetData("DOutputFile", f"{scen_stem}_vis_wait.dat")

    st_out_camp = m.Modules.Create("AdvancedProcess", "Statistic", 5800, 12800)
    st_out_camp.SetData("Name", "Out_Campus_Wait_Avg")
    st_out_camp.SetData("Type", "Output")
    st_out_camp.SetData("DExp", "TAVG(Tally_Campus_WaitSec)")
    st_out_camp.SetData("DLabel", "Out_Campus_Wait_Sec")
    st_out_camp.SetData("DOutputFile", f"{scen_stem}_campus_wait.dat")

    fits = PARAMS["service_fits_sec"]
    p_fail = PARAMS["p_rework_to_left"]
    init_total = int(round(PARAMS["initial_backlog_people"] * demand_scale))
    expr_mid_ok = fits["sun_gate_mid_normal"]["arena_expr"]
    expr_right_ok = fits["sun_gate_right_normal"]["arena_expr"]
    expr_left_card = fits["sun_gate_left_card"]["arena_expr"]
    expr_left_man = fits["sun_gate_left_manual"]["arena_expr"]
    expr_fail_scan = fits["sun_gate_mid_fail_to_left"]["arena_expr"]
    expr_reject = fits["sun_shed_reject_delay"]["arena_expr"]
    expr_campus = fits["sat_campus_service"]["arena_expr"]
    # 服务和选道使用其他流，避免改变闸机政策时扰动到达过程。
    def stream(expr, number):
        return expr[:-1] + f", {number})"
    expr_mid_ok = stream(expr_mid_ok, 2)
    expr_right_ok = stream(expr_right_ok, 3)
    expr_left_card = stream(expr_left_card, 4)
    expr_left_man = stream(expr_left_man, 4)
    expr_campus = stream(expr_campus, 5)
    expr_reject = stream(expr_reject, 6)
    expr_fail_scan = stream(expr_fail_scan, 7)
    expr_photo = fits["sat_photo_duration"]["arena_expr"].replace(")", ", 9)")
    batch_disc = PARAMS["visitor_batch_disc"]
    vtype_disc = PARAMS["visitor_type_disc"]
    fail_disc = f"(UNIF(0,1,7) < {p_fail:.4f})"
    walk_mean_min = round(60.0 / PARAMS["campus_walk_batches_per_hr"], 4)
    bike_mean_min = round(60.0 / PARAMS["campus_bike_batches_per_hr"], 4)
    walk_disc = PARAMS["campus_walk_batch_disc"]
    bike_disc = PARAMS["campus_bike_batch_disc"]

    sidewalk = "(Var_Upstream_Q + NQ(South Snake Queue.Queue))"
    tidal_expr = (
        f"(Ctrl_BorrowMode == 1) && (({sidewalk} >= Ctrl_TidalOpen) || "
        f"((Var_TidalOpen == 1) && ({sidewalk} > Ctrl_TidalClose)))"
    )
    # 等候者和正在服务者都计入眼前的人数。共享名额预留给在途游客。
    mid = "(NQ(Mid ID Turnstile.Queue) + NR(Res_Gate_Mid))"
    right = "(NQ(Right ID Turnstile.Queue) + NR(Res_Gate_Right))"
    shared_room = "((Var_TidalOpen == 1) && (Var_InTransit + NQ(Tidal Shared Turnstile.Queue) < 3))"
    # 分段系数来自 FIFO 累计流量差。它只描述合计处理节奏，不额外创建服务节点。
    t1, t2 = CAL["pivot_elapsed_min"], "Ctrl_EndRecovery"
    effort = (f"(1+(TNOW<{t1})*(Ctrl_PeakFactor-1)"
              f"+((TNOW>={t1}) && (TNOW<{t2}))*(Ctrl_Recovery-1)+(TNOW>={t2})*(Ctrl_LateFactor-1))")
    reject_weight = PARAMS["reject_effort_per_person"]

    def scan_time(normal):
        return (
            f"((Attr_VisitorType >= 5)*{expr_reject}*{reject_weight} + Attr_ScanFail*{expr_fail_scan} + "
            f"(Attr_VisitorType == 1)*(1-Attr_ScanFail)*{normal}*(1-Ctrl_ReminderGain))*{effort}"
        )

    # =========================================================================
    # 2. 方案 B 原生 3 大 Submodel 引擎 (排在顶层 Row 4A, 可双击展开查看内部!)
    # =========================================================================
    sm_fifo = m.Submodels.Create("Sub1_Sidewalk_FIFO", 950, 6220)
    sm_fifo.NumEntryPoints = 0; sm_fifo.NumExitPoints = 0
    sm_exit = m.Submodels.Create("Sub2_Exit_Routes_and_KPI", 3700, 6220)
    sm_exit.NumEntryPoints = 0; sm_exit.NumExitPoints = 0
    sm_ctrl = m.Submodels.Create("Sub3_Tidal_Controller", 6450, 6220)
    sm_ctrl.NumEntryPoints = 0; sm_ctrl.NumExitPoints = 0

    # -------------------------------------------------------------------------
    # SUBMODEL 1: Upstream FIFO for the student edition
    # -------------------------------------------------------------------------
    s1 = sm_fifo.Model
    s1.Show(); s1.ActiveView.AutoConnect = False

    lb_fin = create_label(s1, "To_Sub1_FIFO_In", gxy(400, 1850, 0, 0))
    dec_fr = create_decide(s1, "Front Queue Under 45", "(Var_Upstream_Q == 0) && (NQ(South Snake Queue.Queue) < 45)", gxy(400, 1850, 1.3, 0))
    gt_snk = create_goto(s1, "From_Sub1_Queue_Front", gxy(400, 1850, 2.6, -0.35))
    asg_pu = create_assign(
        s1, "Push Upstream FIFO",
        [
            ("var", "Var_Tail", "Var_Tail + 1"),
            ("arr1d", "Arr_EnterTime", "Var_Tail", "Attr_ArriveTime"),
            ("arr1d", "Arr_VType", "Var_Tail", "Attr_VisitorType"),
            ("var", "Var_Upstream_Q", "Var_Upstream_Q + 1"),
        ],
        gxy(400, 1850, 2.6, 0.45),
    )
    dp_buf = create_dispose(s1, "Buffered in FIFO", gxy(400, 1850, 3.9, 0.45))
    connect(s1, lb_fin, dec_fr)
    connect(s1, dec_fr, gt_snk, "Next Label Yes", "Label")
    connect(s1, dec_fr, asg_pu, "Next Label No", "Label")
    connect(s1, asg_pu, dp_buf)

    lb_post = create_label(s1, "To_Sub1_FIFO_Refill", gxy(400, 3050, 0, 0))
    dec_rf = create_decide(s1, "Refill Front", "(Var_Upstream_Q > 0) && (NQ(South Snake Queue.Queue) < 45)", gxy(400, 3050, 1.3, 0))
    cl_pp = create_clone(s1, "Trigger Pop", "Pop_Upstream_FIFO", gxy(400, 3050, 2.6, -0.35))
    gt_th = create_goto(s1, "From_Sub1_Queue_Head", gxy(400, 3050, 3.9, 0))
    connect(s1, lb_post, dec_rf)
    connect(s1, dec_rf, cl_pp, "Next Label Yes", "Label")
    connect(s1, cl_pp, gt_th, "Next Label Orig", "Label")
    connect(s1, dec_rf, gt_th, "Next Label No", "Label")

    lb_pp = create_label(s1, "Pop_Upstream_FIFO", gxy(400, 4150, 0, 0))
    asg_pp = create_assign(
        s1, "Pop From FIFO",
        [
            ("attr", "Attr_ArriveTime", "Arr_EnterTime(Var_Head)"),
            ("attr", "Attr_VisitorType", "Arr_VType(Var_Head)"),
            ("attr", "Attr_EntityKind", "1"),
            ("attr", "Attr_Prio", "2"),
            ("other", "Entity.Picture", "Set_Visitor_Pics(Attr_VisitorType)"),
            ("var", "Var_Head", "Var_Head + 1"),
            ("var", "Var_Upstream_Q", "Var_Upstream_Q - 1"),
        ],
        gxy(400, 4150, 1.3, 0),
    )
    gt_snk2 = create_goto(s1, "From_Sub1_Queue_Front", gxy(400, 4150, 2.6, 0))
    connect(s1, lb_pp, asg_pp); connect(s1, asg_pp, gt_snk2)

    # -------------------------------------------------------------------------
    # SUBMODEL 2: 4-Track Post-Gate Exit Animation (Dual Tsinghua Rd + Straight + S-Bend) & KPIs
    # -------------------------------------------------------------------------
    s2 = sm_exit.Model
    s2.Show(); s2.ActiveView.AutoConnect = False

    # 左半侧: 4 条极简 3 模块出闸轨 (步行时长均为精确常数, 落地时精确扣除, 省去9个冗余模块!)
    # 实验版在游客核验完成、进入出闸动画前计数。师生和转左重试不重复计数。
    if not add_animation:
        create_var(m, "Var_GatePassed", init_val=0)

    def gate_exit(source, station, row, name):
        if add_animation:
            connect(s2, source, station)
        else:
            a = create_assign(s2, name, [
                ("var", "Var_GatePassed", "Var_GatePassed + (Attr_EntityKind == 1)")
            ], gxy(400, row, 0.65, 0))
            connect(s2, source, a)
            connect(s2, a, station)

    # 轨 1: 固定师生道 -> 清华路左车道 (X=2842)
    lb_ecf = create_label(s2, "To_Sub2_Exit_CampFix", gxy(400, 650, 0, 0))
    st_cfx = create_station(s2, "Exit Tsinghua Left", "Sta_CampFix_Exit", gxy(400, 650, 1.3, 0))
    rt_cfx = create_route(s2, "Tsinghua Left Lane", "Sta_CampFix_Top", "(Attr_IsBike == 1) * 2.0 + (Attr_IsBike == 0) * 4.5", "Seconds", gxy(400, 650, 2.6, 0))
    connect(s2, lb_ecf, st_cfx); connect(s2, st_cfx, rt_cfx, "Next", "Label")

    # 轨 2: 潮汐共享道(师生+借道游客) -> 清华路右车道 (X=3360)
    lb_etd = create_label(s2, "To_Sub2_Exit_Tidal", gxy(400, 1550, 0, 0))
    st_tdx = create_station(s2, "Exit Tsinghua Right", "Sta_Tidal_Exit", gxy(400, 1550, 1.3, 0))
    rt_tdx = create_route(
        s2, "Tsinghua Right Lane", "Sta_Tidal_Top",
        "(Attr_EntityKind == 2) * ((Attr_IsBike == 1) * 2.0 + (Attr_IsBike == 0) * 4.5) + (Attr_EntityKind == 1) * 4.0",
        "Seconds", gxy(400, 1550, 2.6, 0),
    )
    gate_exit(lb_etd, st_tdx, 1550, "Count Shared Pass"); connect(s2, st_tdx, rt_tdx, "Next", "Label")

    # 轨 3: 左宽道 -> 翡翠绿直行道 (推车熊猫/人工/返工, 4.5s)
    lb_el = create_label(s2, "To_Sub2_Exit_Left", gxy(400, 2450, 0, 0))
    st_lx = create_station(s2, "Exit Straight", "Sta_Left_Exit", gxy(400, 2450, 1.3, 0))
    rt_lx = create_route(s2, "Glide Straight 4.5s", "Sta_Left_Top", "4.5", "Seconds", gxy(400, 2450, 2.6, 0))
    gate_exit(lb_el, st_lx, 2450, "Count Wide Pass"); connect(s2, st_lx, rt_lx, "Next", "Label")

    # 轨 4: 中/右刷证道 -> S 形铁马弯道 (8.0s)
    lb_em = create_label(s2, "To_Sub2_Exit_MR", gxy(400, 3350, 0, 0))
    st_mx = create_station(s2, "Exit Serpentine", "Sta_MR_Exit", gxy(400, 3350, 1.3, 0))
    rt_mx = create_route(s2, "Weave S Bend 8s", "Sta_MR_Top", "8.0", "Seconds", gxy(400, 3350, 2.6, 0))
    gate_exit(lb_em, st_mx, 3350, "Count ID Pass"); connect(s2, st_mx, rt_mx, "Next", "Label")

    # 右半侧: 4 处校内落地站 -> 单一师生 KPI & 单一游客 KPI -> Dispose (零重复, 教科书级清爽!)
    st_cf_top = create_station(s2, "Arrived Tsinghua Left", "Sta_CampFix_Top", gxy(4500, 650, 0, 0))
    st_td_top = create_station(s2, "Arrived Tsinghua Right", "Sta_Tidal_Top", gxy(4500, 1550, 0, 0))
    dec_ic = create_decide(s2, "Campus User Check", "Attr_EntityKind == 2", gxy(4500, 1550, 1.25, 0))

    asg_c_pass = create_assign(
        s2, "Count Campus Pass",
        [
            ("attr", "Attr_WaitMin", "MX(0, TNOW - Attr_ArriveTime - (Attr_CampusSec + 4.5 - 2.5*Attr_IsBike)/60)"),
            ("var", "Var_Campus_Passed", "Var_Campus_Passed + 1"),
        ],
        gxy(4500, 820, 2.55, 0),
    )
    rec_c = create_record(
        s2, "Record Campus Stats",
        [("60*Attr_WaitMin", "Tally_Campus_WaitSec"), ("60*Attr_WaitMin > 30", "Tally_Campus_Over30s")],
        gxy(4500, 820, 3.85, 0),
    )
    dp_c = create_dispose(s2, "Campus Entered", gxy(4500, 820, 5.15, 0))
    connect(s2, st_cf_top, asg_c_pass, "Next", "Label")
    connect(s2, st_td_top, dec_ic, "Next", "Label")
    connect(s2, dec_ic, asg_c_pass, "Next Label Yes", "Label")
    connect(s2, asg_c_pass, rec_c); connect(s2, rec_c, dp_c)

    st_il = create_station(s2, "Arrived Straight", "Sta_Left_Top", gxy(4500, 2450, 0, 0))
    st_im = create_station(s2, "Arrived S Bend", "Sta_MR_Top", gxy(4500, 3350, 0, 0))

    # 等待在离开人行道的瞬间记录，出口只更新完成入校人数。
    asg_vk = create_assign(s2, "Count Visitor Entry", [
        ("var", "Var_Vis_Passed", "Var_Vis_Passed + 1"),
        ("var", "Var_Vis_StrollerPass", "Var_Vis_StrollerPass + (Attr_VisitorType == 2)"),
    ], gxy(4500, 2550, 1.8))
    dec_st = create_decide(s2, "Stroller or Luggage", "Attr_VisitorType == 2", gxy(4500, 2550, 4.3))
    rec_st = create_record(s2, "Record Stroller Wait", [("Attr_WaitMin", "Tally_Stroller_Wait")], gxy(4500, 2550, 5.45, -0.45))
    dp_v = create_dispose(s2, "Visitors Entered", gxy(4500, 2550, 6.6, 0))
    connect(s2, dec_ic, asg_vk, "Next Label No", "Label")
    connect(s2, st_il, asg_vk, "Next", "Label")
    connect(s2, st_im, asg_vk, "Next", "Label")
    connect(s2, asg_vk, dec_st)
    connect(s2, dec_st, rec_st, "Next Label Yes", "Label")
    connect(s2, rec_st, dp_v); connect(s2, dec_st, dp_v, "Next Label No", "Label")

    # -------------------------------------------------------------------------
    # SUBMODEL 3: Tidal Hysteresis Controller (40/15)
    # -------------------------------------------------------------------------
    s3 = sm_ctrl.Model
    s3.Show(); s3.ActiveView.AutoConnect = False

    cr_ct = s3.Modules.Create("BasicProcess", "Create", *gxy(400, 700, 0, 0))
    cr_ct.SetData("Name", "Review Every 30 Seconds"); cr_ct.SetData("Entity Type", "Control Token")
    cr_ct.SetData("Interarrival Type", "Constant"); cr_ct.SetData("Value", "0.5")
    cr_ct.SetData("Units", "Minutes"); cr_ct.SetData("First Creation", "0.0")
    asg_ct = create_assign(s3, "Review Shared Access", [("var", "Var_TidalOpen", tidal_expr)], gxy(400, 700, 1.4, 0))
    dp_ct = create_dispose(s3, "Tick Done", gxy(400, 700, 2.8, 0))
    connect(s3, cr_ct, asg_ct); connect(s3, asg_ct, dp_ct)

    # =========================================================================
    # 3. 顶层物理主干
    # =========================================================================
    m.Show()
    m.ActiveView.AutoConnect = False

    # ROW 1: 初始人群、新到达和一字长队
    X1, Y1 = 360, 780
    cr_init = m.Modules.Create("BasicProcess", "Create", *gxy(X1, Y1, 0, -0.32))
    cr_init.SetData("Name", "Initial Visitor Queue"); cr_init.SetData("Entity Type", "Visitor")
    cr_init.SetData("Interarrival Type", "Constant"); cr_init.SetData("Value", "0.0001")
    cr_init.SetData("Units", "Minutes"); cr_init.SetData("Batch Size", "1")
    cr_init.SetData("Max Batches", str(init_total)); cr_init.SetData("First Creation", "0.0")

    cr_vis = m.Modules.Create("BasicProcess", "Create", *gxy(X1, Y1, 0, 0.58))
    cr_vis.SetData("Entity Type", "Visitor")
    if replay:
        times = replay_arrivals()
        if demand_scale != 1 or times[0] <= init_total*6 or times != sorted(times):
            raise ValueError("Replay requires the original time order after the initial queue")
        # Create 先计算下一次间隔，再把本次游客送至 Register Visitor 累加入队人数。
        # 首人到达时 Var_Joined = init_total。Max Batches 防止末尾再生成实体。
        gaps = create_var(m, "Arr_VisitorGapSec", rows=len(times))
        for i, gap in enumerate([b-a for a,b in zip(times,times[1:])] + [9000000], 1):
            gaps.SetData(f"Initial Value({i})", str(gap/1000))
        cr_vis.SetData("Name", "Recorded Visitor Arrivals")
        cr_vis.SetData("Interarrival Type", "Expression")
        cr_vis.SetData("Expression", f"Arr_VisitorGapSec(MX(1,Var_Joined-{init_total-1}))")
        cr_vis.SetData("Units", "Seconds")
        cr_vis.SetData("Batch Size", "1")
        cr_vis.SetData("Max Batches", str(len(times)))
        cr_vis.SetData("First Creation", str(times[0]/1000))
    else:
        cr_vis.SetData("Name", "Visitor Batch Arrivals")
        cr_vis.SetData("Interarrival Type", "Schedule")
        cr_vis.SetData("Schedule", "Sched_Visitor_Arrival")
        cr_vis.SetData("Batch Size", batch_disc)
        cr_vis.SetData("First Creation", "0.05")

    asg_vis = create_assign(m, "Register Visitor", [
        ("attr", "Attr_ArriveTime", "TNOW"), ("attr", "Attr_EntityKind", "1"),
        ("attr", "Attr_Prio", "2"), ("attr", "Attr_VisitorType", vtype_disc),
        ("var", "Var_Joined", "Var_Joined + 1"),
        ("other", "Entity.Picture", "Set_Visitor_Pics(Attr_VisitorType)"),
    ], gxy(X1, Y1, 1.4, 0.13))
    gt_fifo = create_goto(m, "To_Sub1_FIFO_In", gxy(X1, Y1, 2.7, 0.13))
    lb_snk = create_label(m, "From_Sub1_Queue_Front", gxy(X1, Y1, 4, 0.13))
    hold_snake = m.Modules.Create("AdvancedProcess", "Hold", *gxy(X1, Y1, 5.25, 0.13))
    hold_snake.SetData("Name", "South Snake Queue")
    hold_snake.SetData("Type", "Scan for Condition")
    hold_snake.SetData("QSG", "Queue")
    hold_snake.SetData("QName", "South Snake Queue.Queue")
    # 共用队首只等下游空位，无独立棚口耗时。每个普通闸机最多两人等候。
    hold_snake.SetData("Condition", f"({mid} < 3) || ({right} < 3) || {shared_room}")
    gt_post = create_goto(m, "To_Sub1_FIFO_Refill", gxy(X1, Y1, 6.5, 0.13))
    lb_head = create_label(m, "From_Sub1_Queue_Head", gxy(X1, Y1, 7.8, 0.13))
    stamp = create_assign(m, "Measure Sidewalk Wait", [
        ("attr", "Attr_WaitMin", "TNOW - Attr_ArriveTime"),
    ], gxy(X1, Y1, 9, 0.13))
    rec_v = create_record(m, "Record Sidewalk Wait", [
        ("Attr_WaitMin", "Tally_Vis_TotalWait")
    ], gxy(X1, Y1, 10.35, 0.13))
    gt_shed = create_goto(m, "To_Gate_Choice", gxy(X1, Y1, 11.6, 0.13))
    connect(m, cr_init, asg_vis)
    connect(m, cr_vis, asg_vis)
    connect(m, asg_vis, gt_fifo)
    connect(m, lb_snk, hold_snake, "Next Label", "QLabel")
    connect(m, hold_snake, gt_post)
    connect(m, lb_head, stamp)
    connect(m, stamp, rec_v)
    connect(m, rec_v, gt_shed)

    # ROW 2: 免刷儿童只占队列人数，左宽道负责特殊游客和失败复核。
    def pos(col, row=0):
        return gxy(360, 2840, col, row)

    def split(node, yes, no):
        connect(m, node, yes, "Next Label Yes")
        connect(m, node, no, "Next Label No")

    lb_sh = create_label(m, "To_Gate_Choice", pos(0))
    st_sh = create_station(m, "Visitor Gate Area", "Sta_Shed_Split", pos(1))
    child = create_decide(m, "Child Without Scan", "Attr_VisitorType == 4", pos(2.1))
    child_exit = create_goto(m, "To_Sub2_Exit_MR", pos(3.2, -1))
    wide = create_decide(m, "Needs Wide Gate", "(Attr_VisitorType == 2) || (Attr_VisitorType == 3)", pos(3.2))
    to_left = create_route(m, "Walk to Wide Gate", "Sta_Left_Wide", "0.5", "Seconds", pos(4.3, 1.2))
    roll = create_assign(m, "Draw Gate Choices", [
        ("attr", "Attr_ScanFail", f"(Attr_VisitorType == 1)*{fail_disc}"),
        ("attr", "Attr_Choice", "UNIF(0,1,8)"),
    ], pos(4.3))
    share = create_decide(m, "Use Shared Gate", f"{shared_room} && ({mid} >= 2) && ({right} >= 2)", pos(5.45))
    reserve = create_assign(m, "Reserve Shared Place", [
        ("var", "Var_InTransit", "Var_InTransit + 1"),
    ], pos(6.6, 1.25))
    to_shared = create_route(m, "Walk to Shared Gate", "Sta_Tidal_Gate", "TRIA(10,15,22,8)", "Seconds", pos(7.8, 1.25))
    choose = create_decide(m, "Choose Middle Gate",
        f"({mid} < {right}) || (({mid} == {right}) && (Attr_Choice < Ctrl_MidTie)) || "
        f"(({mid} < 3) && (Attr_Choice < Ctrl_MidLonger))", pos(6.6))
    middle = create_process(m, "Mid ID Turnstile", "Res_Gate_Mid", scan_time(expr_mid_ok), "Seconds", pos(7.8, -0.5))
    right_gate = create_process(m, "Right ID Turnstile", "Res_Gate_Right", scan_time(expr_right_ok), "Seconds", pos(7.8, 0.5))
    reject = create_decide(m, "Invalid Entry", "Attr_VisitorType >= 5", pos(9))
    count = create_assign(m, "Count Invalid Entries", [
        ("var", "Var_Vis_Rejected", "Var_Vis_Rejected + 1"),
    ], pos(9, -1))
    campus = create_decide(m, "Campus Redirect", "UNIF(0,1,10) < Ctrl_RedirectShare", pos(10.3, -1))
    redirect = create_route(m, "Walk to Campus Gates", "Sta_Campus_Entry", "TRIA(20,30,40,8)", "Seconds", pos(11.55, -1.2))
    leave = create_dispose(m, "Unbooked Exit", pos(11.55, -0.55))
    failed = create_decide(m, "Scan Failed", "Attr_ScanFail == 1", pos(10.3))
    retry = create_route(m, "Retry at Wide Gate", "Sta_Left_Wide", "2.5", "Seconds", pos(10.3, 1.25))
    passed = create_goto(m, "To_Sub2_Exit_MR", pos(11.55))
    connect(m, lb_sh, st_sh)
    connect(m, st_sh, child, "Next")
    split(child, child_exit, wide)
    split(wide, to_left, roll)
    connect(m, roll, share)
    split(share, reserve, choose)
    connect(m, reserve, to_shared)
    split(choose, middle, right_gate)
    connect(m, middle, reject)
    connect(m, right_gate, reject)
    split(reject, count, failed)
    connect(m, count, campus)
    split(campus, redirect, leave)
    split(failed, retry, passed)

    # ROW 3 (Y = 4320..5820): 3A Left Wide Gate + 3B South Arch Campus & Priority Tidal (0 交叉, 上沿留足呼吸感!)
    X3L, Y3L = 360, 5040
    st_lw = create_station(m, "Arrive Left Wide", "Sta_Left_Wide", gxy(X3L, Y3L, 0, 0))
    proc_lw = create_process(m, "Left Wide Gate", "Res_Gate_Left", f"(Attr_VisitorType == 3) * ({expr_left_man}) + (Attr_VisitorType <> 3) * ({expr_left_card})", "Seconds", gxy(X3L, Y3L, 1.25, 0))
    gt_el = create_goto(m, "To_Sub2_Exit_Left", gxy(X3L, Y3L, 2.5, 0))
    connect(m, st_lw, proc_lw, "Next", "Label"); connect(m, proc_lw, gt_el)

    # 误排师生从师生入口开始按步行者计算师生等待。
    X3R, Y3R = 4150, 4880
    st_ce = create_station(m, "Redirect Campus", "Sta_Campus_Entry", gxy(X3R, Y3R, 0, -0.42))
    cr_cw = m.Modules.Create("BasicProcess", "Create", *gxy(X3R, Y3R, 0, 0.22))
    cr_cw.SetData("Name", "Campus Walk"); cr_cw.SetData("Entity Type", "Campus User")
    cr_cw.SetData("Interarrival Type", "Random (Expo)"); cr_cw.SetData("Value", str(walk_mean_min))
    cr_cw.SetData("Units", "Minutes"); cr_cw.SetData("Batch Size", walk_disc)
    asg_cw = create_assign(m, "Register Pedestrian", [("attr", "Attr_ArriveTime", "TNOW"), ("attr", "Attr_EntityKind", "2"), ("attr", "Attr_IsBike", "0"), ("attr", "Attr_CampusSec", expr_campus), ("attr", "Attr_Prio", "1"), ("pic", "Picture.WG_Walk")], gxy(X3R, Y3R, 1.25, -0.1))

    cr_cb = m.Modules.Create("BasicProcess", "Create", *gxy(X3R, Y3R, 0, 0.92))
    cr_cb.SetData("Name", "Campus Bike"); cr_cb.SetData("Entity Type", "Campus User")
    cr_cb.SetData("Interarrival Type", "Random (Expo)"); cr_cb.SetData("Value", str(bike_mean_min))
    cr_cb.SetData("Units", "Minutes"); cr_cb.SetData("Batch Size", bike_disc)
    asg_cb = create_assign(m, "Register Cyclist", [("attr", "Attr_ArriveTime", "TNOW"), ("attr", "Attr_EntityKind", "2"), ("attr", "Attr_IsBike", "1"), ("attr", "Attr_CampusSec", expr_campus), ("attr", "Attr_Prio", "1"), ("pic", "Picture.WG_Bike")], gxy(X3R, Y3R, 1.25, 0.72))

    dec_cg = create_decide(
        m, "Choose Campus Gate",
        "(NR(Res_Campus_Fixed) == 0) || (NQ(Campus Fixed Turnstile.Queue) <= NQ(Tidal Shared Turnstile.Queue)) || ((Var_TidalOpen == 1) && (NQ(Campus Fixed Turnstile.Queue) <= 1))",
        gxy(X3R, Y3R, 2.55, 0.22),
    )
    proc_cf = create_process(m, "Campus Fixed Turnstile", "Res_Campus_Fixed", "Attr_CampusSec", "Seconds", gxy(X3R, Y3R, 3.85, -0.25))
    gt_ecf = create_goto(m, "To_Sub2_Exit_CampFix", gxy(X3R, Y3R, 5.45, -0.25))

    st_td = create_station(m, "Arrive Tidal Gate", "Sta_Tidal_Gate", gxy(X3R, Y3R, 1.25, 1.42))
    asg_td = create_assign(m, "Join Shared Gate", [("attr", "Attr_Prio", "2"), ("attr", "Attr_EntityKind", "1"), ("var", "Var_InTransit", "Var_InTransit - 1"), ("var", "Var_Vis_UsedTidal", "Var_Vis_UsedTidal + 1")], gxy(X3R, Y3R, 2.55, 1.42))
    proc_ct = create_process(
        m, "Tidal Shared Turnstile", "Res_Campus_Tidal",
        f"(Attr_EntityKind == 2)*Attr_CampusSec + (Attr_EntityKind == 1)*({scan_time(expr_right_ok)})",
        "Seconds", gxy(X3R, Y3R, 3.85, 0.95),
    )
    gt_etd = create_goto(m, "To_Sub2_Exit_Tidal", gxy(X3R, Y3R, 6.1, 0.65))

    connect(m, st_ce, asg_cw, "Next", "Label")
    connect(m, cr_cw, asg_cw); connect(m, asg_cw, dec_cg)
    connect(m, cr_cb, asg_cb); connect(m, asg_cb, dec_cg)
    connect(m, dec_cg, proc_cf, "Next Label Yes", "Label"); connect(m, proc_cf, gt_ecf)
    connect(m, dec_cg, proc_ct, "Next Label No", "Label")
    connect(m, st_td, asg_td, "Next", "Label"); connect(m, asg_td, proc_ct)
    review = create_decide(m, "Visitor Needs Review",
        "(Attr_EntityKind == 1) && ((Attr_VisitorType >= 5) || (Attr_ScanFail == 1))",
        gxy(X3R, Y3R, 4.95, 0.95))
    back = create_goto(m, "To_Review", gxy(X3R, Y3R, 6.1, 1.31))
    review_in = create_label(m, "To_Review", pos(9, 1.25))
    connect(m, proc_ct, review)
    split(review, back, gt_etd)
    connect(m, review_in, reject)

    # ROW 4B (Top-Level, 确保皮卡丘队列 100% 实时绑定至顶层 2D 舞台动画!): Isolated North Photo Queue
    X4P, Y4P = 8850, 6460
    cr_ph = m.Modules.Create("BasicProcess", "Create", *gxy(X4P, Y4P, 0, 0))
    cr_ph.SetData("Name", "North Photo Arrivals"); cr_ph.SetData("Entity Type", "Photo Visitor")
    cr_ph.SetData("Interarrival Type", "Expression"); cr_ph.SetData("Expression", "EXPO(8.0, 9)")
    cr_ph.SetData("Units", "Seconds"); cr_ph.SetData("Batch Size", "1"); cr_ph.SetData("First Creation", "0.0")
    proc_ph = create_process(m, "North Photo Queue", "Res_Photo_Spot", expr_photo, "Seconds", gxy(X4P, Y4P, 1.15, 0))
    dp_ph = create_dispose(m, "Photo Done", gxy(X4P, Y4P, 2.3, 0))
    connect(m, cr_ph, proc_ph); connect(m, proc_ph, dp_ph)

    # =========================================================================
    # 4. 雅致低饱和建筑总平图 2D 舞台 + 极简高对比 KPI 大屏 + 5 热键视图
    # =========================================================================
    if add_animation:
        try:
            # 4a. 顶层轻盈分区框 + 底部 3 个子模型清晰用途注释 + 4B 皮卡丘拍照流
            draw_light_zone(m, 140, 160, 11850, 1580, rgb(67, 56, 202), "1 · VISITOR ARRIVALS  /  SINGLE FIFO LINE  /  WAIT AT QUEUE HEAD")
            draw_light_zone(m, 140, 1740, 11850, 4120, rgb(29, 78, 216), "2 · GATE CHOICE  /  ID CHECK  /  REJECTION OR RETRY")
            draw_light_zone(m, 140, 4280, 3820, 5820, rgb(21, 128, 61), "3A · LEFT WIDE GATE")
            draw_light_zone(m, 3960, 4280, 11850, 5820, rgb(109, 40, 217), "3B · SOUTH ARCH CAMPUS & NON-PREEMPTIVE PRIORITY TIDAL GATE")
            draw_light_zone(m, 140, 5960, 8480, 7040, rgb(71, 85, 105), "4A · DOUBLE-CLICKABLE SUPPORTING SUBMODELS")
            draw_light_zone(m, 8620, 5960, 11850, 7040, rgb(2, 132, 199), "4B · NORTH PHOTO QUEUE (PIKACHU)")

            draw_text(m, 520, 6770, "Overflow beyond 45 in line", size=64, bold=False, color=rgb(71, 85, 105))
            draw_text(m, 3300, 6770, "4-track exits & Visitor/Campus KPIs", size=64, bold=False, color=rgb(71, 85, 105))
            draw_text(m, 6080, 6770, "Shared access controller", size=64, bold=False, color=rgb(71, 85, 105))

            # 4b. 顶部雅致清华紫细栏主标题 + 金边场景徽章 + 5 热键提示
            draw_box(m, 10, -3610, 10810, -3250, rgb(88, 28, 135), rgb(74, 4, 78), lw=2)
            draw_text(m, 120, -3450, "TSINGHUA UNIVERSITY WEST GATE · SIMULATION", size=92, bold=True, color=rgb(255, 255, 255))
            draw_text(m, 120, -3300, "Hotkeys:  [1] 2D Stage   |   [2] KPI Dashboard   |   [3] Combined   |   [4] Flowchart   |   [5] Core Gates Zoom", size=50, bold=False, color=rgb(233, 213, 255))
            draw_box(m, 7720, -3560, 10710, -3300, rgb(59, 7, 100), rgb(250, 204, 21), lw=2)
            draw_text(m, 7920, -3378, scenario_badge, size=82, bold=True, color=rgb(253, 224, 71))

            # =================================================================
            # 4c. 左半区: 雅致低饱和建筑总平图 2D 舞台 (X = 10..5640, Y = -3180..-180)
            # 无抢眼红绿灯、低饱和暖石+鼠尾草绿+浅灰建筑线、清华路并行双道对齐!
            # =================================================================
            draw_box(m, 10, -3180, 5640, -180, rgb(247, 245, 240), rgb(148, 163, 184), lw=2)

            # 底部中关村北大街 (柔和深灰沥青 + 雅致白虚线)
            draw_box(m, 25, -385, 5625, -195, rgb(100, 116, 139), rgb(71, 85, 105), lw=1)
            for dx in range(120, 5520, 320):
                draw_line(m, dx, -290, dx + 150, -290, rgb(226, 232, 240), lw=2)
            draw_box(m, 1740, -342, 3860, -234, rgb(100, 116, 139), rgb(100, 116, 139), lw=1)
            draw_text(m, 1820, -264, "ZHONGGUANCUN NORTH ST.  (WEST · OUTSIDE)", size=48, bold=True, color=rgb(248, 250, 252))

            # 上排校内: 淡鼠尾草北绿地 | 清华路双并行主干道 | 蓝棚出闸(左直行+右S弯)
            draw_box(m, 25, -3165, 1690, -2140, rgb(237, 245, 239), rgb(187, 218, 198), lw=1)
            draw_text(m, 155, -2215, "NORTH LAWN · INSIDE CAMPUS", size=46, bold=True, color=rgb(74, 124, 89))
            # 柔和叠影树冠 (低饱和双层树影, 不再是突兀纯绿圆球!)
            for tx, ty, sz in [(200, -3040, 220), (760, -3050, 200), (1280, -3010, 210), (460, -2680, 230), (1080, -2620, 195)]:
                draw_ellipse(m, tx + 18, ty + 18, tx + sz + 18, ty + sz + 18, rgb(209, 231, 215), rgb(209, 231, 215), lw=1)
                draw_ellipse(m, tx, ty, tx + sz, ty + sz, rgb(167, 215, 180), rgb(116, 178, 135), lw=1)

            # 清华路主干道 (左道对齐固定师生道 X=2842, 右道对齐潮汐道 X=3360, 中间清晰虚线分道!)
            draw_box(m, 1730, -3165, 3640, -2140, rgb(235, 238, 242), rgb(186, 196, 209), lw=1)
            for dy in range(-3080, -2200, 200):
                draw_line(m, 3100, dy, 3100, dy + 95, rgb(255, 255, 255), lw=2)
            draw_text(m, 1810, -2965, "TSINGHUA ROAD ^", size=54, bold=True, color=rgb(71, 85, 105))
            draw_text(m, 1810, -2855, "Dual Parallel Entry Lanes", size=40, bold=False, color=rgb(100, 116, 139))
            draw_text(m, 2660, -2200, "Fix Lane ^", size=36, bold=True, color=rgb(109, 40, 217))
            draw_text(m, 3190, -2200, "Shared Lane ^", size=36, bold=True, color=rgb(180, 83, 9))

            # 蓝棚出闸通道 (左直行 + 右 S 形铁马弯道)
            draw_box(m, 3680, -3165, 5625, -2140, rgb(244, 246, 249), rgb(186, 196, 209), lw=1)
            draw_text(m, 3860, -3060, "POST-GATE VISITOR EXIT (EAST · INSIDE)", size=44, bold=True, color=rgb(71, 85, 105))
            draw_box(m, 3705, -2995, 4325, -2155, rgb(240, 250, 244), rgb(134, 207, 162), lw=2)
            for dy in range(-2920, -2200, 190):
                draw_line(m, 4015, dy, 4015, dy + 90, rgb(187, 232, 204), lw=2)
            draw_text(m, 3775, -2710, "STRAIGHT ^", size=44, bold=True, color=rgb(21, 128, 61))
            draw_text(m, 3765, -2610, "(Panda / Wide)", size=36, bold=False, color=rgb(22, 163, 74))

            draw_box(m, 4355, -2995, 5605, -2155, rgb(253, 250, 241), rgb(186, 196, 209), lw=1)
            draw_text(m, 4520, -2925, "SERPENTINE EXIT (ID) ^", size=42, bold=True, color=rgb(71, 85, 105))
            draw_line(m, 4370, -2888, 4370, -2165, rgb(100, 116, 139), lw=2)
            draw_line(m, 5590, -2888, 5590, -2165, rgb(100, 116, 139), lw=2)
            for by in (-2760, -2490, -2240):
                draw_line(m, 4370, by, 5260, by, rgb(100, 116, 139), lw=2)
            for by in (-2625, -2365):
                draw_line(m, 5590, by, 4700, by, rgb(100, 116, 139), lw=2)

            # 中排连贯西门建筑带 (细顶彩条 + 低饱和建筑底色, 告别厚黑标题框 & 告别大红绿灯!)
            # 1. 北门洞 (统一出校)
            draw_box(m, 25, -2090, 1085, -1150, rgb(250, 251, 252), rgb(203, 213, 225), lw=1)
            draw_box(m, 25, -2090, 1085, -2045, rgb(148, 163, 184), rgb(148, 163, 184), lw=1)
            draw_text(m, 75, -1945, "1. NORTH ARCH · EXIT", size=44, bold=True, color=rgb(71, 85, 105))
            draw_box(m, 90, -1870, 1020, -1205, rgb(255, 255, 255), rgb(203, 213, 225), lw=1)
            draw_box(m, 90, -1255, 1020, -1205, rgb(253, 224, 71), rgb(234, 179, 8), lw=1)
            draw_text(m, 235, -1580, "EXIT TENT", size=58, bold=True, color=rgb(100, 116, 139))
            draw_text(m, 185, -1445, "v Unified Out v", size=44, bold=False, color=rgb(148, 163, 184))

            # 2. 中门洞 (清华西门正立面地标 + 打卡区)
            draw_box(m, 1120, -2090, 2520, -1150, rgb(253, 251, 245), rgb(214, 198, 168), lw=2)
            draw_box(m, 1120, -2090, 2520, -2045, rgb(161, 112, 58), rgb(161, 112, 58), lw=1)
            draw_text(m, 1185, -1945, "2. CENTER ARCH · WEST GATE", size=46, bold=True, color=rgb(120, 72, 24))
            draw_box(m, 1405, -1890, 2235, -1405, rgb(255, 254, 250), rgb(214, 198, 168), lw=1)
            emblem_src = os.path.join(MODEL_DIR, "assets", "icons_bmp_arena", "icon_tsinghua_westgate.bmp")
            if os.path.exists(emblem_src):
                im = Image.open(emblem_src).convert("RGB").resize((180, 180), Image.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, "BMP")
                m.ActiveView.Selection.DeselectAll()
                m.ActiveView.ZoomRegion(1000, -2150, 2600, -1100)
                for _attempt in range(3):
                    try:
                        win32clipboard.OpenClipboard()
                        win32clipboard.EmptyClipboard()
                        win32clipboard.SetClipboardData(win32clipboard.CF_DIB, buf.getvalue()[14:])
                        win32clipboard.CloseClipboard()
                        break
                    except Exception:
                        time.sleep(0.25)
                time.sleep(0.35)
                m.ActiveView.Paste(1560, -1880)
                sel = m.ActiveView.Selection
                if sel.Count >= 1:
                    pic_sh = sel.Item(1)
                    pic_sh.Resize(5, 2080 - pic_sh.Right, -1420 - pic_sh.Bottom)
                    sel.DeselectAll()
            draw_box(m, 1190, -1380, 2450, -1185, rgb(240, 249, 255), rgb(147, 197, 253), lw=1)
            draw_text(m, 1435, -1250, "P  ·  PHOTO CHECK-IN SPOT", size=48, bold=True, color=rgb(2, 132, 199))

            # 3. 南门洞 (淡丁香紫建筑底色 + 简洁闸机门柱, 彻底去掉刺眼大红绿灯!)
            draw_box(m, 2560, -2090, 3640, -1150, rgb(248, 245, 252), rgb(196, 181, 253), lw=2)
            draw_box(m, 2560, -2090, 3640, -2045, rgb(126, 34, 206), rgb(126, 34, 206), lw=1)
            draw_text(m, 2610, -1945, "3. SOUTH ARCH · CAMPUS", size=44, bold=True, color=rgb(88, 28, 135))
            # 固定师生道 (左列)
            draw_box(m, 2595, -1890, 3090, -1180, rgb(255, 255, 255), rgb(196, 181, 253), lw=1)
            draw_box(m, 2700, -1855, 2985, -1815, rgb(126, 34, 206), rgb(107, 33, 168), lw=1)
            q_cf = m.Queues.Create(2842, -1660, 2842, -1290, 1)
            q_cf.Identifier = "Campus Fixed Turnstile.Queue"
            draw_text(m, 2655, -1210, "Dedicated", size=40, bold=True, color=rgb(107, 33, 168))
            # 潮汐共享道 (右列)
            draw_box(m, 3115, -1890, 3605, -1180, rgb(255, 251, 245), rgb(251, 191, 36), lw=1)
            draw_box(m, 3215, -1855, 3505, -1815, rgb(217, 119, 6), rgb(180, 83, 9), lw=1)
            q_ct = m.Queues.Create(3360, -1660, 3360, -1290, 1)
            q_ct.Identifier = "Tidal Shared Turnstile.Queue"
            draw_text(m, 3150, -1210, "Shared Gate", size=40, bold=True, color=rgb(180, 83, 9))

            # 4. 南侧蓝棚 (低饱和雾霾蓝建筑棚顶 + 简洁 3 闸机通道, 彻底去掉刺眼大红绿灯!)
            draw_box(m, 3680, -2090, 5625, -1150, rgb(239, 246, 255), rgb(147, 197, 253), lw=2)
            draw_box(m, 3680, -2090, 5625, -2045, rgb(37, 99, 235), rgb(37, 99, 235), lw=1)
            draw_text(m, 3760, -1945, "4. SOUTH BLUE SHED · 3 VISITOR GATES", size=46, bold=True, color=rgb(30, 64, 175))
            vgate_specs = [
                (3705, 4325, rgb(243, 252, 246), rgb(134, 207, 162), rgb(22, 163, 74),  "Left Wide", "(Assisted)", "Left Wide Gate.Queue",     rgb(21, 128, 61)),
                (4355, 4970, rgb(255, 255, 255), rgb(147, 197, 253), rgb(37, 99, 235),  "Mid ID",    "(ID check)", "Mid ID Turnstile.Queue",   rgb(29, 78, 216)),
                (5000, 5605, rgb(250, 252, 255), rgb(191, 219, 254), rgb(96, 165, 250), "Right ID",  "(ID check)",    "Right ID Turnstile.Queue", rgb(59, 130, 246)),
            ]
            for gx1, gx2, gfill, gline, gbar, glbl1, glbl2, gqname, gtxtc in vgate_specs:
                draw_box(m, gx1, -1890, gx2, -1180, gfill, gline, lw=1)
                cx = (gx1 + gx2) // 2
                draw_box(m, cx - 150, -1855, cx + 150, -1815, gbar, gbar, lw=1)
                qq_a = m.Queues.Create(cx, -1660, cx, -1330, 1)
                qq_a.Identifier = gqname
                draw_text(m, gx1 + 68, -1255, glbl1, size=42, bold=True, color=gtxtc)
                draw_text(m, gx1 + 58, -1196, glbl2, size=34, bold=False, color=gtxtc)

            # 门柱上的短条表示当下忙闲，右侧仪表盘单列累计利用率。
            for x, res in [(2842, "Campus_Fixed"), (3360, "Campus_Tidal"),
                           (4015, "Gate_Left"), (4662, "Gate_Mid"), (5302, "Gate_Right")]:
                m.StatusLevels.Create(x-150, -1810, x+150, -1730, f"NR(Res_{res})", 0, 2, 0, 1,
                                      rgb(226, 232, 240), rgb(203, 213, 225), rgb(37, 99, 235))
            # 下排门外广场 (柔和细线分区, 零刺眼红绿灯!)
            # 下左: 北侧拍照打卡区 (皮卡丘排队打卡!)
            draw_box(m, 25, -1105, 2520, -415, rgb(245, 250, 254), rgb(186, 220, 245), lw=1)
            draw_box(m, 25, -1105, 2520, -1068, rgb(56, 189, 248), rgb(56, 189, 248), lw=1)
            draw_text(m, 75, -985, "NORTH PHOTO QUEUE -> CENTER ARCH (P)", size=44, bold=True, color=rgb(3, 105, 161))
            draw_box(m, 65, -935, 1480, -455, rgb(255, 255, 255), rgb(186, 220, 245), lw=1)
            draw_text(m, 95, -880, "<- TAIL (North)    Pikachu Photo Queue ->   HEAD ->", size=34, bold=False, color=rgb(71, 85, 105))
            q_photo = m.Queues.Create(1425, -670, 120, -670, 1)
            q_photo.Identifier = "North Photo Queue.Queue"
            draw_text(m, 105, -478, "Measured Stay: WEIB(7.99, 3.81)s | Isolated Stream 9", size=34, bold=False, color=rgb(100, 116, 139))
            draw_ellipse(m, 1550, -905, 2090, -525, rgb(224, 242, 254), rgb(125, 211, 252), lw=1)
            draw_ellipse(m, 1650, -840, 1990, -590, rgb(240, 249, 255), rgb(56, 189, 248), lw=1)
            draw_text(m, 1780, -700, "P", size=82, bold=True, color=rgb(2, 132, 199))
            draw_text(m, 1705, -622, "PHOTO SPOT", size=32, bold=True, color=rgb(3, 105, 161))
            draw_text(m, 2155, -720, "^ Face Gate", size=36, bold=False, color=rgb(100, 116, 139))

            # 下中: 师生直行入口 + 清晰角色图例
            draw_box(m, 2560, -1105, 3640, -415, rgb(250, 248, 253), rgb(216, 180, 254), lw=1)
            draw_box(m, 2560, -1105, 3640, -1068, rgb(147, 51, 234), rgb(147, 51, 234), lw=1)
            draw_text(m, 2625, -985, "CAMPUS DIRECT ENTRY ^", size=44, bold=True, color=rgb(107, 33, 168))
            draw_box(m, 2595, -935, 3605, -735, rgb(255, 255, 255), rgb(216, 180, 254), lw=1)
            draw_text(m, 2675, -855, "^ Walk & Bike Direct ^", size=42, bold=True, color=rgb(107, 33, 168))
            draw_text(m, 2690, -775, "(To South Arch Gates)", size=36, bold=False, color=rgb(148, 163, 184))
            draw_box(m, 2595, -705, 3605, -435, rgb(255, 255, 255), rgb(203, 213, 225), lw=1)
            draw_text(m, 2630, -640, "Blue Pack = Normal | Purple = Campus", size=34, bold=False, color=rgb(51, 65, 85))
            draw_text(m, 2630, -555, "Panda = Stroller/Luggage (Left Wide)", size=34, bold=True, color=rgb(21, 128, 61))
            draw_text(m, 2630, -470, "Yellow = Redirect / Photo", size=34, bold=True, color=rgb(180, 83, 9))

            # 实体动画只呈现前段，另显示实际总人数。
            draw_box(m, 3680, -1105, 4335, -415, rgb(255, 252, 245), rgb(253, 211, 130), lw=1)
            draw_box(m, 3680, -1105, 4335, -1068, rgb(217, 119, 6), rgb(217, 119, 6), lw=1)
            draw_text(m, 3725, -985, "LIVE LINE SIZE", size=40, bold=True, color=rgb(180, 83, 9))
            draw_box(m, 3705, -935, 4310, -435, rgb(255, 255, 255), rgb(253, 211, 130), lw=1)
            m.StatusVariables.Create(3730, -905, 4280, -670, sidewalk, "###0", False,
                                     rgb(253, 211, 130), rgb(255, 255, 255), rgb(180, 83, 9), "Arial")
            m.StatusLevels.Create(3730, -630, 4280, -545, sidewalk, 0, 2, 0, 400,
                                  rgb(254, 243, 199), rgb(253, 211, 130), rgb(217, 119, 6))
            draw_box(m, 3725, -510, 4290, -445, rgb(254, 243, 199), rgb(245, 158, 11), lw=1)
            draw_text(m, 3755, -464, "People waiting", size=34, bold=True, color=rgb(180, 83, 9))

            # 下右右: 南侧人行道一字直排队列
            draw_box(m, 4365, -1105, 5625, -415, rgb(248, 250, 254), rgb(147, 197, 253), lw=1)
            draw_box(m, 4365, -1105, 5625, -1068, rgb(37, 99, 235), rgb(37, 99, 235), lw=1)
            draw_text(m, 4415, -985, "SOUTH SIDEWALK · STRAIGHT QUEUE", size=40, bold=True, color=rgb(30, 64, 175))
            draw_box(m, 4395, -935, 5595, -545, rgb(255, 255, 255), rgb(147, 197, 253), lw=1)
            draw_text(m, 4430, -880, "<- HEAD                         TAIL ->", size=36, bold=True, color=rgb(37, 99, 235))
            q_snake = m.Queues.Create(4515, -670, 5545, -670, 1)
            q_snake.Identifier = "South Snake Queue.Queue"
            draw_text(m, 4445, -468, "Front section shown  |  Total at left", size=34, bold=False, color=rgb(71, 85, 105))

            # 7 条精准对齐动画路径 (4 出闸含清华路并行双道 + 3 跨区步行转场!)
            st_coords = {
                "Sta_CampFix_Exit": (2842, -2170),
                "Sta_CampFix_Top":  (2842, -3110),
                "Sta_Tidal_Exit":   (3360, -2170),
                "Sta_Tidal_Top":    (3360, -3110),
                "Sta_Left_Exit":    (4015, -2175),
                "Sta_Left_Top":     (4015, -2945),
                "Sta_MR_Exit":      (5425, -2175),
                "Sta_MR_Top":       (5425, -2825),
                "Sta_Shed_Split":   (4660, -1180),
                "Sta_Tidal_Gate":   (3360, -1210),
                "Sta_Left_Wide":    (4015, -1210),
                "Sta_Campus_Entry": (2842, -1045),
            }
            st_objs = {}
            for sname, (sx, sy) in st_coords.items():
                so = m.Stations.Create(sx, sy)
                so.Identifier = sname
                st_objs[sname] = so
            # 1) 清华路左车道 (固定师生道直出)
            style_shape(m, m.Routes.Create(st_objs["Sta_CampFix_Exit"], st_objs["Sta_CampFix_Top"], False, False).shape, line_col=rgb(126, 34, 206), lw=2)
            # 2) 清华路右车道 (潮汐共享道直出)
            style_shape(m, m.Routes.Create(st_objs["Sta_Tidal_Exit"], st_objs["Sta_Tidal_Top"], False, False).shape, line_col=rgb(217, 119, 6), lw=2)
            # 3) 翡翠绿无障碍直行道 (推车熊猫)
            style_shape(m, m.Routes.Create(st_objs["Sta_Left_Exit"], st_objs["Sta_Left_Top"], False, False).shape, line_col=rgb(22, 163, 74), lw=2)
            # 4) 中/右刷证道 10 顶点交错铁马 S 形弯道
            serp_xs = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_I4, [5425, 4535, 4535, 5425, 5425, 4535, 4535, 5425])
            serp_ys = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_I4, [-2302, -2302, -2428, -2428, -2558, -2558, -2692, -2692])
            style_shape(m, m.Routes.Create(st_objs["Sta_MR_Exit"], st_objs["Sta_MR_Top"], False, False, serp_xs, serp_ys).shape, line_col=rgb(59, 130, 246), lw=2)
            # 5-7) 跨区转场步行路径
            style_shape(m, m.Routes.Create(st_objs["Sta_Shed_Split"], st_objs["Sta_Tidal_Gate"], False, False).shape, line_col=rgb(234, 88, 12), lw=2)
            style_shape(m, m.Routes.Create(st_objs["Sta_Shed_Split"], st_objs["Sta_Left_Wide"], False, False).shape, line_col=rgb(22, 163, 74), lw=2)
            style_shape(m, m.Routes.Create(st_objs["Sta_Shed_Split"], st_objs["Sta_Campus_Entry"], False, False).shape, line_col=rgb(147, 51, 234), lw=2)

            # =================================================================
            # 4d. 右半区: 极简高对比核心 KPI 决策大屏 ([2], X = 5740..10810, Y = -3180..-180)
            # 3 秒直击帕累托核心: 状态栏 -> 4 大核心 KPI 卡 -> 2 张大精品图 -> 轻量底栏!
            # =================================================================
            draw_box(m, 5740, -3180, 10810, -180, rgb(248, 250, 252), rgb(148, 163, 184), lw=2)
            draw_box(m, 5740, -3180, 10810, -3015, rgb(30, 41, 59), rgb(30, 41, 59), lw=1)
            draw_text(m, 5860, -3062, "WEST GATE  /  QUEUES AND ACCESS", size=58, bold=True, color=rgb(255, 255, 255))

            # 第 1 行: 精简状态栏 (时钟 | 潮汐开关 | 当前队长 — 仅此一处!)
            clk = m.StatusClocks.Create(5840, -2955, 7220, -2580, True, True, 60, 13, 2, 32, rgb(30, 58, 138), rgb(30, 58, 138), rgb(253, 224, 71))
            clk.UseTitle = True; clk.TitleText = "Clock (13:02:32 - 14:30)"

            lv_tidal = m.StatusLevels.Create(7340, -2955, 8920, -2580, "Var_TidalOpen", 0, 2, 0, 1, rgb(226, 232, 240), rgb(148, 163, 184), rgb(234, 88, 12))
            lv_tidal.UseTitle = True; lv_tidal.TitleText = "Visitor Sharing (OFF / ON)"

            sv_q = m.StatusVariables.Create(9040, -2955, 10710, -2580, "Var_Upstream_Q + NQ(South Snake Queue.Queue)", "###0", False, rgb(220, 38, 38), rgb(255, 255, 255), rgb(220, 38, 38), "Arial")
            sv_q.UseTitle = True; sv_q.TitleText = "Live Sidewalk Queue (People)"

            # 第 2 行: C 位 4 大帕累托核心决策 KPI 卡 (超大号高对比, 首次把师生等待 & >30s 风险放上 C 位!)
            draw_text(m, 5840, -2495, "CUMULATIVE AVERAGES  /  WAIT EXCLUDES SERVICE", size=44, bold=True, color=rgb(71, 85, 105))
            hero_cards = [
                (5840, 7000, "TAVG(Tally_Vis_TotalWait)",          "##0.00", "Sidewalk Wait (min)", rgb(29, 78, 216)),
                (7080, 8240, "TAVG(Tally_Stroller_Wait)",          "##0.00", "Stroller Wait (min)", rgb(21, 128, 61)),
                (8320, 9480, "TAVG(Tally_Campus_WaitSec)",         "##0.0",  "Campus Wait (sec)",  rgb(107, 33, 168)),
                (9560, 10710, "TAVG(Tally_Campus_Over30s) * 100",  "##0.0",  "Campus >30s (%)",    rgb(217, 119, 6)),
            ]
            for x1, x2, expr, fmt, title, col in hero_cards:
                draw_box(m, x1, -2455, x2, -2415, col, col, lw=1)
                sv = m.StatusVariables.Create(x1, -2415, x2, -1985, expr, fmt, False, rgb(203, 213, 225), rgb(255, 255, 255), col, "Arial")
                sv.UseTitle = True; sv.TitleText = title

            # 第 3 行: 仅 2 张精品大图 (彻底砍掉重复利用率折线图和重复队长条, 留白通透!)
            # 仅在共享政策下画出开启和关闭的真实阈值。
            plt1 = m.StatusPlots.Create(5840, -1895, 8540, -680, 90, True, True, 1, 0, rgb(255, 255, 255), rgb(148, 163, 184), rgb(248, 250, 252))
            plt1.UseTitle = True; plt1.TitlePercentHeight = 12
            plt1.TitleText = "Line size  /  Open (orange)  /  Close (green)"
            plt1.AddExpression("Var_Upstream_Q + NQ(South Snake Queue.Queue)", 0, 420, 240, False, rgb(29, 78, 216))
            plt1.AddExpression("Ctrl_TidalOpen * Ctrl_BorrowMode", 0, 420, 240, False, rgb(234, 88, 12))

            plt1.AddExpression("Ctrl_TidalClose * Ctrl_BorrowMode", 0, 420, 240, False, rgb(22, 163, 74))
            # 右大图: 5 台闸机利用率均衡对比条 (大间距、高可读性, 一眼看穿中忙右空!)
            draw_box(m, 8640, -1895, 10710, -680, rgb(255, 255, 255), rgb(148, 163, 184), lw=1)
            draw_box(m, 8640, -1895, 10710, -1745, rgb(51, 65, 85), rgb(51, 65, 85), lw=1)
            draw_text(m, 8740, -1792, "5-GATE UTILIZATION BALANCE (%)", size=48, bold=True, color=rgb(255, 255, 255))
            for by, blbl, bexpr, bcol in [
                (-1665, "Mid ID",     "DAVG(Res_Gate_Mid.Utilization) * 100",       rgb(29, 78, 216)),
                (-1465, "Right ID",   "DAVG(Res_Gate_Right.Utilization) * 100",     rgb(56, 189, 248)),
                (-1265, "Left Wide",  "DAVG(Res_Gate_Left.Utilization) * 100",      rgb(22, 163, 74)),
                (-1065, "Camp Fix",   "DAVG(Res_Campus_Fixed.Utilization) * 100",   rgb(126, 34, 206)),
                (-865,  "Shared", "DAVG(Res_Campus_Tidal.Utilization) * 100",   rgb(234, 88, 12)),
            ]:
                draw_text(m, 8700, by + 90, blbl, size=48, bold=True, color=rgb(51, 65, 85))
                m.StatusLevels.Create(9340, by, 10630, by + 110, bexpr, 0, 2, 0, 100, rgb(241, 245, 249), rgb(148, 163, 184), bcol)

            # 第 4 行: 轻量运营吞吐底栏 (不抢核心 KPI 风头)
            for x1, x2, expr, title, col in [
                (5840, 7000, "Var_Vis_Passed",    "Visitors Entered",   rgb(51, 65, 85)),
                (7080, 8240, "Var_Campus_Passed", "Campus Entered",     rgb(107, 33, 168)),
                (8320, 9480, "Var_Vis_Rejected",  "Diverted / Reject",  rgb(180, 83, 9)),
                (9560, 10710, "Var_Vis_UsedTidal", "Sent to Shared", rgb(234, 88, 12)),
            ]:
                sv = m.StatusVariables.Create(x1, -595, x2, -240, expr, "####0", False, rgb(203, 213, 225), rgb(255, 255, 255), col, "Arial")
                sv.UseTitle = True; sv.TitleText = title

            # 4e. 5 个快捷键 NamedViews (新增 [5] 核心闸机/潮汐 60%+ 大字特写!)
            m.NamedViews.Create("WestGate_2D_Stage",   "1", 0, -3650, 5670, -140)
            m.NamedViews.Create("KPI_Dashboard",       "2", 5710, -3650, 10850, -140)
            m.NamedViews.Create("Stage_and_Dashboard", "3", 0, -3650, 10850, -140)
            m.NamedViews.Create("Flowchart_Overview",  "4", 40, 100, 11960, 7120)
            m.NamedViews.Create("Core_Gates_Zoom",     "5", 120, 1720, 11880, 5860)
        except Exception as e:
            raise RuntimeError("Animation build failed") from e

    # 在 Process 配置和画面建立之后再声明只读控制变量，避免创建空白模板
    # 时 Arena 暂时计入未使用的默认资源和队列。所有控制保持原名可供 PAN 调用。
    for cname, cval in ctrl.items():
        create_var(m, cname, init_val=cval)

    # 刷新顶层及全部 3 个子模型的外观形状
    for target in (s1, s2, s3, m):
        target.Show()
        for idx in range(1, target.Modules.Count + 1):
            try:
                target.Modules.Item(idx).UpdateShapes()
            except Exception:
                pass
    m.Show()

    print(f"  Built model: TopModules={m.Modules.Count}, Submodels={m.Submodels.Count}, DemoLimitsExceeded={m.AreDemoLimitsExceeded}")
    if m.AreDemoLimitsExceeded:
        raise RuntimeError(f"Student Edition limits exceeded! Modules={m.Modules.Count}")

    try:
        m.ActiveView.ZoomRegion(0, -3650, 10850, -140)
    except Exception:
        m.ActiveView.ZoomAll()
    m.SaveAs(save_path)
    return m


def verify_model_on_disk(app, fp, leave_open=False):
    m2 = app.Models.Open(fp)
    m2.QuietMode = True
    m2.DisableReportDatabase = True
    m2.DisplayDefaultReport = 0
    m2.BatchMode = True
    m2.Go(1)
    st = m2.State
    if st != 12:
        err_p = fp.replace(".doe", ".err")
        msg = open(err_p, "r", encoding="latin1", errors="ignore").read()[:1200] if os.path.exists(err_p) else ""
        m2.End(); m2.Close()
        raise RuntimeError(f"{os.path.basename(fp)} failed verify: State={st}\n{msg}")
    sim = m2.SIMAN
    vis_w = sim.TallyAverage(sim.SymbolNumber("Tally_Vis_TotalWait"))
    st_w = sim.TallyAverage(sim.SymbolNumber("Tally_Stroller_Wait"))
    camp_w = sim.TallyAverage(sim.SymbolNumber("Tally_Campus_WaitSec"))
    mid_u = sim.DStatAverage(sim.SymbolNumber("Res_Gate_Mid.Utilization")) * 100.0
    right_u = sim.DStatAverage(sim.SymbolNumber("Res_Gate_Right.Utilization")) * 100.0
    tidal_u = sim.DStatAverage(sim.SymbolNumber("Res_Campus_Tidal.Utilization")) * 100.0
    print(
        f"  [PASS State=12] {os.path.basename(fp):28s} | VisWait={vis_w:4.2f}m | Stroller={st_w:4.2f}m | "
        f"CampWait={camp_w:4.1f}s | Mid={mid_u:4.1f}% | Right={right_u:4.1f}% | SharedGateUtil={tidal_u:4.1f}%"
    )
    m2.End()
    m2.BatchMode = False
    if m2.AreDemoLimitsExceeded:
        m2.Close()
        raise RuntimeError(f"{os.path.basename(fp)} exceeded Student Edition limits AFTER Run->End!")
    try:
        m2.ActiveView.ZoomRegion(0, -3650, 10850, -140)
    except Exception:
        m2.ActiveView.ZoomAll()
    m2.SaveAs(fp)
    if m2.AreDemoLimitsExceeded:
        raise RuntimeError("Student limit exceeded after saving")
    print(f"    -> Post-Save Check: TopModules={m2.Modules.Count}, DemoLimitsExceeded={m2.AreDemoLimitsExceeded}")
    if leave_open:
        m2.Activate()
    else:
        m2.Close()


def derive_combined_from_baseline(app, base_fp, opt_fp, overrides, badge, leave_open=False):
    shutil.copy2(base_fp, opt_fp)
    m = app.Models.Open(opt_fp)
    m.QuietMode = True
    m.DisableReportDatabase = True
    m.DisplayDefaultReport = 0
    scen_stem = os.path.splitext(os.path.basename(opt_fp))[0]
    vals = dict(overrides)
    updated = set()
    for i in range(1, m.Modules.Count + 1):
        md = m.Modules.Item(i)
        try:
            nm = md.Data("Name")
            if nm == "Out_Vis_Wait_Avg":
                md.SetData("DOutputFile", f"{scen_stem}_vis_wait.dat")
            elif nm == "Out_Campus_Wait_Avg":
                md.SetData("DOutputFile", f"{scen_stem}_campus_wait.dat")
            elif nm in vals:
                md.SetData("Initial Value(1)", str(vals[nm]))
                updated.add(nm)
        except Exception:
            pass
    if updated != set(vals):
        raise RuntimeError(f"Missing S4 controls: {set(vals) - updated}")
    # 覆盖更新右上角金边徽章
    draw_box(m, 7720, -3560, 10710, -3300, rgb(59, 7, 100), rgb(250, 204, 21), lw=2)
    draw_text(m, 7920, -3378, badge, size=82, bold=True, color=rgb(253, 224, 71))
    m.BatchMode = False
    try:
        m.ActiveView.ZoomRegion(0, -3650, 10850, -140)
    except Exception:
        m.ActiveView.ZoomAll()
    m.SaveAs(opt_fp)
    m.Close()
    verify_model_on_disk(app, opt_fp, leave_open=leave_open)


def main():
    t0 = time.time()
    app = win32com.client.gencache.EnsureDispatch("Arena.Application")
    app.Visible = True
    base_fp = os.path.join(MODEL_DIR, "WestGate_S0_Baseline.doe")
    opt_fp = os.path.join(MODEL_DIR, "WestGate_S4_Combined.doe")

    print("[1/2] Building & verifying WestGate_S0_Baseline.doe (BASELINE · S0) ...")
    m = build_master_model(
        app, base_fp,
        ctrl_overrides={},
        demand_scale=1.0, n_reps=1, add_animation=True,
        scenario_badge="BASELINE · S0",
    )
    m.BatchMode = False
    m.SaveAs(base_fp)
    m.Close()
    verify_model_on_disk(app, base_fp, leave_open=False)

    print("[2/2] Deriving & verifying WestGate_S4_Combined.doe (COMBINED · S4) ...")
    derive_combined_from_baseline(
        app, base_fp, opt_fp,
        overrides=COMBINED,
        badge="COMBINED · S4",
        leave_open=False,
    )
    print(f"Both official Arena models (Baseline + Combined S4) built & verified cleanly in {time.time() - t0:.1f}s!")


if __name__ == "__main__":
    main()
