# -*- coding: utf-8 -*-
r"""
清华西门周末入校排队系统与师生潮汐通道优化 · ARENA 16.20 高颜值可视化建模与实验脚本
输出目录: arena_model/（基于仓库根目录自动解析）

视图快捷键 (NamedViews):
  [1] WestGate_2D_Stage   - 清华西门北→南 2D 实时动画舞台 (全屏)
  [2] KPI_Dashboard       - 实时时钟、双曲线、等待直方图与 5 闸机利用率仪表盘
  [3] Stage_and_Dashboard - 动画舞台 + 仪表盘全景演示视图 (默认打开视图)
  [4] Flowchart_Logic     - 5 条零重叠可读英文逻辑泳道图
"""

import csv
import io
import json
import math
import os
import pythoncom
import shutil
import statistics
import sys
import time
import win32clipboard
import win32com.client
from PIL import Image

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "processed_data")
MODEL_DIR = os.path.join(BASE_DIR, "arena_model")
os.makedirs(MODEL_DIR, exist_ok=True)

with open(os.path.join(PROC_DIR, "arena_model_parameters.json"), "r", encoding="utf-8") as f:
    PARAMS = json.load(f)


def rgb(r, g, b):
    return r + (g << 8) + (b << 16)


# 严格流程图网格 (宽敞节距, 保证所有英文可读节点名与连线零重叠)
COL_W = 940
ROW_H = 680


def xy(col, lane_y, sub_row=0):
    return int(round(240 + col * COL_W)), int(round(lane_y + sub_row * ROW_H))


def connect(m, src, dst, src_port="Next Label", dst_port="Label"):
    m.Connections.Create(src, dst, src_port, dst_port)


def style_shape(m, sh, fill_col=None, line_col=None, lw=None, brush=1, text_col=None):
    sel = m.ActiveView.Selection
    sel.DeselectAll()
    sel.Add(sh)
    if fill_col is not None:
        sel.BrushPattern = brush
        sel.FillColor = fill_col
    if line_col is not None:
        sel.LineColor = line_col
    if lw is not None:
        sel.LineWidth = lw
    if text_col is not None:
        sel.TextColor = text_col
    sel.DeselectAll()
    return sh


def draw_box(m, x1, y1, x2, y2, fill_col, line_col, lw=2, brush=1):
    sh = m.Shapes.CreateBox(x1, y1, x2, y2)
    return style_shape(m, sh, fill_col=fill_col, line_col=line_col, lw=lw, brush=brush)


def draw_ellipse(m, x1, y1, x2, y2, fill_col, line_col, lw=2):
    sh = m.Shapes.CreateEllipse(x1, y1, x2, y2)
    return style_shape(m, sh, fill_col=fill_col, line_col=line_col, lw=lw, brush=1)


def draw_line(m, x1, y1, x2, y2, line_col, lw=2):
    sh = m.Shapes.CreateLine(x1, y1, x2, y2)
    return style_shape(m, sh, line_col=line_col, lw=lw)


def draw_text(m, x, y, text, size=48, bold=True, italic=False, color=rgb(15, 23, 42)):
    sh = m.Shapes.CreateText(x, y, text, "Arial", size, 0, bold, italic, False)
    return style_shape(m, sh, text_col=color)


def create_var(m, name, init_val=None, rows=None, clear_opt="System", x=240, y=13200):
    v = m.Modules.Create("BasicProcess", "Variable", x, y)
    v.SetData("Name", name)
    if rows is not None:
        v.SetData("Rows", str(rows))
    v.SetData("Clear Option", clear_opt)
    if init_val is not None:
        v.SetData("Initial Value(1)", str(init_val))
    return v


def create_attr(m, name, x=840, y=13200):
    a = m.Modules.Create("BasicProcess", "Attribute", x, y)
    a.SetData("Name", name)
    return a


def create_res(m, name, cap=1, x=1440, y=13200):
    r = m.Modules.Create("BasicProcess", "Resource", x, y)
    r.SetData("Name", name)
    r.SetData("Capacity", str(cap))
    return r


def create_entity(m, name, pic="Picture.WG_Normal", x=2040, y=13200):
    e = m.Modules.Create("BasicProcess", "Entity", x, y)
    e.SetData("Name", name)
    e.SetData("Picture", pic)
    return e


def create_decide_cond(m, name, expr, pos):
    d = m.Modules.Create("BasicProcess", "Decide", pos[0], pos[1])
    d.SetData("Name", name)
    d.SetData("Type", "2-way by Condition")
    d.SetData("If", "Expression")
    d.SetData("Value", expr)
    return d


def create_assign(m, name, items, pos):
    a = m.Modules.Create("BasicProcess", "Assign", pos[0], pos[1])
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


def create_process_sdr(m, name, res_name, expr, units, pos, qty=1):
    p = m.Modules.Create("BasicProcess", "Process", pos[0], pos[1])
    p.SetData("Name", name)
    p.SetData("Action", "Seize Delay Release")
    p.SetData("Resource Type(1)", "Resource")
    p.SetData("Resource Name(1)", res_name)
    p.SetData("Quantity(1)", str(qty))
    p.SetData("DelayType", "Expression")
    p.SetData("Expression", expr)
    p.SetData("Units", units)
    return p


def create_delay(m, name, expr, units, pos):
    d = m.Modules.Create("AdvancedProcess", "Delay", pos[0], pos[1])
    d.SetData("Name", name)
    d.SetData("DelayType", expr)
    d.SetData("Units", units)
    return d


def create_station(m, name, statn, pos):
    st = m.Modules.Create("DiscreteProcessing", "Station", pos[0], pos[1])
    st.SetData("Name", name)
    st.SetData("Statn", statn)
    return st


def create_route(m, name, dest_statn, expr, units, pos):
    rt = m.Modules.Create("DiscreteProcessing", "Route", pos[0], pos[1])
    rt.SetData("Name", name)
    rt.SetData("RouteTime", expr)
    rt.SetData("Units", units)
    rt.SetData("SG", "Station")
    rt.SetData("Station", dest_statn)
    return rt


def create_record_expr(m, name, entries, pos):
    r = m.Modules.Create("BasicProcess", "Record", pos[0], pos[1])
    r.SetData("Name", name)
    for idx, (val_expr, tname) in enumerate(entries, start=1):
        r.SetData(f"Type({idx})", "Expression")
        r.SetData(f"Value({idx})", val_expr)
        r.SetData(f"Tally Name({idx})", tname)
    return r


def create_clone(m, name, dest_label, pos, num=1):
    cl = m.Modules.Create("BasicProcess", "Clone", pos[0], pos[1])
    cl.SetData("Name", name)
    cl.SetData("Number(1)", str(num))
    cl.SetData("Destination(1)", dest_label)
    return cl


def create_label(m, lbl_name, pos):
    lb = m.Modules.Create("BasicProcess", "Label", pos[0], pos[1])
    lb.SetData("Label Name", lbl_name)
    return lb


def create_goto(m, lbl_name, pos):
    gt = m.Modules.Create("BasicProcess", "Go to Label", pos[0], pos[1])
    gt.SetData("Label Name", lbl_name)
    return gt


def create_dispose(m, name, pos):
    d = m.Modules.Create("BasicProcess", "Dispose", pos[0], pos[1])
    d.SetData("Name", name)
    return d


def build_master_model(app, save_path, ctrl_overrides=None, demand_scale=1.0, n_reps=1, add_animation=True, scenario_badge="SCENARIO 0 · BASELINE", layout_mode="B"):
    ctrl = {
        "Ctrl_PreScreen": 0,
        "Ctrl_BorrowMode": 0,      # 0=现状, 1=静态借道, 2=动态潮汐(师生优先)
        "Ctrl_TidalOpen": 40,
        "Ctrl_TidalClose": 15,
        "Ctrl_MidPrefBias": 0.72,  # 中道行为偏好强度(复现中忙右空)
    }
    if ctrl_overrides:
        ctrl.update(ctrl_overrides)

    m = app.Models.Add()
    m.BatchMode = True
    m.QuietMode = True
    m.DisableReportDatabase = True
    m.DisplayDefaultReport = 0
    m.ActiveView.AutoConnect = False
    m.ActiveView.SmartConnections = True

    m.BaseTimeUnits = 2  # Minutes
    m.ReplicationLength = 90
    m.ReplicationLengthTimeUnits = 2
    m.WarmUpPeriod = 0
    m.NumberOfReplications = n_reps
    m.ProjectTitle = "Tsinghua West Gate Weekend Queueing & Tidal Channel Optimization"
    m.AnalystName = "DMS Group 2026"

    # 注册 6 套全新独立名称的透明矢量角色图标 (彻底避开 Arena 自带同名球体/火柴人混帧!)
    plb_chars = os.path.join(MODEL_DIR, "assets", "WestGate_Characters.plb")
    if os.path.exists(plb_chars):
        ep = m.EntityPictures.Item(1)
        for st_name, pic_idx in [
            ("Picture.WG_Normal",   3),   # 蓝衣背包普通游客
            ("Picture.WG_Stroller", 4),   # 绿衣推婴儿车+拉杆箱游客
            ("Picture.WG_Reject",   12),  # 红叹号未预约/劝退游客
            ("Picture.WG_Walk",     15),  # 清华紫步行师生(抱书)
            ("Picture.WG_Bike",     16),  # 清华紫骑行师生(自行车)
            ("Picture.WG_Photo",    17),  # 天蓝背相机打卡游客
        ]:
            ep.SetPicture(st_name, plb_chars, pic_idx)

    # ---------------------------------------------------------
    # 1. 数据定义 (逻辑参数与变量完全保留不变)
    # ---------------------------------------------------------
    create_entity(m, "Visitor", "Picture.WG_Normal")
    create_entity(m, "Campus User", "Picture.WG_Walk")
    create_entity(m, "Control Token", "Picture.WG_Normal")
    create_entity(m, "Photo Visitor", "Picture.WG_Photo")

    for aname in [
        "Attr_ArriveTime",
        "Attr_VisitorType",
        "Attr_PartyRem",
        "Attr_IsRework",
        "Attr_ScanFail",
        "Attr_Prio",
        "Attr_EntityKind",
        "Attr_PSRoll",
    ]:
        create_attr(m, aname)

    for cname, cval in ctrl.items():
        create_var(m, cname, init_val=cval, clear_opt="System")

    create_var(m, "Arr_EnterTime", rows=3500, clear_opt="System")
    create_var(m, "Arr_VType", rows=3500, clear_opt="System")
    create_var(m, "Var_Head", init_val=1, clear_opt="System")
    create_var(m, "Var_Tail", init_val=0, clear_opt="System")
    create_var(m, "Var_Upstream_Q", init_val=0, clear_opt="System")

    create_var(m, "Var_TidalOpen", init_val=1 if ctrl["Ctrl_BorrowMode"] == 1 else 0, clear_opt="System")
    create_var(m, "Var_Vis_Passed", init_val=0, clear_opt="System")
    create_var(m, "Var_Vis_Rejected", init_val=0, clear_opt="System")
    create_var(m, "Var_Vis_UsedTidal", init_val=0, clear_opt="System")
    create_var(m, "Var_Vis_StrollerPass", init_val=0, clear_opt="System")
    create_var(m, "Var_Campus_Passed", init_val=0, clear_opt="System")
    create_var(m, "Var_Last_Vis_Wait", init_val=0, clear_opt="System")

    # 7 个资源 (保留简洁清晰的资源标识符，兼容全部统计脚本与 Process Analyzer)
    for rname in [
        "Res_Shed_Entry",
        "Res_Gate_Mid",
        "Res_Gate_Right",
        "Res_Gate_Left",
        "Res_Guard_Check",
        "Res_Campus_Fixed",
        "Res_Campus_Tidal",
        "Res_Photo_Spot",
    ]:
        create_res(m, rname, cap=1)

    # 1.2 Set of Entity Picture (DMS-12 P45/P51 正统写法: 1 行表达式替代 4 个换图模块!)
    pic_set = m.Modules.Create("BasicProcess", "Set", 2340, 13200)
    pic_set.SetData("Name", "Set_Visitor_Pics")
    pic_set.SetData("Type", "Entity Picture")
    for idx_p, pname in enumerate(
        [
            "Picture.WG_Normal",   # 1: 普通刷证游客
            "Picture.WG_Stroller", # 2: 推婴儿车/拉杆箱游客
            "Picture.WG_Normal",   # 3: 人工/护照核验游客
            "Picture.WG_Normal",   # 4: 免票儿童
            "Picture.WG_Reject",   # 5: 未预约劝离游客
            "Picture.WG_Reject",   # 6: 误排师生
        ],
        start=1,
    ):
        pic_set.SetData(f"Picture Name({idx_p})", pname)

    # 仅显式注册带非抢占优先级的潮汐队列 (其余默认 FIFO 队列由 Hold/Process 自动创建，节省 SIMAN 对象!)
    q_tidal = m.Modules.Create("BasicProcess", "Queue", 2640, 13200)
    q_tidal.SetData("Name", "Tidal Shared Turnstile.Queue")
    q_tidal.SetData("Type", "Lowest Attribute Value")
    q_tidal.SetData("Attribute", "Attr_Prio")

    sched = m.Modules.Create("BasicProcess", "Schedule", 3240, 13200)
    sched.SetData("Name", "Sched_Visitor_Arrival")
    sched.SetData("Type", "Arrival")
    sched.SetData("Units", "Minutes")
    for i, row in enumerate(PARAMS["arrival_schedule_5min"], start=1):
        rate = round(float(row["arena_schedule_batches_per_hr"]) * demand_scale, 2)
        sched.SetData(f"Capacity({i})", str(rate))
        sched.SetData(f"Duration({i})", "5")

    # Time-Persistent + Frequency (DMS-10 拥堵等级) + Output (DMS-09/13 Output Analyzer .dat 接口)
    st_q = m.Modules.Create("AdvancedProcess", "Statistic", 4200, 13200)
    st_q.SetData("Name", "DStat_Total_Snake_Q")
    st_q.SetData("Type", "Time-Persistent")
    st_q.SetData("DExp", "Var_Upstream_Q + NQ(South Snake Queue.Queue)")
    st_q.SetData("DLabel", "Total_Snake_Queue")

    st_t = m.Modules.Create("AdvancedProcess", "Statistic", 4600, 13200)
    st_t.SetData("Name", "DStat_Tidal_Active")
    st_t.SetData("Type", "Time-Persistent")
    st_t.SetData("DExp", "Var_TidalOpen")
    st_t.SetData("DLabel", "Tidal_Gate_Active")

    st_freq = m.Modules.Create("AdvancedProcess", "Statistic", 5000, 13200)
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
    st_out_vis = m.Modules.Create("AdvancedProcess", "Statistic", 5400, 13200)
    st_out_vis.SetData("Name", "Out_Vis_Wait_Avg")
    st_out_vis.SetData("Type", "Output")
    st_out_vis.SetData("DExp", "TAVG(Tally_Vis_TotalWait)")
    st_out_vis.SetData("DLabel", "Out_Vis_Wait_Min")
    st_out_vis.SetData("DOutputFile", f"{scen_stem}_vis_wait.dat")

    st_out_camp = m.Modules.Create("AdvancedProcess", "Statistic", 5800, 13200)
    st_out_camp.SetData("Name", "Out_Campus_Wait_Avg")
    st_out_camp.SetData("Type", "Output")
    st_out_camp.SetData("DExp", "TAVG(Tally_Campus_WaitSec)")
    st_out_camp.SetData("DLabel", "Out_Campus_Wait_Sec")
    st_out_camp.SetData("DOutputFile", f"{scen_stem}_campus_wait.dat")

    # 拟合表达式 (100% 沿用已标定结果)
    fits = PARAMS["service_fits_sec"]
    expr_mid_ok = fits["sun_gate_mid_normal"]["arena_expr"]
    expr_right_ok = fits["sun_gate_right_normal"]["arena_expr"]
    expr_left_card = fits["sun_gate_left_card"]["arena_expr"]
    expr_left_man = fits["sun_gate_left_manual"]["arena_expr"]
    expr_fail_scan = fits["sun_gate_mid_fail_to_left"]["arena_expr"]
    expr_reject = fits["sun_shed_reject_delay"]["arena_expr"]
    expr_campus = fits["sat_campus_service"]["arena_expr"]
    expr_photo = fits["sat_photo_duration"]["arena_expr"].replace(")", ", 9)")

    batch_disc = PARAMS["visitor_batch_disc"]
    vtype_disc = PARAMS["visitor_type_disc"]
    p_fail = PARAMS["p_rework_to_left"]
    fail_disc = f"DISC({1.0 - p_fail:.4f}, 0, 1.0, 1)"

    walk_mean_min = round(60.0 / PARAMS["campus_walk_batches_per_hr"], 4)
    bike_mean_min = round(60.0 / PARAMS["campus_bike_batches_per_hr"], 4)
    walk_disc = PARAMS["campus_walk_batch_disc"]
    bike_disc = PARAMS["campus_bike_batch_disc"]

    # =========================================================================
    # 2-COLUMN MODULAR FLOWCHART LAYOUT (DMS-12 Station/Route Textbook Style!)
    # Left Column (LX = 420):  1A Backlog | 1B Arrivals & PreScreen | 2A Sidewalk & Guard | 2B Shed 3-Gate & Rework
    # Right Column (RX = 8200): 3 Left Wide | 4 Campus & Tidal Gate | 5 KPI & 3 Exit Routes | 6 Controller & Photo
    # =========================================================================
    def gxy(bx, by, col, row=0.0):
        return int(round(bx + col * 900)), int(round(by + row * 600))

    LX, RX = 420, 8200
    init_total = int(round(PARAMS["initial_backlog_people"] * demand_scale))

    # -------------------------------------------------------------------------
    # CARD L1 (Y = 200 .. 2250): 1A · Initial 266 Backlog & FIFO Buffer
    # -------------------------------------------------------------------------
    Y_L1 = 840
    cr_init = m.Modules.Create("BasicProcess", "Create", *gxy(LX, Y_L1, 0, 0))
    cr_init.SetData("Name", "Load Initial Backlog")
    cr_init.SetData("Entity Type", "Control Token")
    cr_init.SetData("Interarrival Type", "Constant")
    cr_init.SetData("Value", "1")
    cr_init.SetData("Units", "Hours")
    cr_init.SetData("Batch Size", "1")
    cr_init.SetData("Max Batches", "1")
    cr_init.SetData("First Creation", "0.0")

    asg_init_set = create_assign(
        m, "Init Backlog Counter",
        [
            ("attr", "Attr_PartyRem", str(init_total)),
            ("var", "Var_TidalOpen", "(Ctrl_BorrowMode == 1)"),
        ],
        gxy(LX, Y_L1, 1, 0),
    )
    asg_init_one = create_assign(
        m, "Assign Initial Visitor",
        [
            ("attr", "Attr_PartyRem", "Attr_PartyRem - 1"),
            ("attr", "Attr_ArriveTime", "0.0"),
            ("attr", "Attr_EntityKind", "1"),
            ("attr", "Attr_IsRework", "0"),
            ("attr", "Attr_Prio", "2"),
            ("attr", "Attr_VisitorType", vtype_disc),
            ("attr", "Attr_PSRoll", "UNIF(0, 1)"),
            ("other", "Entity.Picture", "Set_Visitor_Pics(Attr_VisitorType)"),
        ],
        gxy(LX, Y_L1, 2, 0),
    )
    dec_init_front = create_decide_cond(m, "Fill Front 45 Queue", f"Attr_PartyRem >= {max(0, init_total - 45)}", gxy(LX, Y_L1, 3, 0))
    cl_init = create_clone(m, "Spawn Front Visitor", "Enter_South_Snake", gxy(LX, Y_L1, 4, -0.32))

    # 源头预筛规则 (严格一致: 仅拦截未预约 Type 5 与误排师生 Type 6; 推车/行李全员正常排队!)
    dec_init_ps = create_decide_cond(
        m, "PreScreen Backlog",
        "(Ctrl_PreScreen == 1) && (((Attr_VisitorType == 5) && (Attr_PSRoll < 0.85)) || ((Attr_VisitorType == 6) && (Attr_PSRoll < 0.90)))",
        gxy(LX, Y_L1, 4, 0.72),
    )
    asg_init_ps_rej = create_assign(m, "Count Backlog Diverted", [("var", "Var_Vis_Rejected", "Var_Vis_Rejected + 1")], gxy(LX, Y_L1, 5, 0.35))
    asg_init_push = create_assign(
        m, "Push to Upstream FIFO",
        [
            ("var", "Var_Tail", "Var_Tail + 1"),
            ("arr1d", "Arr_EnterTime", "Var_Tail", "0.0"),
            ("arr1d", "Arr_VType", "Var_Tail", "Attr_VisitorType"),
            ("var", "Var_Upstream_Q", "Var_Upstream_Q + 1"),
        ],
        gxy(LX, Y_L1, 5, 1.12),
    )
    dec_init_more = create_decide_cond(m, "More Initial Visitors", "Attr_PartyRem > 0", gxy(LX, Y_L1, 6, 0.15))
    disp_helpers = create_dispose(m, "Helper Tokens Done", gxy(LX, Y_L1, 7, 0.75))

    connect(m, cr_init, asg_init_set)
    connect(m, asg_init_set, asg_init_one)
    connect(m, asg_init_one, dec_init_front)
    connect(m, dec_init_front, cl_init, "Next Label Yes", "Label")
    connect(m, cl_init, dec_init_more, "Next Label Orig", "Label")
    connect(m, dec_init_front, dec_init_ps, "Next Label No", "Label")
    connect(m, dec_init_ps, asg_init_ps_rej, "Next Label Yes", "Label")
    connect(m, asg_init_ps_rej, dec_init_more)
    connect(m, dec_init_ps, asg_init_push, "Next Label No", "Label")
    connect(m, asg_init_push, dec_init_more)
    connect(m, dec_init_more, asg_init_one, "Next Label Yes", "Label")
    connect(m, dec_init_more, disp_helpers, "Next Label No", "Label")

    # -------------------------------------------------------------------------
    # CARD L2 (Y = 2480 .. 4620): 1B · Non-Stationary Arrivals & Source Pre-Screen (Type 5/6 Only)
    # -------------------------------------------------------------------------
    Y_L2 = 3150
    cr_vis = m.Modules.Create("BasicProcess", "Create", *gxy(LX, Y_L2, 0, 0.55))
    cr_vis.SetData("Name", "Visitor Batch Arrivals")
    cr_vis.SetData("Entity Type", "Visitor")
    cr_vis.SetData("Interarrival Type", "Schedule")
    cr_vis.SetData("Schedule", "Sched_Visitor_Arrival")
    cr_vis.SetData("Batch Size", batch_disc)

    asg_party_one = create_assign(
        m, "Assign Visitor Attributes",
        [
            ("attr", "Attr_ArriveTime", "TNOW"),
            ("attr", "Attr_EntityKind", "1"),
            ("attr", "Attr_IsRework", "0"),
            ("attr", "Attr_Prio", "2"),
            ("attr", "Attr_VisitorType", vtype_disc),
            ("attr", "Attr_PSRoll", "UNIF(0, 1)"),
            ("other", "Entity.Picture", "Set_Visitor_Pics(Attr_VisitorType)"),
        ],
        gxy(LX, Y_L2, 1.15, 0.55),
    )

    # 决策 2A: 推车/行李箱全员正常排队! 源头预筛严格仅拦截未预约 (5) 与误排师生 (6)
    dec_prescreen = create_decide_cond(
        m, "Source PreScreen Check",
        "(Ctrl_PreScreen == 1) && (((Attr_VisitorType == 5) && (Attr_PSRoll < 0.85)) || ((Attr_VisitorType == 6) && (Attr_PSRoll < 0.90)))",
        gxy(LX, Y_L2, 2.35, 0.55),
    )
    dec_renege = create_decide_cond(
        m, "Check Queue Balking",
        "((Var_Upstream_Q + NQ(South Snake Queue.Queue)) > 100) && (UNIF(0, 1) < (0.006 + 0.035 * ((Var_Upstream_Q + NQ(South Snake Queue.Queue)) > 300)))",
        gxy(LX, Y_L2, 3.65, 0.55),
    )
    dec_direct_front = create_decide_cond(m, "Direct to Front Queue", "(Var_Upstream_Q == 0) && (NQ(South Snake Queue.Queue) < 45)", gxy(LX, Y_L2, 4.95, 0.55))
    asg_push_ring = create_assign(
        m, "Enqueue to Upstream FIFO",
        [
            ("var", "Var_Tail", "Var_Tail + 1"),
            ("arr1d", "Arr_EnterTime", "Var_Tail", "Attr_ArriveTime"),
            ("arr1d", "Arr_VType", "Var_Tail", "Attr_VisitorType"),
            ("var", "Var_Upstream_Q", "Var_Upstream_Q + 1"),
        ],
        gxy(LX, Y_L2, 6.25, 0.55),
    )

    connect(m, cr_vis, asg_party_one)
    connect(m, asg_party_one, dec_prescreen)
    connect(m, dec_prescreen, dec_renege, "Next Label No", "Label")
    connect(m, dec_renege, disp_helpers, "Next Label Yes", "Label")
    connect(m, dec_renege, dec_direct_front, "Next Label No", "Label")
    connect(m, dec_direct_front, asg_push_ring, "Next Label No", "Label")
    connect(m, asg_push_ring, disp_helpers)

    # -------------------------------------------------------------------------
    # CARD L3 (Y = 4860 .. 7340): 2A · South Sidewalk Queue, Shed Throat & Guard Reject
    # -------------------------------------------------------------------------
    Y_L3 = 5420
    lbl_pop_ring = create_label(m, "Pop_Upstream_FIFO", gxy(LX, Y_L3, 0, 0))
    asg_pop_ring = create_assign(
        m, "Restore Visitor From FIFO",
        [
            ("attr", "Attr_ArriveTime", "Arr_EnterTime(Var_Head)"),
            ("attr", "Attr_VisitorType", "Arr_VType(Var_Head)"),
            ("attr", "Attr_EntityKind", "1"),
            ("attr", "Attr_IsRework", "0"),
            ("attr", "Attr_Prio", "2"),
            ("other", "Entity.Picture", "Set_Visitor_Pics(Attr_VisitorType)"),
            ("var", "Var_Head", "Var_Head + 1"),
            ("var", "Var_Upstream_Q", "Var_Upstream_Q - 1"),
        ],
        gxy(LX, Y_L3, 1, 0),
    )
    lbl_enter_front = create_label(m, "Enter_South_Snake", gxy(LX, Y_L3, 1, 0.9))

    hold_snake = m.Modules.Create("AdvancedProcess", "Hold", *gxy(LX, Y_L3, 2, 0.4))
    hold_snake.SetData("Name", "South Snake Queue")
    hold_snake.SetData("Type", "Scan for Condition")
    hold_snake.SetData("QSG", "Queue")
    hold_snake.SetData("QName", "South Snake Queue.Queue")
    hold_snake.SetData("Condition", "(NR(Res_Shed_Entry) == 0) && ((NQ(Mid ID Turnstile.Queue) < 2) || (NQ(Right ID Turnstile.Queue) < 2) || ((Var_TidalOpen == 1) && (NQ(Tidal Shared Turnstile.Queue) < 3)))")

    dec_need_pop = create_decide_cond(m, "Refill Front Queue Check", "(Var_Upstream_Q > 0) && (NQ(South Snake Queue.Queue) < 45)", gxy(LX, Y_L3, 3, 0.4))
    cl_pop = create_clone(m, "Trigger Upstream Pop", "Pop_Upstream_FIFO", gxy(LX, Y_L3, 4, -0.1))

    proc_shed_mouth = create_process_sdr(
        m, "Shed Entrance Throat", "Res_Shed_Entry",
        "(Var_TidalOpen == 0) * TRIA(2.0, 2.6, 3.3) + (Var_TidalOpen == 1) * TRIA(1.2, 1.6, 2.1)",
        "Seconds", gxy(LX, Y_L3, 5, 0.4),
    )
    st_shed_split = create_station(m, "Blue Shed Split Station", "Sta_Shed_Split", gxy(LX, Y_L3, 6, 0.4))
    dec_is_reject = create_decide_cond(m, "Is Unbooked or Campus", "(Attr_VisitorType == 5) || (Attr_VisitorType == 6)", gxy(LX, Y_L3, 7, 0.4))

    # 保安劝退与误排师生北行 (DMS-12 Station/Route: 替换纯 Delay, 斩断跨列长连线!)
    proc_reject = create_process_sdr(m, "Shed Guard Inquiry", "Res_Guard_Check", expr_reject, "Seconds", gxy(LX, Y_L3, 6, 1.8))
    asg_rej_cnt = create_assign(m, "Count Shed Rejection", [("var", "Var_Vis_Rejected", "Var_Vis_Rejected + 1")], gxy(LX, Y_L3, 4.6, 1.8))
    dec_rej_campus = create_decide_cond(m, "Should Use Campus Gate", "Attr_VisitorType == 6", gxy(LX, Y_L3, 3.2, 1.8))
    rt_redir_camp = create_route(m, "Route North to Campus", "Sta_Campus_Entry", "TRIA(20, 30, 40)", "Seconds", gxy(LX, Y_L3, 1.6, 1.8))

    connect(m, dec_prescreen, asg_rej_cnt, "Next Label Yes", "Label")
    connect(m, dec_direct_front, hold_snake, "Next Label Yes", "QLabel")
    connect(m, lbl_pop_ring, asg_pop_ring)
    connect(m, asg_pop_ring, hold_snake, "Next Label", "QLabel")
    connect(m, lbl_enter_front, hold_snake, "Next Label", "QLabel")
    connect(m, hold_snake, dec_need_pop)
    connect(m, dec_need_pop, cl_pop, "Next Label Yes", "Label")
    connect(m, cl_pop, proc_shed_mouth, "Next Label Orig", "Label")
    connect(m, dec_need_pop, proc_shed_mouth, "Next Label No", "Label")
    connect(m, proc_shed_mouth, st_shed_split)
    connect(m, st_shed_split, dec_is_reject, "Next", "Label")
    connect(m, dec_is_reject, proc_reject, "Next Label Yes", "Label")
    connect(m, proc_reject, asg_rej_cnt)
    connect(m, asg_rej_cnt, dec_rej_campus)
    connect(m, dec_rej_campus, rt_redir_camp, "Next Label Yes", "Label")
    connect(m, dec_rej_campus, disp_helpers, "Next Label No", "Label")

    # -------------------------------------------------------------------------
    # CARD L4 (Y = 7580 .. 9950): 2B · Blue Shed 3-Gate Routing, Mid/Right ID & Rework
    # -------------------------------------------------------------------------
    Y_L4 = 8250
    dec_is_left = create_decide_cond(m, "Needs Left Wide Gate", "(Attr_VisitorType == 2) || (Attr_VisitorType == 3)", gxy(LX, Y_L4, 0, 0.2))
    dec_stroller_tidal = create_decide_cond(
        m, "Divert Stroller to Tidal",
        "(Attr_VisitorType == 2) && (Var_TidalOpen == 1) && (NQ(Left Wide Gate.Queue) >= 2) && (NQ(Tidal Shared Turnstile.Queue) < 3)",
        gxy(LX, Y_L4, 1, -0.35),
    )
    # 共享单台 Route 送往左宽道 (直入0.5s / 刷脸失败返工横移2.5s, 省1个Route模块!)
    rt_to_left = create_route(
        m, "Route to Left Wide", "Sta_Left_Wide",
        "(Attr_ScanFail == 1) * 2.5 + (Attr_ScanFail == 0) * 0.5",
        "Seconds", gxy(LX, Y_L4, 6.5, 0.35),
    )

    dec_try_tidal = create_decide_cond(
        m, "Divert Overflow to Tidal",
        "(Var_TidalOpen == 1) && (NR(Res_Gate_Mid) == 1) && (NQ(Tidal Shared Turnstile.Queue) < 3)",
        gxy(LX, Y_L4, 1, 0.95),
    )
    # 共享单台 Route 送往南门洞潮汐道 (DMS-12 P15 思想 + 真实步行时间!)
    rt_to_tidal = create_route(m, "Route North to Tidal", "Sta_Tidal_Gate", "TRIA(10, 15, 22)", "Seconds", gxy(LX, Y_L4, 3.2, 0.15))

    asg_scan_roll = create_assign(m, "Draw Face ID Scan Roll", [("attr", "Attr_ScanFail", fail_disc)], gxy(LX, Y_L4, 2, 1.35))
    dec_mid_right = create_decide_cond(
        m, "Choose Mid vs Right Gate",
        "(NR(Res_Gate_Mid) == 0) || (NQ(Mid ID Turnstile.Queue) == 0) || ((NQ(Mid ID Turnstile.Queue) <= 2) && (UNIF(0, 1) < Ctrl_MidPrefBias)) || (NQ(Mid ID Turnstile.Queue) <= NQ(Right ID Turnstile.Queue))",
        gxy(LX, Y_L4, 3, 1.35),
    )
    proc_mid = create_process_sdr(
        m, "Mid ID Turnstile", "Res_Gate_Mid",
        f"(Attr_ScanFail == 0) * ({expr_mid_ok}) + (Attr_ScanFail == 1) * ({expr_fail_scan})",
        "Seconds", gxy(LX, Y_L4, 4.2, 0.85),
    )
    proc_right = create_process_sdr(
        m, "Right ID Turnstile", "Res_Gate_Right",
        f"(Attr_ScanFail == 0) * ({expr_right_ok}) + (Attr_ScanFail == 1) * ({expr_fail_scan})",
        "Seconds", gxy(LX, Y_L4, 4.2, 1.85),
    )
    dec_scan_fail = create_decide_cond(m, "Face or ID Scan Failed", "Attr_ScanFail == 1", gxy(LX, Y_L4, 5.4, 1.35))

    connect(m, dec_is_reject, dec_is_left, "Next Label No", "Label")
    connect(m, dec_is_left, dec_stroller_tidal, "Next Label Yes", "Label")
    connect(m, dec_stroller_tidal, rt_to_tidal, "Next Label Yes", "Label")
    connect(m, dec_stroller_tidal, rt_to_left, "Next Label No", "Label")
    connect(m, dec_is_left, dec_try_tidal, "Next Label No", "Label")
    connect(m, dec_try_tidal, rt_to_tidal, "Next Label Yes", "Label")
    connect(m, dec_try_tidal, asg_scan_roll, "Next Label No", "Label")
    connect(m, asg_scan_roll, dec_mid_right)
    connect(m, dec_mid_right, proc_mid, "Next Label Yes", "Label")
    connect(m, proc_mid, dec_scan_fail)
    connect(m, dec_mid_right, proc_right, "Next Label No", "Label")
    connect(m, proc_right, dec_scan_fail)
    connect(m, dec_scan_fail, rt_to_left, "Next Label Yes", "Label")

    # -------------------------------------------------------------------------
    # CARD R1 (Y = 200 .. 1620): 3 · Left Wide Gate (Stroller / Luggage / Manual / Rework)
    # -------------------------------------------------------------------------
    Y_R1 = 920
    st_left_wide = create_station(m, "Left Wide Arrival Station", "Sta_Left_Wide", gxy(RX, Y_R1, 0.5, 0))
    proc_left = create_process_sdr(
        m, "Left Wide Gate", "Res_Gate_Left",
        f"((Attr_VisitorType == 2) && (Attr_ScanFail == 0)) * ({expr_left_card}) + ((Attr_VisitorType <> 2) || (Attr_ScanFail == 1)) * ({expr_left_man})",
        "Seconds", gxy(RX, Y_R1, 2.2, 0),
    )
    connect(m, st_left_wide, proc_left, "Next", "Label")

    # -------------------------------------------------------------------------
    # CARD R2 (Y = 1860 .. 4620): 4 · South Arch Campus Walk/Bike & Priority Tidal Gate
    # -------------------------------------------------------------------------
    Y_R2 = 2420
    cr_cwalk = m.Modules.Create("BasicProcess", "Create", *gxy(RX, Y_R2, 0, 0))
    cr_cwalk.SetData("Name", "Campus Walk Arrivals")
    cr_cwalk.SetData("Entity Type", "Campus User")
    cr_cwalk.SetData("Interarrival Type", "Random (Expo)")
    cr_cwalk.SetData("Value", str(walk_mean_min))
    cr_cwalk.SetData("Units", "Minutes")
    cr_cwalk.SetData("Batch Size", walk_disc)

    asg_cwalk = create_assign(
        m, "Assign Walking Campus",
        [("attr", "Attr_ArriveTime", "TNOW"), ("attr", "Attr_EntityKind", "2"), ("attr", "Attr_IsRework", "0"), ("attr", "Attr_Prio", "1"), ("pic", "Picture.WG_Walk")],
        gxy(RX, Y_R2, 1.2, 0),
    )

    cr_cbike = m.Modules.Create("BasicProcess", "Create", *gxy(RX, Y_R2, 0, 0.95))
    cr_cbike.SetData("Name", "Campus Bike Arrivals")
    cr_cbike.SetData("Entity Type", "Campus User")
    cr_cbike.SetData("Interarrival Type", "Random (Expo)")
    cr_cbike.SetData("Value", str(bike_mean_min))
    cr_cbike.SetData("Units", "Minutes")
    cr_cbike.SetData("Batch Size", bike_disc)

    asg_cbike = create_assign(
        m, "Assign Cycling Campus",
        [("attr", "Attr_ArriveTime", "TNOW"), ("attr", "Attr_EntityKind", "2"), ("attr", "Attr_IsRework", "1"), ("attr", "Attr_Prio", "1"), ("pic", "Picture.WG_Bike")],
        gxy(RX, Y_R2, 1.2, 0.95),
    )

    st_campus_entry = create_station(m, "Campus Redirect Station", "Sta_Campus_Entry", gxy(RX, Y_R2, 0, 1.9))

    dec_camp_gate = create_decide_cond(
        m, "Choose Campus Turnstile",
        "(NR(Res_Campus_Fixed) == 0) || (NQ(Campus Fixed Turnstile.Queue) <= NQ(Tidal Shared Turnstile.Queue)) || ((Var_TidalOpen == 1) && (NQ(Campus Fixed Turnstile.Queue) <= 1))",
        gxy(RX, Y_R2, 2.5, 0.5),
    )
    proc_camp_fixed = create_process_sdr(m, "Campus Fixed Turnstile", "Res_Campus_Fixed", expr_campus, "Seconds", gxy(RX, Y_R2, 3.8, 0.0))

    st_tidal_gate = create_station(m, "Tidal Visitor Station", "Sta_Tidal_Gate", gxy(RX, Y_R2, 0, 2.85))
    asg_vis_tidal = create_assign(
        m, "Tag Tidal Visitor Prio 2",
        [("attr", "Attr_Prio", "2"), ("attr", "Attr_EntityKind", "1"), ("attr", "Attr_ScanFail", "3"), ("var", "Var_Vis_UsedTidal", "Var_Vis_UsedTidal + 1")],
        gxy(RX, Y_R2, 1.5, 2.85),
    )
    proc_camp_tidal = create_process_sdr(
        m, "Tidal Shared Turnstile", "Res_Campus_Tidal",
        f"(Attr_EntityKind == 2) * ({expr_campus}) + (Attr_EntityKind == 1) * ((Attr_VisitorType == 2) * ({expr_left_card}) + (Attr_VisitorType <> 2) * ({expr_right_ok}))",
        "Seconds", gxy(RX, Y_R2, 3.8, 1.8),
    )
    dec_tidal_exit = create_decide_cond(m, "Separate Campus vs Visitor", "Attr_EntityKind == 2", gxy(RX, Y_R2, 5.0, 1.8))

    asg_camp_done = create_assign(m, "Update Campus Throughput", [("var", "Var_Campus_Passed", "Var_Campus_Passed + 1")], gxy(RX, Y_R2, 5.0, 0.0))
    rec_camp_stats = create_record_expr(
        m, "Record Campus Wait Stats",
        [
            ("(TNOW - Attr_ArriveTime) * 60.0", "Tally_Campus_WaitSec"),
            ("((TNOW - Attr_ArriveTime) * 60.0) > 30.0", "Tally_Campus_Over30s"),
        ],
        gxy(RX, Y_R2, 6.4, 0.0),
    )

    connect(m, cr_cwalk, asg_cwalk)
    connect(m, asg_cwalk, dec_camp_gate)
    connect(m, cr_cbike, asg_cbike)
    connect(m, asg_cbike, dec_camp_gate)
    connect(m, st_campus_entry, asg_cwalk, "Next", "Label")
    connect(m, dec_camp_gate, proc_camp_fixed, "Next Label Yes", "Label")
    connect(m, proc_camp_fixed, asg_camp_done)
    connect(m, dec_camp_gate, proc_camp_tidal, "Next Label No", "Label")
    connect(m, st_tidal_gate, asg_vis_tidal, "Next", "Label")
    connect(m, asg_vis_tidal, proc_camp_tidal)
    connect(m, proc_camp_tidal, dec_tidal_exit)
    connect(m, dec_tidal_exit, asg_camp_done, "Next Label Yes", "Label")
    connect(m, asg_camp_done, rec_camp_stats)

    # -------------------------------------------------------------------------
    # CARD R3 (Y = 4860 .. 7340): 5 · Visitor KPI Recording & 3 Post-Gate Exit Routes
    # -------------------------------------------------------------------------
    Y_R3 = 5620
    asg_vis_ok = create_assign(
        m, "Update Visitor Counters",
        [
            ("var", "Var_Vis_Passed", "Var_Vis_Passed + 1"),
            ("var", "Var_Vis_StrollerPass", "Var_Vis_StrollerPass + (Attr_VisitorType == 2)"),
            ("var", "Var_Last_Vis_Wait", "TNOW - Attr_ArriveTime"),
        ],
        gxy(RX, Y_R3, 0.5, 0.5),
    )
    rec_vis_all = create_record_expr(m, "Record Total Visitor Wait", [("TNOW - Attr_ArriveTime", "Tally_Vis_TotalWait")], gxy(RX, Y_R3, 1.7, 0.5))
    dec_stroller_stat = create_decide_cond(m, "Is Stroller Visitor", "Attr_VisitorType == 2", gxy(RX, Y_R3, 2.9, 0.5))
    rec_stroller = create_record_expr(m, "Record Stroller Wait", [("TNOW - Attr_ArriveTime", "Tally_Stroller_Wait")], gxy(RX, Y_R3, 3.9, -0.25))

    # 统计记完后分3条真实出闸动画路径 (不影响任何等待/队长/利用率KPI!):
    dec_exit_tidal = create_decide_cond(m, "Exit via Tsinghua Rd", "Attr_ScanFail == 3", gxy(RX, Y_R3, 4.0, 0.65))
    dec_exit_left = create_decide_cond(
        m, "Exit via Straight Lane",
        "(Attr_VisitorType == 2) || (Attr_VisitorType == 3) || (Attr_ScanFail == 1)",
        gxy(RX, Y_R3, 4.0, 1.65),
    )

    st_gate_exit = create_station(m, "Exit Tsinghua Rd", "Sta_Gate_Exit", gxy(RX, Y_R3, 5.2, -0.15))
    rt_into_campus = create_route(
        m, "Walk or Bike Tsinghua Rd", "Sta_Inside_Campus",
        "(Attr_EntityKind == 2) * ((Attr_IsRework == 1) * 2.0 + (Attr_IsRework == 0) * 4.5) + (Attr_EntityKind == 1) * 4.0",
        "Seconds", gxy(RX, Y_R3, 6.3, -0.15),
    )
    st_in_campus = create_station(m, "Reached Tsinghua Rd Top", "Sta_Inside_Campus", gxy(RX, Y_R3, 7.4, -0.15))

    st_left_exit = create_station(m, "Exit Straight Lane", "Sta_Left_Exit", gxy(RX, Y_R3, 5.2, 0.85))
    rt_left_straight = create_route(m, "Glide Straight Walkway", "Sta_Left_Top", "4.5", "Seconds", gxy(RX, Y_R3, 6.3, 0.85))
    st_left_top = create_station(m, "Reached Straight Top", "Sta_Left_Top", gxy(RX, Y_R3, 7.4, 0.85))

    st_mr_exit = create_station(m, "Exit Serpentine Lane", "Sta_MR_Exit", gxy(RX, Y_R3, 5.2, 1.85))
    rt_mr_serp = create_route(m, "Weave Serpentine Exit", "Sta_MR_Top", "8.0", "Seconds", gxy(RX, Y_R3, 6.3, 1.85))
    st_mr_top = create_station(m, "Reached Serpentine Top", "Sta_MR_Top", gxy(RX, Y_R3, 7.4, 1.85))

    disp_vis_ok = create_dispose(m, "Entered Campus Done", gxy(RX, Y_R3, 8.5, 0.85))

    connect(m, proc_left, asg_vis_ok)
    connect(m, dec_scan_fail, asg_vis_ok, "Next Label No", "Label")
    connect(m, dec_tidal_exit, asg_vis_ok, "Next Label No", "Label")
    connect(m, rec_camp_stats, st_gate_exit)
    connect(m, asg_vis_ok, rec_vis_all)
    connect(m, rec_vis_all, dec_stroller_stat)
    connect(m, dec_stroller_stat, rec_stroller, "Next Label Yes", "Label")
    connect(m, rec_stroller, dec_exit_tidal)
    connect(m, dec_stroller_stat, dec_exit_tidal, "Next Label No", "Label")
    connect(m, dec_exit_tidal, st_gate_exit, "Next Label Yes", "Label")
    connect(m, dec_exit_tidal, dec_exit_left, "Next Label No", "Label")
    connect(m, dec_exit_left, st_left_exit, "Next Label Yes", "Label")
    connect(m, dec_exit_left, st_mr_exit, "Next Label No", "Label")
    connect(m, st_gate_exit, rt_into_campus, "Next", "Label")
    connect(m, st_left_exit, rt_left_straight, "Next", "Label")
    connect(m, st_mr_exit, rt_mr_serp, "Next", "Label")
    connect(m, st_in_campus, disp_vis_ok, "Next", "Label")
    connect(m, st_left_top, disp_vis_ok, "Next", "Label")
    connect(m, st_mr_top, disp_vis_ok, "Next", "Label")

    # -------------------------------------------------------------------------
    # CARD R4 (Y = 7580 .. 9950): 6 · Dynamic Tidal Controller & North Photo Queue (Isolated)
    # -------------------------------------------------------------------------
    Y_R4 = 8350
    cr_ctrl = m.Modules.Create("BasicProcess", "Create", *gxy(RX, Y_R4, 0, 0))
    cr_ctrl.SetData("Name", "Tidal Controller Tick")
    cr_ctrl.SetData("Entity Type", "Control Token")
    cr_ctrl.SetData("Interarrival Type", "Constant")
    cr_ctrl.SetData("Value", "0.5")
    cr_ctrl.SetData("Units", "Minutes")
    cr_ctrl.SetData("First Creation", "0.0")

    q_tot_expr = "(Var_Upstream_Q + NQ(South Snake Queue.Queue))"
    tidal_expr = (
        "(Ctrl_BorrowMode == 1) * 1 + "
        "(Ctrl_BorrowMode == 2) * ("
        f"({q_tot_expr} >= Ctrl_TidalOpen) * 1 + "
        f"(({q_tot_expr} > Ctrl_TidalClose) && ({q_tot_expr} < Ctrl_TidalOpen)) * Var_TidalOpen"
        ")"
    )
    asg_ctrl_tidal = create_assign(
        m, "Update Tidal Queue Snap",
        [("var", "Var_TidalOpen", tidal_expr)],
        gxy(RX, Y_R4, 1.5, 0),
    )

    cr_photo = m.Modules.Create("BasicProcess", "Create", *gxy(RX, Y_R4, 0, 1.35))
    cr_photo.SetData("Name", "North Photo Arrivals")
    cr_photo.SetData("Entity Type", "Photo Visitor")
    cr_photo.SetData("Interarrival Type", "Expression")
    cr_photo.SetData("Expression", "EXPO(8.0, 9)")
    cr_photo.SetData("Units", "Seconds")
    cr_photo.SetData("Batch Size", "1")
    cr_photo.SetData("First Creation", "0.0")

    proc_photo = create_process_sdr(m, "North Photo Queue", "Res_Photo_Spot", expr_photo, "Seconds", gxy(RX, Y_R4, 1.5, 1.35))

    connect(m, cr_ctrl, asg_ctrl_tidal)
    connect(m, asg_ctrl_tidal, disp_helpers)
    connect(m, cr_photo, proc_photo)
    connect(m, proc_photo, disp_helpers)

    # =========================================================================
    # 6. 高颜值彩色矢量清华西门 2D 动画舞台 + 实时仪表盘 + 4 个 NamedViews (Y = -3650 .. -180)
    # =========================================================================
    if add_animation:
        try:
            # 6a. DMS-12 风格两列 8 张模块化流程图卡片底框与标题横幅 (零长斜线, 一眼看懂!)
            flow_cards = [
                # (x1, y1, x2, y2, header_rgb, bg_rgb, title)
                (120,  220, 7380, 2240, rgb(102, 8, 116), rgb(250, 245, 255), "1A · INITIAL 266 BACKLOG & UPSTREAM FIFO BUFFER (150-ENTITY SAFE)"),
                (120, 2440, 7380, 4640, rgb(67, 56, 202), rgb(238, 242, 255), "1B · NON-STATIONARY ARRIVALS & SOURCE PRE-SCREEN (UNBOOKED / CAMPUS ONLY)"),
                (120, 4840, 7380, 7340, rgb(29, 78, 216), rgb(239, 246, 255), "2A · SOUTH SIDEWALK QUEUE, SHED THROAT & GUARD REJECT (DMS-12 SET+ROUTE)"),
                (120, 7540, 7380, 9960, rgb(3, 105, 161), rgb(240, 249, 255), "2B · BLUE SHED 3-GATE ROUTING, MID/RIGHT ID & REWORK -> ROUTE TO STATIONS"),
                (7760,  220, 16480, 1620, rgb(21, 128, 61),  rgb(240, 253, 244), "3 · LEFT WIDE GATE (STROLLER / LUGGAGE / MANUAL / REWORK)"),
                (7760, 1820, 16480, 4640, rgb(109, 40, 217), rgb(245, 243, 255), "4 · SOUTH ARCH CAMPUS WALK / BIKE & NON-PREEMPTIVE PRIORITY TIDAL GATE"),
                (7760, 4840, 16480, 7340, rgb(15, 118, 110), rgb(240, 253, 250), "5 · VISITOR KPI STATS & 3 POST-GATE EXIT ROUTES (TSINGHUA RD / STRAIGHT / S-BEND)"),
                (7760, 7540, 16480, 9960, rgb(51, 65, 85),   rgb(248, 250, 252), "6 · DYNAMIC TIDAL HYSTERESIS CONTROLLER (40/15) & NORTH PHOTO QUEUE (ISOLATED)"),
            ]
            for cx1, cy1, cx2, cy2, hcol, bcol, title in flow_cards:
                # 透明线框 (brush=0) 避免遮挡底层已生成的流程图模块，仅顶栏填色作标题条!
                draw_box(m, cx1, cy1, cx2, cy2, None, hcol, lw=3, brush=0)
                draw_box(m, cx1, cy1, cx2, cy1 + 185, hcol, hcol, lw=1)
                draw_text(m, cx1 + 110, cy1 + 135, title, size=82, bold=True, color=rgb(255, 255, 255))

            # 6b. 顶部清华紫主标题横幅 (带阴影 + 金框场景徽章 + 清晰快捷键提示)
            draw_box(m, 45, -3595, 10845, -3215, rgb(30, 41, 59), rgb(30, 41, 59), lw=1)
            draw_box(m, 10, -3630, 10810, -3250, rgb(102, 8, 116), rgb(74, 4, 78), lw=3)
            draw_text(m, 130, -3455, "TSINGHUA UNIVERSITY WEST GATE · LIVE 2D SIMULATION", size=98, bold=True, color=rgb(255, 255, 255))
            draw_text(m, 130, -3300, "Hotkeys:  [1] 2D Stage   |   [2] KPI Dashboard   |   [3] Combined View   |   [4] Flowchart Logic", size=54, bold=True, color=rgb(233, 213, 255))
            # 右侧金色场景徽章 (饱满居中大字)
            draw_box(m, 7380, -3580, 10720, -3295, rgb(74, 4, 78), rgb(253, 224, 71), lw=3)
            draw_text(m, 7560, -3375, scenario_badge, size=94, bold=True, color=rgb(253, 224, 71))

            if layout_mode == "B":
                # =============================================================
                # 方案 B: 「人站在西门外正对校门」视角 (下西上东 · 左北右南)
                # 下=中关村北大街/门外广场, 中=横向清华西门主轴(北出|中拍西门|南师生|最南蓝棚), 上=校内(北绿地|清华路|左直路+右蛇形路)
                # =============================================================
                draw_box(m, 10, -3180, 5640, -180, rgb(248, 246, 240), rgb(71, 85, 105), lw=3)

                # 最底侧 (西 · 门外): 中关村北大街横向沥青路 (Y = -385 .. -195, 路名底加同色遮罩让虚线优雅断开)
                draw_box(m, 25, -385, 5625, -195, rgb(71, 85, 105), rgb(51, 65, 85), lw=1)
                for dx in range(120, 5520, 320):
                    draw_line(m, dx, -290, dx + 160, -290, rgb(226, 232, 240), lw=2)
                draw_box(m, 1680, -345, 3890, -230, rgb(71, 85, 105), rgb(71, 85, 105), lw=1)
                draw_text(m, 1780, -262, "ZHONGGUANCUN NORTH ST.  (WEST · OUTSIDE)", size=50, bold=True, color=rgb(241, 245, 249))

                # -------------------------------------------------------------
                # 上排 (东 · 校内, Y = -3165 .. -2140): 北侧绿地 | 清华路主路(^) | 蓝棚出闸(左直路+右蛇形路)
                # -------------------------------------------------------------
                # 上左: 清华园北侧绿地与绿树 (X = 25 .. 1690)
                draw_box(m, 25, -3165, 1690, -2140, rgb(220, 252, 231), rgb(134, 239, 172), lw=2)
                draw_text(m, 160, -2215, "INSIDE TSINGHUA (NORTH LAWN)", size=52, bold=True, color=rgb(21, 128, 61))
                for tx, ty in [(180, -3040), (740, -3060), (1320, -3020), (450, -2660), (1120, -2620)]:
                    draw_ellipse(m, tx, ty, tx + 215, ty + 215, rgb(34, 197, 94), rgb(21, 128, 61), lw=2)

                # 上中: 清华路主干道 (X = 1730 .. 3640, 正对中门洞与南门洞师生道, 向上进校!)
                draw_box(m, 1730, -3165, 3640, -2140, rgb(226, 232, 240), rgb(148, 163, 184), lw=2)
                for dy in range(-3080, -2200, 210):
                    draw_line(m, 2685, dy, 2685, dy + 100, rgb(255, 255, 255), lw=2)
                draw_text(m, 1840, -2960, "TSINGHUA ROAD ^", size=58, bold=True, color=rgb(51, 65, 85))
                draw_text(m, 1840, -2840, "(Main Campus Entry)", size=44, bold=False, color=rgb(100, 116, 139))

                # 上右: 蓝棚游客过闸后的真实出闸道路 (X = 3680 .. 5625, 无绿化! 左直路给推车/行李, 右交错铁马蛇形路)
                draw_box(m, 3680, -3165, 5625, -2140, rgb(241, 245, 249), rgb(148, 163, 184), lw=2)
                draw_box(m, 3680, -3165, 5625, -3005, rgb(71, 85, 105), rgb(71, 85, 105), lw=1)
                draw_text(m, 3810, -3050, "POST-GATE VISITOR EXIT (EAST · INSIDE)", size=48, bold=True, color=rgb(255, 255, 255))

                # 上右·左条 (严格对齐下方翡翠绿左宽道 X = 3705 .. 4325): 无障碍直行通道 (婴儿车/行李箱)
                draw_box(m, 3705, -2985, 4325, -2155, rgb(236, 253, 245), rgb(21, 128, 61), lw=3)
                for dy in range(-2920, -2200, 190):
                    draw_line(m, 4015, dy, 4015, dy + 90, rgb(134, 239, 172), lw=2)
                draw_text(m, 3775, -2715, "STRAIGHT ^", size=46, bold=True, color=rgb(21, 128, 61))
                draw_text(m, 3765, -2615, "(Stroller /", size=40, bold=True, color=rgb(22, 163, 74))
                draw_text(m, 3775, -2530, "Luggage)", size=40, bold=True, color=rgb(22, 163, 74))

                # 上右·右条 (严格对齐下方中/右刷证道 X = 4355 .. 5605): 交错铁马蛇形通道
                draw_box(m, 4355, -2985, 5605, -2155, rgb(254, 249, 231), rgb(100, 116, 139), lw=2)
                draw_box(m, 4355, -2985, 5605, -2890, rgb(226, 232, 240), rgb(100, 116, 139), lw=1)
                draw_text(m, 4440, -2920, "SERPENTINE EXIT (ID) ^", size=44, bold=True, color=rgb(30, 41, 59))
                # 蛇形左右铁马边栏 + 交错横向铁马隔断 (精准对应从下往上穿行!)
                draw_line(m, 4370, -2888, 4370, -2165, rgb(71, 85, 105), lw=3)
                draw_line(m, 5590, -2888, 5590, -2165, rgb(71, 85, 105), lw=3)
                for by in (-2760, -2490, -2240):
                    draw_line(m, 4370, by, 5260, by, rgb(71, 85, 105), lw=3)
                for by in (-2625, -2365):
                    draw_line(m, 5590, by, 4700, by, rgb(71, 85, 105), lw=3)

                # -------------------------------------------------------------
                # 中排 (西门主轴 · 由左北向右南 4 段横向一字排开, Y = -2090 .. -1150)
                # -------------------------------------------------------------
                # [段 1 · 北门洞] 统一出校白色帐篷 (X = 25 .. 1085)
                draw_box(m, 25, -2090, 1085, -1150, rgb(248, 250, 252), rgb(71, 85, 105), lw=2)
                draw_box(m, 25, -2090, 1085, -1915, rgb(71, 85, 105), rgb(71, 85, 105), lw=1)
                draw_text(m, 75, -1965, "1. NORTH ARCH · EXIT", size=48, bold=True, color=rgb(255, 255, 255))
                draw_box(m, 75, -1875, 1035, -1195, rgb(255, 255, 255), rgb(100, 116, 139), lw=2)
                # 底部荧光黄出口门洞识别横条
                draw_box(m, 75, -1265, 1035, -1195, rgb(250, 204, 21), rgb(202, 138, 4), lw=1)
                draw_text(m, 220, -1580, "EXIT TENT", size=62, bold=True, color=rgb(51, 65, 85))
                draw_text(m, 165, -1440, "v Unified Out v", size=48, bold=True, color=rgb(100, 116, 139))

                # [段 2 · 中门洞核心] 正对观众的大号清华西门实景图标 + 打卡点 (P) (X = 1120 .. 2520)
                draw_box(m, 1120, -2090, 2520, -1150, rgb(255, 251, 235), rgb(180, 130, 55), lw=3)
                draw_box(m, 1120, -2090, 2520, -1915, rgb(120, 72, 24), rgb(120, 72, 24), lw=1)
                draw_text(m, 1185, -1965, "2. CENTER ARCH · WEST GATE", size=50, bold=True, color=rgb(255, 255, 255))

                # 居中大号正立面清华西门图标 (正对观众!)
                draw_box(m, 1405, -1895, 2235, -1405, rgb(255, 253, 248), rgb(180, 155, 110), lw=2)
                emblem_src = os.path.join(MODEL_DIR, "assets", "icons_bmp_arena", "icon_tsinghua_westgate.bmp")
                if os.path.exists(emblem_src):
                    im = Image.open(emblem_src).convert("RGB").resize((180, 180), Image.LANCZOS)
                    buf = io.BytesIO()
                    im.save(buf, "BMP")
                    win32clipboard.OpenClipboard()
                    win32clipboard.EmptyClipboard()
                    win32clipboard.SetClipboardData(win32clipboard.CF_DIB, buf.getvalue()[14:])
                    win32clipboard.CloseClipboard()
                    m.ActiveView.Paste(1560, -1885)
                    sel = m.ActiveView.Selection
                    if sel.Count >= 1:
                        pic_sh = sel.Item(1)
                        pic_sh.Resize(5, 2080 - pic_sh.Right, -1420 - pic_sh.Bottom)
                # 门前正中打卡点 (P, 严格对齐 X=1820 西门中轴!)
                draw_box(m, 1175, -1385, 2465, -1175, rgb(224, 242, 254), rgb(2, 132, 199), lw=2)
                draw_text(m, 1435, -1245, "P  ·  PHOTO CHECK-IN SPOT", size=54, bold=True, color=rgb(220, 38, 38))

                # [段 3 · 南门洞] 清华紫师生双闸机 (X = 2560 .. 3640, 纵向向上进清华路!)
                draw_box(m, 2560, -2090, 3640, -1150, rgb(243, 232, 255), rgb(102, 8, 116), lw=3)
                draw_box(m, 2560, -2090, 3640, -1915, rgb(102, 8, 116), rgb(102, 8, 116), lw=1)
                draw_text(m, 2610, -1965, "3. SOUTH ARCH · CAMPUS", size=48, bold=True, color=rgb(255, 255, 255))

                # 师生固定闸道 (左列, 队列起止留足人形头顶空间不碰红/绿灯!)
                draw_box(m, 2595, -1890, 3090, -1175, rgb(255, 255, 255), rgb(147, 51, 234), lw=2)
                draw_text(m, 2645, -1202, "Campus Fix", size=42, bold=True, color=rgb(88, 28, 135))
                draw_box(m, 2655, -1868, 3030, -1738, rgb(226, 232, 240), rgb(71, 85, 105), lw=2)
                m.StatusLevels.Create(2690, -1845, 2995, -1760, "NR(Res_Campus_Fixed)", 0, 2, 0, 1, rgb(34, 197, 94), rgb(30, 41, 59), rgb(239, 68, 68))
                q_cf = m.Queues.Create(2842, -1585, 2842, -1265, 1)
                q_cf.Identifier = "Campus Fixed Turnstile.Queue"

                # 潮汐共享闸道 (右列, Priority: Campus=1 > Visitor=2)
                draw_box(m, 3115, -1890, 3605, -1175, rgb(255, 247, 237), rgb(234, 88, 12), lw=2)
                draw_text(m, 3145, -1202, "Tidal(P1>2)", size=42, bold=True, color=rgb(154, 52, 18))
                draw_box(m, 3170, -1868, 3550, -1738, rgb(226, 232, 240), rgb(71, 85, 105), lw=2)
                m.StatusLevels.Create(3205, -1845, 3515, -1760, "NR(Res_Campus_Tidal)", 0, 2, 0, 1, rgb(34, 197, 94), rgb(30, 41, 59), rgb(239, 68, 68))
                q_ct = m.Queues.Create(3360, -1585, 3360, -1265, 1)
                q_ct.Identifier = "Tidal Shared Turnstile.Queue"

                # [段 4 · 最南蓝棚] 蓝色顶棚 3 游客异质闸机 (X = 3680 .. 5625, 纵向向上进直路/蛇形路!)
                draw_box(m, 3680, -2090, 5625, -1150, rgb(219, 234, 254), rgb(29, 78, 216), lw=3)
                draw_box(m, 3680, -2090, 5625, -1915, rgb(29, 78, 216), rgb(29, 78, 216), lw=1)
                draw_text(m, 3760, -1965, "4. SOUTH BLUE SHED · 3 VISITOR GATES (G/R)", size=50, bold=True, color=rgb(255, 255, 255))

                vgate_specs = [
                    (3705, 4325, rgb(220, 252, 231), rgb(22, 163, 74), "Left Wide", "(Stroller/Man)", "Left Wide Gate.Queue", "Res_Gate_Left", rgb(21, 128, 61)),
                    (4355, 4970, rgb(255, 255, 255), rgb(37, 99, 235), "Mid ID", "(Primary/Busy)", "Mid ID Turnstile.Queue", "Res_Gate_Mid", rgb(29, 78, 216)),
                    (5000, 5605, rgb(248, 250, 252), rgb(96, 165, 250), "Right ID", "(Secondary)", "Right ID Turnstile.Queue", "Res_Gate_Right", rgb(37, 99, 235)),
                ]
                for gx1, gx2, gfill, gline, glbl1, glbl2, gqname, gres, gtxtc in vgate_specs:
                    draw_box(m, gx1, -1890, gx2, -1175, gfill, gline, lw=2)
                    cx = (gx1 + gx2) // 2
                    draw_box(m, cx - 190, -1868, cx + 190, -1738, rgb(226, 232, 240), rgb(71, 85, 105), lw=2)
                    m.StatusLevels.Create(cx - 155, -1845, cx + 155, -1760, f"NR({gres})", 0, 2, 0, 1, rgb(34, 197, 94), rgb(30, 41, 59), rgb(239, 68, 68))
                    qq_a = m.Queues.Create(cx, -1585, cx, -1315, 1)
                    qq_a.Identifier = gqname
                    draw_text(m, gx1 + 65, -1248, glbl1, size=44, bold=True, color=gtxtc)
                    draw_text(m, gx1 + 55, -1188, glbl2, size=36, bold=True, color=gtxtc)

                # -------------------------------------------------------------
                # 下排 (西 · 门外广场, Y = -1105 .. -415):
                # 1. 下左(X=25..2520): 北侧拍照打卡动态队列(队尾在左->队头在右指向P) + P点忙闲灯
                # 2. 下中(X=2560..3640): 南门洞师生直行入口通道 + 5类实体图例 (彻底去掉原橙色退场区!)
                # 3. 下右左(X=3680..4335, 对齐Left Wide): 蓝棚最左侧小门退场(倒⊥队列, 队头朝下出门!)
                # 4. 下右右(X=4365..5625, 队头停在Mid ID正下方): 南侧人行道一字直排(队头在中道下方, 队尾向右!)
                # -------------------------------------------------------------
                # 1. 下左: 北侧拍照打卡动态排队广场 (X = 25 .. 2520, P圆圈严格居中正对中门洞中轴 X=1820!)
                draw_box(m, 25, -1105, 2520, -415, rgb(224, 242, 254), rgb(2, 132, 199), lw=2)
                draw_box(m, 25, -1105, 2520, -955, rgb(2, 132, 199), rgb(2, 132, 199), lw=1)
                draw_text(m, 85, -995, "NORTH PHOTO QUEUE -> CENTER ARCH (P)  [Live]", size=48, bold=True, color=rgb(255, 255, 255))

                draw_box(m, 65, -925, 1480, -450, rgb(255, 255, 255), rgb(56, 189, 248), lw=2)
                draw_text(m, 95, -870, "<- TAIL (North)    Live Photo Queue ->   HEAD ->", size=36, bold=True, color=rgb(3, 105, 161))
                # 真正运行的北侧拍照动态队列: 队头在右 (1425, 紧指正中P圆圈), 队尾在左 (120)
                q_photo = m.Queues.Create(1425, -670, 120, -670, 1)
                q_photo.Identifier = "North Photo Queue.Queue"
                draw_box(m, 65, -520, 1480, -450, rgb(240, 249, 255), rgb(125, 211, 252), lw=1)
                draw_text(m, 105, -472, "Measured Stay: WEIB(7.99, 3.81)s | Isolated", size=36, bold=True, color=rgb(2, 132, 199))

                # 打卡点 P 圆心区 + 实时拍照忙闲灯: 精确居中在 X = 1820 (正对正上方清华西门正中券洞!)
                draw_ellipse(m, 1530, -925, 2110, -545, rgb(186, 230, 253), rgb(14, 165, 233), lw=2)
                draw_ellipse(m, 1630, -860, 2010, -610, rgb(224, 242, 254), rgb(2, 132, 199), lw=2)
                draw_text(m, 1775, -720, "P", size=88, bold=True, color=rgb(220, 38, 38))
                draw_text(m, 1705, -640, "PHOTO SPOT", size=34, bold=True, color=rgb(3, 105, 161))
                draw_box(m, 1580, -525, 2060, -445, rgb(226, 232, 240), rgb(71, 85, 105), lw=2)
                m.StatusLevels.Create(1610, -510, 2030, -460, "NR(Res_Photo_Spot)", 0, 2, 0, 1, rgb(34, 197, 94), rgb(30, 41, 59), rgb(239, 68, 68))
                # 右侧留白处标明面向中门洞
                draw_text(m, 2160, -730, "^ Face Gate", size=38, bold=True, color=rgb(2, 132, 199))
                draw_text(m, 2170, -650, "Center Arch", size=36, bold=False, color=rgb(3, 105, 161))

                # 2. 下中: 南门洞师生直行入口通道 + 5类实体图例 (X = 2560 .. 3640, 位于3.SOUTH ARCH正下方!)
                draw_box(m, 2560, -1105, 3640, -415, rgb(250, 245, 255), rgb(147, 51, 234), lw=2)
                draw_box(m, 2560, -1105, 3640, -955, rgb(126, 34, 206), rgb(126, 34, 206), lw=1)
                draw_text(m, 2635, -995, "CAMPUS DIRECT ENTRY ^", size=46, bold=True, color=rgb(255, 255, 255))

                draw_box(m, 2595, -925, 3605, -720, rgb(255, 255, 255), rgb(192, 132, 252), lw=2)
                draw_text(m, 2675, -845, "^ Walk & Bike Direct ^", size=44, bold=True, color=rgb(102, 8, 116))
                draw_text(m, 2690, -762, "(To South Arch Gates)", size=38, bold=False, color=rgb(126, 34, 206))

                # 6类矢量角色图例卡 (紧凑3行, 零遮挡)
                draw_box(m, 2595, -695, 3605, -435, rgb(255, 255, 255), rgb(148, 163, 184), lw=2)
                draw_text(m, 2630, -630, "Blue Pack = Normal | Stroller = Wide", size=35, bold=True, color=rgb(30, 41, 59))
                draw_text(m, 2630, -545, "Red ! = Unbooked | Purple = Walk/Bike", size=35, bold=True, color=rgb(102, 8, 116))
                draw_text(m, 2630, -460, "Camera = North Photo Queue (P)", size=35, bold=True, color=rgb(2, 132, 199))

                # 3. 下右左: 蓝棚最左侧小门退场口 (X = 3680 .. 4335, 严格对齐正上方 Left Wide!)
                draw_box(m, 3680, -1105, 4335, -415, rgb(255, 251, 235), rgb(217, 119, 6), lw=2)
                draw_box(m, 3680, -1105, 4335, -955, rgb(180, 83, 9), rgb(180, 83, 9), lw=1)
                draw_text(m, 3725, -995, "SIDE EXIT DOOR v", size=42, bold=True, color=rgb(255, 255, 255))

                draw_box(m, 3705, -925, 4310, -435, rgb(255, 255, 255), rgb(217, 119, 6), lw=2)
                # 倒「⊥」纵向退场队列: 队头在下 (4005, -555) 指着小门出口, 队尾在上 (4005, -895) 承接蓝棚内退回人员!
                q_rej = m.Queues.Create(4005, -555, 4005, -895, 1)
                q_rej.Identifier = "Shed Guard Inquiry.Queue"
                # 右上角紧凑核验忙闲灯
                m.StatusLevels.Create(4115, -905, 4285, -830, "NR(Res_Guard_Check)", 0, 2, 0, 1, rgb(34, 197, 94), rgb(120, 53, 15), rgb(245, 158, 11))
                # 底部小门出口横条
                draw_box(m, 3725, -515, 4290, -445, rgb(254, 243, 199), rgb(217, 119, 6), lw=2)
                draw_text(m, 3755, -468, "v Unbooked/Campus v", size=34, bold=True, color=rgb(180, 83, 9))

                # 4. 下右右: 南侧人行道一字直排队列 (X = 4365 .. 5625, 队头精准停在 Mid ID 正下方, 队尾向右延伸!)
                draw_box(m, 4365, -1105, 5625, -415, rgb(254, 249, 231), rgb(29, 78, 216), lw=2)
                draw_box(m, 4365, -1105, 5625, -955, rgb(29, 78, 216), rgb(29, 78, 216), lw=1)
                draw_text(m, 4420, -995, "SOUTH SIDEWALK · STRAIGHT QUEUE", size=42, bold=True, color=rgb(255, 255, 255))

                draw_box(m, 4395, -925, 5595, -545, rgb(255, 255, 255), rgb(59, 130, 246), lw=2)
                draw_text(m, 4430, -870, "<- HEAD (Mid ID ^)        TAIL ->", size=38, bold=True, color=rgb(29, 78, 216))
                # 精准还原红线: 队头停在 Mid ID 正下方 (4515), 队尾向右 (5545) 沿人行道直线延伸!
                q_snake = m.Queues.Create(4515, -670, 5545, -670, 1)
                q_snake.Identifier = "South Snake Queue.Queue"

                draw_box(m, 4395, -520, 5595, -432, rgb(241, 245, 249), rgb(148, 163, 184), lw=1)
                draw_text(m, 4445, -462, "Straight Sidewalk Line -> Default Mid ID", size=36, bold=True, color=rgb(51, 65, 85))

                # 6 条真实动态路径 (3 条出闸路径 + 3 条 DMS-12 站间转场步行路径!):
                st_coords = {
                    "Sta_Gate_Exit":     (2840, -2170),
                    "Sta_Inside_Campus": (2840, -3110),
                    "Sta_Left_Exit":     (4015, -2175),
                    "Sta_Left_Top":      (4015, -2945),
                    "Sta_MR_Exit":       (5425, -2175),
                    "Sta_MR_Top":        (5425, -2825),
                    # DMS-12 站间转场站点 (蓝棚分流口 -> 潮汐道 / 左宽道 / 师生直行入口)
                    "Sta_Shed_Split":    (4660, -1180),
                    "Sta_Tidal_Gate":    (3360, -1210),
                    "Sta_Left_Wide":     (4015, -1210),
                    "Sta_Campus_Entry":  (2842, -1045),
                }
                st_objs = {}
                for sname, (sx, sy) in st_coords.items():
                    so = m.Stations.Create(sx, sy)
                    so.Identifier = sname
                    st_objs[sname] = so
                # 1) 清华路主路 (师生步行4.5s / 自行车2.0s / 潮汐游客4.0s)
                rt_camp = m.Routes.Create(st_objs["Sta_Gate_Exit"], st_objs["Sta_Inside_Campus"], False, False)
                style_shape(m, rt_camp.shape, line_col=rgb(102, 8, 116), lw=2)
                # 2) 翡翠绿无障碍直行道 (婴儿车 / 行李箱 / 人工道)
                rt_left = m.Routes.Create(st_objs["Sta_Left_Exit"], st_objs["Sta_Left_Top"], False, False)
                style_shape(m, rt_left.shape, line_col=rgb(22, 163, 74), lw=2)
                # 3) 中/右刷证道交错铁马 S 形多折线弯道 (严格用 VT_ARRAY | VT_I4 穿过全部5道铁马开口!)
                serp_xs = win32com.client.VARIANT(
                    pythoncom.VT_ARRAY | pythoncom.VT_I4,
                    [5425, 4535, 4535, 5425, 5425, 4535, 4535, 5425],
                )
                serp_ys = win32com.client.VARIANT(
                    pythoncom.VT_ARRAY | pythoncom.VT_I4,
                    [-2302, -2302, -2428, -2428, -2558, -2558, -2692, -2692],
                )
                rt_serp = m.Routes.Create(st_objs["Sta_MR_Exit"], st_objs["Sta_MR_Top"], False, False, serp_xs, serp_ys)
                style_shape(m, rt_serp.shape, line_col=rgb(37, 99, 235), lw=2)
                # 4) 蓝棚 -> 潮汐道步行转场 (橙色)
                rt_to_td = m.Routes.Create(st_objs["Sta_Shed_Split"], st_objs["Sta_Tidal_Gate"], False, False)
                style_shape(m, rt_to_td.shape, line_col=rgb(234, 88, 12), lw=2)
                # 5) 蓝棚 -> 左宽道横移/返工 (翡翠绿)
                rt_to_lw = m.Routes.Create(st_objs["Sta_Shed_Split"], st_objs["Sta_Left_Wide"], False, False)
                style_shape(m, rt_to_lw.shape, line_col=rgb(22, 163, 74), lw=2)
                # 6) 蓝棚劝退误排师生 -> 南门洞师生直行入口 (清华紫)
                rt_to_cp = m.Routes.Create(st_objs["Sta_Shed_Split"], st_objs["Sta_Campus_Entry"], False, False)
                style_shape(m, rt_to_cp.shape, line_col=rgb(147, 51, 234), lw=2)
            else:
                # =============================================================
                # 方案 A: 左西右东水平流线 + 放大居中正立面清华西门图标 (X = 10 .. 5640, Y = -3180 .. -180)
                # =============================================================
                draw_box(m, 10, -3180, 5640, -180, rgb(248, 246, 240), rgb(71, 85, 105), lw=3)

                # 远西: 中关村北大街沥青路
                draw_box(m, 25, -3165, 265, -195, rgb(71, 85, 105), rgb(51, 65, 85), lw=1)
                for dy in range(-3060, -240, 260):
                    draw_line(m, 145, dy, 145, dy + 130, rgb(226, 232, 240), lw=2)
                draw_text(m, 38, -1620, "ROAD", size=54, bold=True, color=rgb(226, 232, 240))

                # 东侧校园内 (X = 4540 .. 5625): 北绿地 + 中清华路 + 南蓝棚出闸(直路+蛇形路)
                draw_box(m, 4540, -3165, 5625, -2140, rgb(220, 252, 231), rgb(134, 239, 172), lw=2)
                draw_text(m, 4635, -2210, "INSIDE TSINGHUA", size=56, bold=True, color=rgb(21, 128, 61))
                for tx, ty in [(4690, -3040), (5220, -3020), (4930, -2710), (5330, -2620)]:
                    draw_ellipse(m, tx, ty, tx + 205, ty + 205, rgb(34, 197, 94), rgb(21, 128, 61), lw=2)

                draw_box(m, 4540, -2085, 5625, -1210, rgb(226, 232, 240), rgb(148, 163, 184), lw=2)
                for dx in range(4600, 5540, 220):
                    draw_line(m, dx, -1648, dx + 110, -1648, rgb(255, 255, 255), lw=2)
                draw_text(m, 4645, -1935, "TSINGHUA ROAD ->", size=54, bold=True, color=rgb(51, 65, 85))
                draw_text(m, 4675, -1315, "(Main Campus Entry)", size=44, bold=False, color=rgb(100, 116, 139))

                draw_box(m, 4540, -1160, 5625, -240, rgb(241, 245, 249), rgb(148, 163, 184), lw=2)
                draw_box(m, 4540, -1160, 5625, -985, rgb(71, 85, 105), rgb(71, 85, 105), lw=1)
                draw_text(m, 4595, -1035, "POST-GATE VISITOR EXIT", size=48, bold=True, color=rgb(255, 255, 255))

                draw_box(m, 4555, -960, 5610, -735, rgb(236, 253, 245), rgb(21, 128, 61), lw=3)
                for dx in range(4610, 5550, 210):
                    draw_line(m, dx, -848, dx + 100, -848, rgb(134, 239, 172), lw=2)
                draw_text(m, 4595, -892, "STRAIGHT WALKWAY ->", size=44, bold=True, color=rgb(21, 128, 61))
                draw_text(m, 4645, -762, "(Stroller & Luggage)", size=40, bold=True, color=rgb(22, 163, 74))

                draw_box(m, 4555, -720, 5610, -255, rgb(254, 249, 231), rgb(100, 116, 139), lw=2)
                draw_box(m, 4555, -720, 5610, -640, rgb(226, 232, 240), rgb(100, 116, 139), lw=1)
                draw_text(m, 4595, -662, "SERPENTINE EXIT (ID) ->", size=40, bold=True, color=rgb(30, 41, 59))
                draw_line(m, 4565, -638, 5600, -638, rgb(71, 85, 105), lw=3)
                draw_line(m, 4565, -262, 5600, -262, rgb(71, 85, 105), lw=3)
                for bx in (4730, 5090, 5450):
                    draw_line(m, bx, -638, bx, -385, rgb(71, 85, 105), lw=3)
                for bx in (4910, 5270):
                    draw_line(m, bx, -262, bx, -515, rgb(71, 85, 105), lw=3)

                # 西侧北半: 北侧拍照打卡排队广场
                draw_box(m, 330, -3120, 2360, -2140, rgb(224, 242, 254), rgb(2, 132, 199), lw=2)
                draw_box(m, 330, -3120, 2360, -2945, rgb(2, 132, 199), rgb(2, 132, 199), lw=1)
                draw_text(m, 395, -2995, "NORTH PHOTO QUEUE -> CENTER ARCH (P)", size=52, bold=True, color=rgb(255, 255, 255))
                draw_box(m, 385, -2895, 1520, -2195, rgb(240, 249, 255), rgb(56, 189, 248), lw=2)
                for py in (-2750, -2550, -2350):
                    draw_line(m, 440, py, 1465, py, rgb(125, 211, 252), lw=2)
                draw_text(m, 445, -2795, "Photo Queue from North", size=46, bold=True, color=rgb(3, 105, 161))
                draw_text(m, 445, -2605, "Separated from Visitor Line", size=40, bold=False, color=rgb(2, 132, 199))
                draw_text(m, 445, -2260, "Walk South-East to P ->", size=44, bold=True, color=rgb(3, 105, 161))
                draw_ellipse(m, 1600, -2875, 2300, -2185, rgb(186, 230, 253), rgb(14, 165, 233), lw=2)
                draw_ellipse(m, 1710, -2765, 2190, -2295, rgb(224, 242, 254), rgb(2, 132, 199), lw=2)
                draw_text(m, 1905, -2535, "P", size=96, bold=True, color=rgb(220, 38, 38))
                draw_text(m, 1785, -2395, "PHOTO SPOT", size=40, bold=True, color=rgb(3, 105, 161))

                # 门体中轴 (段 1 · 北门洞出口)
                draw_box(m, 2440, -3120, 4480, -2725, rgb(248, 250, 252), rgb(71, 85, 105), lw=2)
                draw_box(m, 2440, -3120, 4480, -2975, rgb(71, 85, 105), rgb(71, 85, 105), lw=1)
                draw_text(m, 2510, -3015, "1. NORTH ARCH · UNIFIED EXIT", size=50, bold=True, color=rgb(255, 255, 255))
                draw_box(m, 2510, -2950, 4415, -2750, rgb(255, 255, 255), rgb(100, 116, 139), lw=2)
                draw_box(m, 2510, -2950, 2575, -2750, rgb(250, 204, 21), rgb(202, 138, 4), lw=1)
                draw_text(m, 2655, -2818, "<- EXIT TENT   (Campus & Visitors Out)", size=50, bold=True, color=rgb(51, 65, 85))

                # 门体中轴 (段 2 · 中门洞: 清华西门正立面图标放大居中放在正中央!)
                draw_box(m, 2440, -2690, 4480, -2120, rgb(255, 251, 235), rgb(180, 130, 55), lw=3)
                draw_box(m, 2440, -2690, 4480, -2535, rgb(120, 72, 24), rgb(120, 72, 24), lw=1)
                draw_text(m, 2510, -2575, "2. CENTER ARCH · TSINGHUA WEST GATE & PHOTO (P)", size=46, bold=True, color=rgb(255, 255, 255))

                # 左侧打卡点 P
                draw_box(m, 2480, -2510, 3040, -2145, rgb(224, 242, 254), rgb(2, 132, 199), lw=2)
                draw_text(m, 2705, -2345, "P", size=92, bold=True, color=rgb(220, 38, 38))
                draw_text(m, 2540, -2205, "PHOTO SPOT", size=42, bold=True, color=rgb(3, 105, 161))

                # 正中央放大暖石框清华西门图标 (居中核心视觉锚点!)
                draw_box(m, 3085, -2515, 3835, -2140, rgb(255, 253, 248), rgb(180, 155, 110), lw=2)
                emblem_src = os.path.join(MODEL_DIR, "assets", "icons_bmp_arena", "icon_tsinghua_westgate.bmp")
                if os.path.exists(emblem_src):
                    im = Image.open(emblem_src).convert("RGB").resize((180, 180), Image.LANCZOS)
                    buf = io.BytesIO()
                    im.save(buf, "BMP")
                    win32clipboard.OpenClipboard()
                    win32clipboard.EmptyClipboard()
                    win32clipboard.SetClipboardData(win32clipboard.CF_DIB, buf.getvalue()[14:])
                    win32clipboard.CloseClipboard()
                    m.ActiveView.Paste(3245, -2505)
                    sel = m.ActiveView.Selection
                    if sel.Count >= 1:
                        pic_sh = sel.Item(1)
                        pic_sh.Resize(5, 3675 - pic_sh.Right, -2205 - pic_sh.Bottom)
                draw_text(m, 3175, -2155, "TSINGHUA WEST GATE", size=44, bold=True, color=rgb(102, 8, 116))

                # 右侧三门洞功能索引卡
                draw_box(m, 3875, -2510, 4440, -2145, rgb(255, 255, 255), rgb(148, 163, 184), lw=2)
                draw_text(m, 3915, -2430, "ARCH GUIDE", size=42, bold=True, color=rgb(30, 41, 59))
                draw_text(m, 3915, -2345, "N : Exit Tent", size=38, bold=True, color=rgb(71, 85, 105))
                draw_text(m, 3915, -2265, "C : Photo (P)", size=38, bold=True, color=rgb(220, 38, 38))
                draw_text(m, 3915, -2185, "S : Campus", size=38, bold=True, color=rgb(102, 8, 116))

                # 段 3 · 南门洞师生通道
                draw_box(m, 2440, -2085, 4480, -1210, rgb(243, 232, 255), rgb(102, 8, 116), lw=3)
                draw_box(m, 2440, -2085, 4480, -1905, rgb(102, 8, 116), rgb(102, 8, 116), lw=1)
                draw_text(m, 2510, -1950, "3. SOUTH ARCH · CAMPUS (Walk + Bike)", size=52, bold=True, color=rgb(255, 255, 255))

                draw_box(m, 2520, -1860, 4410, -1575, rgb(255, 255, 255), rgb(147, 51, 234), lw=1)
                draw_text(m, 2560, -1770, "Campus Fixed Gate (Walk & Bike)", size=50, bold=True, color=rgb(88, 28, 135))
                q_cf = m.Queues.Create(3980, -1655, 2585, -1655, 1)
                q_cf.Identifier = "Campus Fixed Turnstile.Queue"
                draw_box(m, 4040, -1815, 4370, -1610, rgb(226, 232, 240), rgb(71, 85, 105), lw=2)
                lv_cf = m.StatusLevels.Create(4080, -1780, 4330, -1645, "NR(Res_Campus_Fixed)", 0, 2, 0, 1, rgb(34, 197, 94), rgb(30, 41, 59), rgb(239, 68, 68))

                draw_box(m, 2520, -1535, 4410, -1245, rgb(255, 247, 237), rgb(234, 88, 12), lw=2)
                draw_text(m, 2560, -1445, "Tidal Shared [Priority: Campus=1 > Visitor=2]", size=46, bold=True, color=rgb(154, 52, 18))
                q_ct = m.Queues.Create(3980, -1330, 2585, -1330, 1)
                q_ct.Identifier = "Tidal Shared Turnstile.Queue"
                draw_box(m, 4040, -1490, 4370, -1285, rgb(226, 232, 240), rgb(71, 85, 105), lw=2)
                lv_ct = m.StatusLevels.Create(4080, -1455, 4330, -1320, "NR(Res_Campus_Tidal)", 0, 2, 0, 1, rgb(34, 197, 94), rgb(30, 41, 59), rgb(239, 68, 68))

                # 西侧南半: 南侧人行道蛇形铁马排队场 + 棚口保安岗
                draw_box(m, 330, -2085, 2360, -240, rgb(254, 249, 231), rgb(217, 119, 6), lw=2)
                draw_box(m, 330, -2085, 2360, -1905, rgb(29, 78, 216), rgb(29, 78, 216), lw=1)
                draw_text(m, 400, -1950, "SOUTH SIDEWALK · VISITOR SNAKE QUEUE", size=56, bold=True, color=rgb(255, 255, 255))

                for rail_y in (-1500, -900, -700):
                    draw_line(m, 410, rail_y, 2280, rail_y, rgb(203, 213, 225), lw=2)
                draw_box(m, 395, -1425, 2300, -965, rgb(255, 255, 255), rgb(59, 130, 246), lw=2)
                draw_text(m, 435, -1350, "Active Front Snake Queue (45 Animated + Upstream)", size=48, bold=True, color=rgb(29, 78, 216))
                q_snake = m.Queues.Create(2220, -1095, 455, -1095, 1)
                q_snake.Identifier = "South Snake Queue.Queue"

                draw_box(m, 395, -605, 2300, -300, rgb(255, 255, 255), rgb(148, 163, 184), lw=2)
                draw_text(m, 435, -485, "Legend:  Person = Normal Visitor   |   Green = Stroller", size=46, bold=True, color=rgb(30, 41, 59))
                draw_text(m, 435, -365, "         Red = Unbooked/Redirect   |   Yellow = Campus", size=46, bold=True, color=rgb(71, 85, 105))

                draw_box(m, 1735, -1850, 2325, -1580, rgb(254, 243, 199), rgb(217, 119, 6), lw=2)
                draw_text(m, 1780, -1768, "SHED GUARD", size=46, bold=True, color=rgb(180, 83, 9))
                q_rej = m.Queues.Create(2020, -1655, 1765, -1655, 1)
                q_rej.Identifier = "Shed Guard Inquiry.Queue"
                lv_gd = m.StatusLevels.Create(2075, -1735, 2295, -1618, "NR(Res_Guard_Check)", 0, 2, 0, 1, rgb(34, 197, 94), rgb(120, 53, 15), rgb(245, 158, 11))

                # 段 4 · 最南蓝棚 3 游客闸机
                draw_box(m, 2440, -1160, 4480, -240, rgb(219, 234, 254), rgb(29, 78, 216), lw=3)
                draw_box(m, 2440, -1160, 4480, -985, rgb(29, 78, 216), rgb(29, 78, 216), lw=1)
                draw_text(m, 2510, -1035, "4. SOUTH BLUE SHED · 3 VISITOR GATES (G/R)", size=50, bold=True, color=rgb(255, 255, 255))

                gate_specs = [
                    (-960, -735, rgb(220, 252, 231), rgb(22, 163, 74), "Left Wide (Stroller / Luggage / Manual)", "Left Wide Gate.Queue", "Res_Gate_Left", rgb(21, 128, 61)),
                    (-720, -495, rgb(255, 255, 255), rgb(37, 99, 235), "Mid ID Turnstile (Primary / Busy)", "Mid ID Turnstile.Queue", "Res_Gate_Mid", rgb(29, 78, 216)),
                    (-480, -260, rgb(248, 250, 252), rgb(96, 165, 250), "Right ID Turnstile (Secondary)", "Right ID Turnstile.Queue", "Res_Gate_Right", rgb(37, 99, 235)),
                ]
                for gy1, gy2, gfill, gline, glbl, gqname, gres, gtxtc in gate_specs:
                    draw_box(m, 2520, gy1, 4410, gy2, gfill, gline, lw=2)
                    draw_text(m, 2560, gy1 + 56, glbl, size=48, bold=True, color=gtxtc)
                    mid_y = (gy1 + gy2) // 2 + 48
                    qq_a = m.Queues.Create(3980, mid_y, 2585, mid_y, 1)
                    qq_a.Identifier = gqname
                    draw_box(m, 4040, gy1 + 24, 4370, gy2 - 20, rgb(226, 232, 240), rgb(71, 85, 105), lw=2)
                    m.StatusLevels.Create(4080, gy1 + 48, 4330, gy2 - 42, f"NR({gres})", 0, 2, 0, 1, rgb(34, 197, 94), rgb(30, 41, 59), rgb(239, 68, 68))

                st_coords = {
                    "Sta_Gate_Exit":     (4505, -1648),
                    "Sta_Inside_Campus": (5515, -1648),
                    "Sta_Left_Exit":     (4505, -848),
                    "Sta_Left_Top":      (5515, -848),
                    "Sta_MR_Exit":       (4505, -450),
                    "Sta_MR_Top":        (5515, -450),
                }
                st_objs = {}
                for sname, (sx, sy) in st_coords.items():
                    so = m.Stations.Create(sx, sy)
                    so.Identifier = sname
                    st_objs[sname] = so
                rt_sh = m.Routes.Create(st_objs["Sta_Gate_Exit"], st_objs["Sta_Inside_Campus"], False, False)
                style_shape(m, rt_sh.shape, line_col=rgb(102, 8, 116), lw=2)
                rt_l = m.Routes.Create(st_objs["Sta_Left_Exit"], st_objs["Sta_Left_Top"], False, False)
                style_shape(m, rt_l.shape, line_col=rgb(22, 163, 74), lw=2)
                rt_r = m.Routes.Create(st_objs["Sta_MR_Exit"], st_objs["Sta_MR_Top"], False, False)
                style_shape(m, rt_r.shape, line_col=rgb(37, 99, 235), lw=2)

            # =================================================================
            # 右半区: 高颜值实时数据监控大屏 (X = 5740 .. 10810, Y = -3180 .. -180)
            # =================================================================
            draw_box(m, 5740, -3180, 10810, -180, rgb(248, 250, 252), rgb(71, 85, 105), lw=3)
            draw_box(m, 5740, -3180, 10810, -2980, rgb(30, 41, 59), rgb(30, 41, 59), lw=1)
            draw_text(m, 5860, -3040, "REAL-TIME ANALYTICS & KPI DASHBOARD (13:00 - 14:30)", size=64, bold=True, color=rgb(255, 255, 255))

            # 顶部时钟 + 潮汐状态大灯 + 7 张核心数字卡
            clk = m.StatusClocks.Create(5840, -2930, 6920, -2530, True, True, 60, 13, 0, 0, rgb(30, 58, 138), rgb(30, 58, 138), rgb(253, 224, 71))
            clk.UseTitle = True
            clk.TitleText = "West Gate Sim Clock"

            lv_tidal_big = m.StatusLevels.Create(7020, -2930, 7880, -2530, "Var_TidalOpen", 0, 2, 0, 1, rgb(226, 232, 240), rgb(102, 8, 116), rgb(234, 88, 12))
            lv_tidal_big.UseTitle = True
            lv_tidal_big.TitleText = "Tidal Mode (Off / ON)"

            kpi_cards = [
                (7980, -2930, 8860, -2530, "Var_Upstream_Q + NQ(South Snake Queue.Queue)", "###0", "Sidewalk Queue (Ppl)", rgb(220, 38, 38)),
                (8940, -2930, 9820, -2530, "Var_Vis_Passed", "####0", "Visitors Entered", rgb(22, 163, 74)),
                (9900, -2930, 10720, -2530, "Var_Campus_Passed", "####0", "Campus Entered", rgb(102, 8, 116)),
                (5840, -2455, 6920, -2115, "Var_Vis_StrollerPass", "###0", "Strollers Passed", rgb(21, 128, 61)),
                (7020, -2455, 8080, -2115, "Var_Vis_Rejected", "###0", "Rejected / Redirect", rgb(220, 38, 38)),
                (8180, -2455, 9280, -2115, "Var_Vis_UsedTidal", "###0", "Visitors via Tidal", rgb(234, 88, 12)),
                (9380, -2455, 10720, -2115, "TAVG(Tally_Vis_TotalWait)", "##0.00", "Avg Visitor Wait (min)", rgb(29, 78, 216)),
            ]
            for x1, y1, x2, y2, expr, fmt, title, col in kpi_cards:
                sv = m.StatusVariables.Create(x1, y1, x2, y2, expr, fmt, False, col, rgb(255, 255, 255), col, "Arial")
                sv.UseTitle = True
                sv.TitleText = title

            # 中排左: 实时人行道总队长面积折线图 (无 & 防下划线, 标题零截断)
            plt1 = m.StatusPlots.Create(5840, -2035, 8480, -1120, 90, True, True, 1, 0, rgb(255, 255, 255), rgb(51, 65, 85), rgb(241, 245, 249))
            plt1.UseTitle = True
            plt1.TitlePercentHeight = 14
            plt1.TitleText = "Sidewalk Queue (Blue) vs Left Gate x10 (Green)"
            plt1.AddExpression("Var_Upstream_Q + NQ(South Snake Queue.Queue)", 0, 320, 220, False, rgb(29, 78, 216))
            plt1.AddExpression("NQ(Left Wide Gate.Queue) * 10", 0, 320, 220, False, rgb(22, 163, 74))

            # 中排右: 实时游客等待时间分布直方图
            hist = m.StatusHistograms.Create(8580, -2035, 10720, -1120, "Var_Last_Vis_Wait", 0, 15, 10, False, True, 1, rgb(37, 99, 235), rgb(30, 58, 138), rgb(220, 38, 38), rgb(51, 65, 85), rgb(255, 255, 255))
            hist.UseTitle = True
            hist.TitlePercentHeight = 14
            hist.TitleText = "Visitor Wait Time Histogram (0-15 min)"

            # 下排左: 实时 3 关键闸机利用率折线图
            plt2 = m.StatusPlots.Create(5840, -1040, 8480, -255, 90, False, True, 1, 0, rgb(255, 255, 255), rgb(51, 65, 85), rgb(248, 250, 252))
            plt2.UseTitle = True
            plt2.TitlePercentHeight = 14
            plt2.TitleText = "Utilization %: Mid (Blue), Right (Cyan), Tidal (Purple)"
            plt2.AddExpression("DAVG(Res_Gate_Mid.Utilization) * 100", 0, 100, 180, False, rgb(29, 78, 216))
            plt2.AddExpression("DAVG(Res_Gate_Right.Utilization) * 100", 0, 100, 180, False, rgb(14, 165, 233))
            plt2.AddExpression("DAVG(Res_Campus_Tidal.Utilization) * 100", 0, 100, 180, False, rgb(102, 8, 116))

            # 下排右: 5 台闸机实时利用率动态进度条 + 总队长水位条 (配深蓝标题头 + 大号清晰标签!)
            draw_box(m, 8580, -1040, 10720, -255, rgb(255, 255, 255), rgb(51, 65, 85), lw=2)
            draw_box(m, 8580, -1040, 10720, -905, rgb(30, 41, 59), rgb(30, 41, 59), lw=1)
            draw_text(m, 8660, -945, "5-GATE UTILIZATION (%) & QUEUE", size=54, bold=True, color=rgb(255, 255, 255))
            util_bars = [
                (-875, "Mid ID", "DAVG(Res_Gate_Mid.Utilization) * 100", 100, rgb(29, 78, 216)),
                (-772, "Right ID", "DAVG(Res_Gate_Right.Utilization) * 100", 100, rgb(14, 165, 233)),
                (-669, "Left Wide", "DAVG(Res_Gate_Left.Utilization) * 100", 100, rgb(22, 163, 74)),
                (-566, "Camp Fix", "DAVG(Res_Campus_Fixed.Utilization) * 100", 100, rgb(102, 8, 116)),
                (-463, "Tidal Gate", "DAVG(Res_Campus_Tidal.Utilization) * 100", 100, rgb(234, 88, 12)),
                (-360, "Visitor Q", "Var_Upstream_Q + NQ(South Snake Queue.Queue)", 300, rgb(220, 38, 38)),
            ]
            for by, blbl, bexpr, bmax, bcol in util_bars:
                draw_text(m, 8640, by + 62, blbl, size=50, bold=True, color=rgb(30, 41, 59))
                m.StatusLevels.Create(9320, by, 10650, by + 76, bexpr, 0, 2, 0, bmax, rgb(241, 245, 249), rgb(100, 116, 139), bcol)

            # 6c. 4 个快捷键 NamedViews (按键盘 1 / 2 / 3 / 4 秒切视角, 精准框选无多余边白)
            m.NamedViews.Create("WestGate_2D_Stage", "1", 0, -3650, 5670, -140)
            m.NamedViews.Create("KPI_Dashboard", "2", 5710, -3650, 10850, -140)
            m.NamedViews.Create("Stage_and_Dashboard", "3", 0, -3650, 10850, -140)
            m.NamedViews.Create("Flowchart_Logic", "4", 40, 150, 16600, 10100)
        except Exception as e:
            print("  [Note] 2D animation warning:", e)

    # 刷新所有流程图模块形状上的英文可读名称，并在保存前检查学生版限额
    for idx in range(1, m.Modules.Count + 1):
        try:
            m.Modules.Item(idx).UpdateShapes()
        except Exception:
            pass
    print(f"  Built model: Modules={m.Modules.Count}, DemoLimitsExceeded={m.AreDemoLimitsExceeded}")
    if m.AreDemoLimitsExceeded:
        raise RuntimeError(f"Student Edition limits exceeded! Modules={m.Modules.Count}")

    try:
        m.ActiveView.ZoomRegion(0, -3650, 10860, -150)
    except Exception:
        m.ActiveView.ZoomAll()
    m.SaveAs(save_path)
    return m


def verify_model_on_disk(app, fp, leave_open=False):
    m2 = app.Models.Open(fp)
    m2.QuietMode = True
    m2.DisableReportDatabase = True
    m2.BatchMode = True
    m2.Go(1)
    st = m2.State
    if st != 12:
        err_p = fp.replace(".doe", ".err")
        msg = open(err_p, "r", encoding="latin1").read()[:1200] if os.path.exists(err_p) else ""
        m2.End()
        m2.Close()
        raise RuntimeError(f"{os.path.basename(fp)} failed verify: State={st}\n{msg}")
    sim = m2.SIMAN
    vis_w = sim.TallyAverage(sim.SymbolNumber("Tally_Vis_TotalWait"))
    st_w = sim.TallyAverage(sim.SymbolNumber("Tally_Stroller_Wait"))
    camp_w = sim.TallyAverage(sim.SymbolNumber("Tally_Campus_WaitSec"))
    mid_u = sim.DStatAverage(sim.SymbolNumber("Res_Gate_Mid.Utilization")) * 100.0
    right_u = sim.DStatAverage(sim.SymbolNumber("Res_Gate_Right.Utilization")) * 100.0
    tidal_u = sim.DStatAverage(sim.SymbolNumber("Res_Campus_Tidal.Utilization")) * 100.0
    print(
        f"  [PASS State=12] {os.path.basename(fp):36s} | VisWait={vis_w:4.2f}m | Stroller={st_w:4.2f}m | "
        f"CampWait={camp_w:4.1f}s | Mid={mid_u:4.1f}% | Right={right_u:4.1f}% | Tidal={tidal_u:4.1f}%"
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
    print(f"    -> Post-Save Check: Modules={m2.Modules.Count}, DemoLimitsExceeded={m2.AreDemoLimitsExceeded}")
    if leave_open:
        m2.Activate()
    else:
        m2.Close()


def derive_scenario_from_s0(app, s0_path, fp, overrides, badge, leave_open=False):
    shutil.copy2(s0_path, fp)
    m = app.Models.Open(fp)
    m.QuietMode = True
    m.DisableReportDatabase = True
    scen_stem = os.path.splitext(os.path.basename(fp))[0]
    for i in range(1, m.Modules.Count + 1):
        md = m.Modules.Item(i)
        try:
            nm = md.Data("Name")
            if nm == "Out_Vis_Wait_Avg":
                md.SetData("DOutputFile", f"{scen_stem}_vis_wait.dat")
            elif nm == "Out_Campus_Wait_Avg":
                md.SetData("DOutputFile", f"{scen_stem}_campus_wait.dat")
        except Exception:
            pass
    if badge != "SCENARIO 0 · BASELINE":
        vals = {
            "Ctrl_PreScreen": overrides.get("Ctrl_PreScreen", 0),
            "Ctrl_BorrowMode": overrides.get("Ctrl_BorrowMode", 0),
            "Ctrl_TidalOpen": overrides.get("Ctrl_TidalOpen", 40),
            "Ctrl_TidalClose": overrides.get("Ctrl_TidalClose", 15),
            "Var_TidalOpen": 1 if overrides.get("Ctrl_BorrowMode", 0) == 1 else 0,
        }
        for i in range(1, m.Modules.Count + 1):
            md = m.Modules.Item(i)
            try:
                nm = md.Data("Name")
                if nm in vals:
                    md.SetData("Initial Value(1)", str(vals[nm]))
            except Exception:
                pass
        box = m.Shapes.CreateBox(7380, -3580, 10720, -3295)
        sel = m.ActiveView.Selection
        sel.DeselectAll(); sel.Add(box)
        sel.BrushPattern = 1; sel.FillColor = rgb(74, 4, 78); sel.LineColor = rgb(253, 224, 71); sel.LineWidth = 3
        txt = m.Shapes.CreateText(7560, -3375, badge, "Arial", 94, 0, True, False, False)
        sel.DeselectAll(); sel.Add(txt); sel.TextColor = rgb(253, 224, 71)
        sel.DeselectAll()
    m.BatchMode = False
    try:
        m.ActiveView.ZoomRegion(0, -3650, 10850, -140)
    except Exception:
        m.ActiveView.ZoomAll()
    m.SaveAs(fp)
    m.Close()
    verify_model_on_disk(app, fp, leave_open=leave_open)


def main():
    t0 = time.time()
    app = win32com.client.gencache.EnsureDispatch("Arena.Application")
    app.Visible = True
    for i in range(app.Models.Count, 0, -1):
        mm = app.Models.Item(i)
        if mm.Name == "WestGate_Master_Model.doe" or mm.Name.startswith("WestGate_Option") or mm.Name.startswith("Scenario") or (mm.Name.startswith("Model") and mm.Name != "Model1"):
            if mm.State != 0:
                mm.End()
            mm.QuietMode = True
            mm.Close()

    if "--vote-pair" in sys.argv:
        vote_specs = [
            ("WestGate_OptionA_Horizontal.doe", {"Ctrl_PreScreen": 0, "Ctrl_BorrowMode": 0}, "OPTION A · WEST -> EAST", "A"),
            ("WestGate_OptionB_FrontFacing.doe", {"Ctrl_PreScreen": 0, "Ctrl_BorrowMode": 0}, "OPTION B · FRONT FACING", "B"),
        ]
        for idx, (fname, overrides, badge, lmode) in enumerate(vote_specs, start=1):
            fp = os.path.join(MODEL_DIR, fname)
            print(f"[{idx}/2] Building & verifying {fname} ({badge}, mode={lmode}) ...")
            m = build_master_model(
                app, fp, ctrl_overrides=overrides, demand_scale=1.0, n_reps=1,
                add_animation=True, scenario_badge=badge, layout_mode=lmode
            )
            m.BatchMode = False
            m.SaveAs(fp)
            m.Close()
            verify_model_on_disk(app, fp, leave_open=True)
        print(f"Both Option A & Option B built & verified cleanly in {time.time() - t0:.1f}s!")
        return

    layout_mode = "A" if "--layout-a" in sys.argv else "B"
    scenarios = [
        ("Scenario0_Baseline.doe", {"Ctrl_PreScreen": 0, "Ctrl_BorrowMode": 0}, "SCENARIO 0 · BASELINE"),
        ("Scenario1_PreScreen.doe", {"Ctrl_PreScreen": 1, "Ctrl_BorrowMode": 0}, "SCENARIO 1 · PRE-SCREEN"),
        ("Scenario2_StaticBorrow.doe", {"Ctrl_PreScreen": 0, "Ctrl_BorrowMode": 1}, "SCENARIO 2 · STATIC BORROW"),
        ("Scenario3_DynamicTidal_Priority.doe", {"Ctrl_PreScreen": 0, "Ctrl_BorrowMode": 2, "Ctrl_TidalOpen": 40, "Ctrl_TidalClose": 15}, "SCENARIO 3 · DYNAMIC TIDAL"),
        ("Scenario4_Combined_Optimal.doe", {"Ctrl_PreScreen": 1, "Ctrl_BorrowMode": 2, "Ctrl_TidalOpen": 40, "Ctrl_TidalClose": 15}, "SCENARIO 4 · OPTIMAL"),
        ("WestGate_Master_Model.doe", {"Ctrl_PreScreen": 0, "Ctrl_BorrowMode": 0}, "SCENARIO 0 · BASELINE"),
    ]
    if "--single" in sys.argv:
        scenarios = [scenarios[-1]]

    s0_fp = os.path.join(MODEL_DIR, "Scenario0_Baseline.doe")
    for idx, (fname, overrides, badge) in enumerate(scenarios, start=1):
        fp = os.path.join(MODEL_DIR, fname)
        if idx > 1 and "--single" not in sys.argv and os.path.exists(s0_fp):
            print(f"[{idx}/{len(scenarios)}] Deriving & verifying {fname} ({badge}) from Scenario0 ...")
            derive_scenario_from_s0(app, s0_fp, fp, overrides, badge, leave_open=(idx == len(scenarios)))
            continue
        print(f"[{idx}/{len(scenarios)}] Building & verifying {fname} ({badge}, mode={layout_mode}) ...")
        m = build_master_model(
            app, fp, ctrl_overrides=overrides, demand_scale=1.0, n_reps=1,
            add_animation=True, scenario_badge=badge, layout_mode=layout_mode
        )
        m.BatchMode = False
        m.SaveAs(fp)
        m.Close()
        verify_model_on_disk(app, fp, leave_open=(idx == len(scenarios)))

    print(f"All 6 polished Arena models built & verified cleanly in {time.time() - t0:.1f}s!")


if __name__ == "__main__":
    main()
