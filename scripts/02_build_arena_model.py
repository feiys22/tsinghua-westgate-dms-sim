# -*- coding: utf-8 -*-
"""清华西门周末入校。双模型共用一套逻辑，参数切换提醒、引导与动态共享。"""

import argparse
import csv
import json
import os
import shutil
import time
from pathlib import Path

import win32com.client

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "processed_data")
MODEL_DIR = os.path.join(BASE_DIR, "arena_model")
os.makedirs(MODEL_DIR, exist_ok=True)

PARAMS = json.load(open(os.path.join(PROC_DIR, "arena_model_parameters.json"), "r", encoding="utf-8"))


CAL = PARAMS["calibration"]
PEAK_FACTOR = CAL["initial_factor"]
RECOVERY_FACTOR = CAL["recovery_factor"]
LATE_FACTOR = CAL["late_factor"]
REDIRECT_SHARE = PARAMS["redirect_share"]
REDIRECT_HIGH = PARAMS["redirect_share_high"]
SIDE_GATE_SEC = PARAMS["side_gate_walk_sec"]
WALK_MIN, WALK_MODE, WALK_MAX = PARAMS["campus_transfer_walk_sec"]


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
    if pic:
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
        "Ctrl_RedirectShare": REDIRECT_SHARE,
    }
    if ctrl_overrides:
        unknown = set(ctrl_overrides) - set(ctrl)
        if unknown:
            raise ValueError(f"Unknown controls: {unknown}")
        ctrl.update(ctrl_overrides)
    if not 0 <= ctrl["Ctrl_RedirectShare"] <= 1:
        raise ValueError("Ctrl_RedirectShare must be a probability")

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

    # 演示时嵌入本组的六套角色。批量计算不加载图片库。
    plb_chars = os.path.join(MODEL_DIR, "assets", "WestGate_Characters.plb")
    if add_animation:
        if not os.path.isfile(plb_chars):
            raise FileNotFoundError(plb_chars)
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
    create_entity(m, "Visitor", "Picture.WG_Normal" if add_animation else None)
    create_entity(m, "Campus User", "Picture.WG_Walk" if add_animation else None)
    create_entity(m, "Control Token", "Picture.WG_Normal" if add_animation else None)
    create_entity(m, "Photo Visitor", "Picture.WG_Photo" if add_animation else None)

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
    create_var(m, "Var_Vis_Redirected", init_val=0)
    create_var(m, "Var_Vis_UsedTidal", init_val=0)
    create_var(m, "Var_Vis_StrollerPass", init_val=0)
    create_var(m, "Var_Campus_Passed", init_val=0)
    create_var(m, "Var_Joined", init_val=0)

    for rname in [
        "Res_Gate_Mid", "Res_Gate_Right", "Res_Gate_Left",
        "Res_Campus_Fixed", "Res_Campus_Tidal", "Res_Photo_Spot",
    ]:
        create_res(m, rname, cap=1)

    visitor_picture = []
    if add_animation:
        pic_set = m.Modules.Create("BasicProcess", "Set", 2340, 12800)
        pic_set.SetData("Name", "Set_Visitor_Pics")
        pic_set.SetData("Type", "Entity Picture")
        for idx_p, pname in enumerate(("Normal", "Stroller", "Normal", "Normal", "Reject"), 1):
            pic_set.SetData(f"Picture Name({idx_p})", f"Picture.WG_{pname}")
        visitor_picture.append(("other", "Entity.Picture", "Set_Visitor_Pics(Attr_VisitorType)"))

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
            *visitor_picture,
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
        *visitor_picture,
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
    middle = create_process(m, "Mid ID Turnstile", "Res_Gate_Mid", scan_time(expr_mid_ok), "Seconds", pos(7.67, -0.5))
    right_gate = create_process(m, "Right ID Turnstile", "Res_Gate_Right", scan_time(expr_right_ok), "Seconds", pos(7.67, 0.5))
    mid_result = create_station(m, "Middle Check Result", "Sta_Middle_Check", (8080, 2520))
    right_result = create_station(m, "Right Check Result", "Sta_Right_Check", (8080, 3160))
    reject = create_decide(m, "Invalid Entry", "Attr_VisitorType >= 5", pos(9.11))
    # 选道已经结束。在游客口拒绝后只抽一次去向，计数与实际路径共用同一结果。
    count = create_assign(m, "Count Invalid Entries", [
        ("var", "Var_Vis_Rejected", "Var_Vis_Rejected + 1"),
        ("attr", "Attr_Choice", "UNIF(0,1,10)"),
        ("var", "Var_Vis_Redirected", "Var_Vis_Redirected + (Attr_Choice < Ctrl_RedirectShare)"),
    ], pos(9, -1))
    campus = create_decide(m, "Host Reservation", "Attr_Choice < Ctrl_RedirectShare", pos(10.3, -1))
    # 两种去向均先经过小门。仅转入师生队列者再走 10–20 秒。
    redirect = create_route(m, "Walk to Campus Gates", "Sta_Campus_Entry",
                            f"{SIDE_GATE_SEC} + TRIA({WALK_MIN},{WALK_MODE},{WALK_MAX},10)", "Seconds", pos(11.55, -1.2))
    denied = create_route(m, "Walk to Side Gate", "Sta_Denied_Outside", str(SIDE_GATE_SEC), "Seconds", (10986, 2460))
    outside = create_station(m, "Leave via Side Gate", "Sta_Denied_Outside", (420, 2188))
    leave = create_dispose(m, "Unbooked Exit", (1490, 2188))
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
    connect(m, middle, mid_result)
    connect(m, right_gate, right_result)
    connect(m, mid_result, reject, "Next", "Label")
    connect(m, right_result, reject, "Next", "Label")
    split(reject, count, failed)
    connect(m, count, campus)
    split(campus, redirect, denied)
    connect(m, outside, leave, "Next", "Label")
    split(failed, retry, passed)

    # ROW 3 (Y = 4320..5820): 3A Left Wide Gate + 3B South Arch Campus & Priority Tidal (0 交叉, 上沿留足呼吸感!)
    X3L, Y3L = 360, 5040
    st_lw = create_station(m, "Arrive Left Wide", "Sta_Left_Wide", gxy(X3L, Y3L, 0, 0))
    proc_lw = create_process(m, "Left Wide Gate", "Res_Gate_Left", f"(Attr_VisitorType == 3) * ({expr_left_man}) + (Attr_VisitorType <> 3) * ({expr_left_card})", "Seconds", gxy(X3L, Y3L, 1.25, 0))
    gt_el = create_goto(m, "To_Sub2_Exit_Left", gxy(X3L, Y3L, 2.5, 0))
    connect(m, st_lw, proc_lw, "Next", "Label"); connect(m, proc_lw, gt_el)

    # 师生预约访客在到达师生队尾后登记为步行者。原有游客口等待记录仍保留。
    X3R, Y3R = 4150, 4880
    st_ce = create_station(m, "Redirect Campus", "Sta_Campus_Entry", gxy(X3R, Y3R, 0, -0.42))
    cr_cw = m.Modules.Create("BasicProcess", "Create", *gxy(X3R, Y3R, 0, 0.22))
    cr_cw.SetData("Name", "Campus Walk"); cr_cw.SetData("Entity Type", "Campus User")
    cr_cw.SetData("Interarrival Type", "Random (Expo)"); cr_cw.SetData("Value", str(walk_mean_min))
    cr_cw.SetData("Units", "Minutes"); cr_cw.SetData("Batch Size", walk_disc)
    def campus_attrs(is_bike):
        items = [("attr", "Attr_ArriveTime", "TNOW"), ("attr", "Attr_EntityKind", "2"),
                 ("attr", "Attr_IsBike", str(int(is_bike))), ("attr", "Attr_CampusSec", expr_campus),
                 ("attr", "Attr_Prio", "1")]
        if add_animation:
            items.append(("pic", "Picture.WG_Bike" if is_bike else "Picture.WG_Walk"))
        return items

    asg_cw = create_assign(m, "Register Pedestrian", campus_attrs(False), gxy(X3R, Y3R, 1.25, -0.1))

    cr_cb = m.Modules.Create("BasicProcess", "Create", *gxy(X3R, Y3R, 0, 0.92))
    cr_cb.SetData("Name", "Campus Bike"); cr_cb.SetData("Entity Type", "Campus User")
    cr_cb.SetData("Interarrival Type", "Random (Expo)"); cr_cb.SetData("Value", str(bike_mean_min))
    cr_cb.SetData("Units", "Minutes"); cr_cb.SetData("Batch Size", bike_disc)
    asg_cb = create_assign(m, "Register Cyclist", campus_attrs(True), gxy(X3R, Y3R, 1.25, 0.72))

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
    # 4. 原生动画、队长仪表盘和流程图
    # =========================================================================
    if add_animation:
        try:
            # 流程图与动画使用同一组队列和站点。
            draw_light_zone(m, 140, 160, 11850, 1580, rgb(67, 56, 202), "1 · VISITOR ARRIVALS  /  SINGLE FIFO LINE  /  WAIT AT QUEUE HEAD")
            draw_light_zone(m, 140, 1740, 11850, 4120, rgb(29, 78, 216), "2 · GATE CHOICE  /  ID CHECK  /  REJECTION OR RETRY")
            draw_light_zone(m, 140, 4280, 3820, 5820, rgb(21, 128, 61), "3A · LEFT WIDE GATE")
            draw_light_zone(m, 3960, 4280, 11850, 5820, rgb(109, 40, 217), "3B · SOUTH ARCH CAMPUS & NON-PREEMPTIVE PRIORITY TIDAL GATE")
            draw_light_zone(m, 140, 5960, 8480, 7040, rgb(71, 85, 105), "4A · DOUBLE-CLICKABLE SUPPORTING SUBMODELS")
            draw_light_zone(m, 8620, 5960, 11850, 7040, rgb(2, 132, 199), "4B · NORTH PHOTO QUEUE")

            draw_text(m, 520, 6770, "Overflow beyond 45 in line", size=64, bold=False, color=rgb(71, 85, 105))
            draw_text(m, 3300, 6770, "4-track exits & Visitor/Campus KPIs", size=64, bold=False, color=rgb(71, 85, 105))
            draw_text(m, 6080, 6770, "Shared access controller", size=64, bold=False, color=rgb(71, 85, 105))

            import arena_animation
            arena_animation.create(m, draw_text, draw_line, style_shape)
        except Exception as e:
            m.QuietMode = True
            m.Close()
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
        count = m.Modules.Count
        m.Close()
        raise RuntimeError(f"Student Edition limits exceeded! Modules={count}")

    if add_animation:
        arena_animation.overview(m)
    m.SaveAs(save_path)
    return m


def verify_model_on_disk(app, fp, expected):
    """检查实际保存的控制变量、动画对象、运行结果和学生版限制。"""
    import arena_animation
    m = app.Models.Open(str(fp))
    m.QuietMode = True
    try:
        m.DisableReportDatabase = True
        m.DisplayDefaultReport = 0
        m.BatchMode = True
        for name, val in expected.items():
            idx = m.Modules.FindByData("Name", name)
            if idx <= 0 or float(m.Modules.Item(idx).Data("Initial Value(1)")) != val:
                raise ValueError(f"Unexpected {name} in {fp.name}")
        direct = expected.get("Ctrl_RedirectShare") == 0
        if (m.NamedViews.Count, m.Stations.Count, m.Routes.Count, m.StatusPlots.Count) != (5, 15, 12 if direct else 15, 1):
            raise ValueError(f"Missing animation objects in {fp.name}")
        targets = [m.Routes.Item(i).Destination.Identifier for i in range(1,m.Routes.Count+1)]
        if targets.count("Sta_Campus_Entry") != (0 if direct else 3) or targets.count("Sta_Denied_Outside") != 3:
            raise ValueError("Incorrect side-gate animation routes")
        if "Ctrl_MidOnly" in expected:
            def value(module, field):
                pos = m.Modules.FindByData("Name",module)
                if pos <= 0:
                    raise ValueError(f"Missing module {module}")
                return str(m.Modules.Item(pos).Data(field)).strip()
            # Arena serializes "Lowest Attribute Value" as LVF (lowest value first).
            if value("Tidal Shared Turnstile.Queue","Type") not in ("LVF","Lowest Attribute Value") or value("Tidal Shared Turnstile.Queue","Attribute")!="Attr_Prio":
                raise ValueError("Shared lane must use priority order")
            for name,field,level in [("Register Cyclist","Value(5)",1),("Register Pedestrian","Value(5)",1),
                                      ("Join Shared Gate","Value(1)",2)]:
                if float(value(name,field)) != level:
                    raise ValueError("Wrong priority for "+name)
            if "NR(Res_Campus_Tidal)" not in value("Choose Campus Gate","Value"):
                raise ValueError("Idle campus gate not checked")
            if "Ctrl_RedirectShare" not in value("Host Reservation","Value"):
                raise ValueError("Missing booking branch condition")
            if ("0.98411" in value("Register Visitor","Value(4)")) != direct:
                raise ValueError("Host classification does not match booking policy")
            if value("Set_Visitor_Pics","Picture Name(5)")!="Picture.WG_Reject":
                raise ValueError("Wrong icon for visitors without reservations")
        shared = bool(expected["Ctrl_BorrowMode"])
        if m.StatusLevels.Count != (7 if shared else 5) or m.StatusVariables.Count != (8 if shared else 6):
            raise ValueError(f"Unexpected status indicators in {fp.name}")
        m.Go(1)
        if m.State != 12:
            err = fp.with_suffix(".err")
            msg = err.read_text(encoding="latin1")[:1200] if err.exists() else ""
            raise RuntimeError(f"{fp.name} failed: State={m.State}\n{msg}")
        sim = m.SIMAN
        stat = lambda name: sim.TallyAverage(sim.SymbolNumber(name))
        count = lambda name: int(sim.VariableValue(sim.SymbolNumber(name), 0, 0))
        rejected = count("Var_Vis_Rejected")
        transferred = count("Var_Vis_Redirected")
        if not 0 <= transferred <= rejected or (direct and transferred):
            raise RuntimeError("Invalid counts at the side gate")
        print(f"  [PASS State=12] {fp.name} | Visitor={stat('Tally_Vis_TotalWait'):.4f} min | "
              f"Campus={stat('Tally_Campus_WaitSec'):.4f} s | Routed to campus={transferred}/{rejected}")
        m.End()
        m.BatchMode = False
        if m.AreDemoLimitsExceeded:
            raise RuntimeError("Student limit exceeded after running")
        app.Visible = True
        app.Show(4)  # SW_SHOWNOACTIVATE: batch mode can leave a minimized drawing canvas.
        arena_animation.overview(m)
        m.SaveAs(str(fp))
        if m.AreDemoLimitsExceeded:
            raise RuntimeError("Student limit exceeded after saving")
        print(f"  Post-save: modules={m.Modules.Count}, demo limits exceeded={m.AreDemoLimitsExceeded}")
    finally:
        if m.State not in (0, 2):
            m.End()
        m.QuietMode = True
        m.Close()


def derive_combined_from_baseline(app, base_fp, opt_fp):
    """复制已验证的 S0，只替换场景标注、三个策略的参数和输出文件名。"""
    import arena_animation
    shutil.copyfile(base_fp, opt_fp)
    arena_animation.replace_background(opt_fp, "S4")
    m = app.Models.Open(str(opt_fp))
    m.QuietMode = True
    try:
        m.DisableReportDatabase = True
        m.DisplayDefaultReport = 0
        m.BatchMode = False
        def module(name):
            idx = m.Modules.FindByData("Name", name)
            if idx <= 0:
                raise KeyError(name)
            return m.Modules.Item(idx)
        for key, val in COMBINED.items():
            module(key).SetData("Initial Value(1)", str(val))
        for name, suffix in [("Out_Vis_Wait_Avg", "vis_wait"), ("Out_Campus_Wait_Avg", "campus_wait")]:
            module(name).SetData("DOutputFile", f"{opt_fp.stem}_{suffix}.dat")
        arena_animation.overview(m)
        arena_animation.sharing_indicators(m)
        m.SaveAs(str(opt_fp))
    finally:
        m.QuietMode = True
        m.Close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--animation-only", action="store_true",
                        help="仅从已有正式 S0 刷新演示画面，重新派生 S4，不调用剪贴板。")
    args = parser.parse_args()
    start = time.time()
    app = win32com.client.gencache.EnsureDispatch("Arena.Application")
    app.Visible = True
    work = Path(MODEL_DIR) / "_tmp_build"
    work.mkdir(exist_ok=True)
    base = work / "WestGate_S0_Baseline.doe"
    combined = work / "WestGate_S4_Combined.doe"
    for i in range(1, app.Models.Count + 1):
        doc = app.Models.Item(i)
        if doc.Name in (base.name, combined.name) or doc.State != 0:
            raise RuntimeError(f"Close {doc.Name} before rebuilding.")
    app.Show(4)
    print("[1/2] Building S0")
    if args.animation_only:
        import arena_animation
        shutil.copyfile(Path(MODEL_DIR) / base.name, base)
        arena_animation.replace_background(base, "S0")
        m = app.Models.Open(str(base))
    else:
        m = build_master_model(app, str(base))
    try:
        m.QuietMode = True
        if args.animation_only:
            arena_animation.refresh(m, "S0", style_shape)
        m.BatchMode = False
        m.SaveAs(str(base))
    finally:
        m.QuietMode = True
        m.Close()
    fixed = {"Ctrl_RedirectShare": REDIRECT_SHARE}
    verify_model_on_disk(app, base, {**fixed, "Ctrl_ReminderGain": 0, "Ctrl_MidTie": .7,
                                     "Ctrl_MidLonger": .2, "Ctrl_BorrowMode": 0})
    print("[2/2] Building S4")
    derive_combined_from_baseline(app, base, combined)
    verify_model_on_disk(app, combined, {**fixed, **COMBINED})
    for fp in (base, combined):
        shutil.copyfile(fp, Path(MODEL_DIR) / fp.name)
    print(f"Both models verified in {time.time()-start:.1f} s")


if __name__ == "__main__":
    main()
