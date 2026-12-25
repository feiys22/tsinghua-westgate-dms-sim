# 清华大学西门周末排队系统仿真（DMS 2026 秋小组大作业）· 项目与 Agent 协作指南

> **最后更新**：2026-12-26
> 本文档面向本组同学及后续接手的 AI Agent，记录项目第一性原理研究框架、当前已验证的仓库资产、DMS-12 模块化升级与公平排队规则、Arena 16.20 自动化工程硬经验，以及答辩前的收尾清单。

---

**2026-12-26 正式研究报告、压力测试与双人答辩材料同步升级**　[中文报告 Word（29 页正式版）](report/清华大学西门周末排队系统仿真与优化研究报告.docx) · [Markdown](report/清华大学西门周末排队系统仿真与优化研究报告.md) · [英文答辩 PPT（10 分钟柔化版）](slides/WestGate_Defense_Ornate_Refined_EN.pptx) · [双人英文讲稿（含中文实机提醒与 12 题 Q&A）](slides/WestGate_Script_EN.docx) · [双人中文协调手册](slides/WestGate_Script_ZH.docx)。核心两份 `.doe` 模型与 31 组 930 轮结果保持不变；新增 `scripts/18_stress_test.py` 补充运行 26 组（780 轮）边界压力测试（输出 `processed_data/policy_stress.csv`，涵盖组合动态阈值 20/5 与 40/15、1.5×–2.2× 师生客流激增边界、1.0×–1.3× 非平稳随机日程游客需求冲击）。中文报告重构为 7 章 + 参考文献 + 2 附录的清华正式学术研究报告（纯黑宋体/黑体/Times New Roman、原生 Word OMML 公式、标准无底纹三线表、封面与单页自动目录、14 幅印刷级学术图）；同时基于 `officecli` 全面重制柔化圆角英文答辩 PPT 与双人接力中英文讲稿（`scripts/19`–`21`）。

## 1. 课程交付要求与关键时间节点

- **课程**：Data Modeling & Simulation Analysis（清华大学 2026 秋季学期，Term Project 占总评 **50%**）
- **原始要求文档**：`docs/DMS-Final_Project_Requirements-2026.pdf`
- **关键 DDL**：
  - **2026-12-02 前**：提交 7–8 人小组名单至助教王俊义（`junyi-wa24@mails.tsinghua.edu.cn`）
  - **2026-12-30**：**全英文小组答辩**（Group Presentation in English）
  - **2027-01-03 23:59 前**：网络学堂提交最终报告（中英文均可）、ARENA 模型文件（`.doe`）与英文 PPT
- **硬性工作区与跨机兼容约束**：
  - 本项目所有文件统一存放在本 Git 仓库根目录下；全部脚本一律使用**仓库相对路径**（基于 `__file__` 自动定位根目录），禁止硬编码任何个人本机绝对路径。
  - **严禁**向仓库目录之外写入任何代码、数据或临时文件。
  - **严禁**将 Arena 运行缓存（`*.Backup.doe`, `*.p`, `*.opw`, `*.out`, `*.dsn`, `*.err`, `*_rpt.xlsm`）提交进 Git（已由 `.gitignore` 拦截）。
- **项目可调整与双必读文档同步规范（重要）**：
  - 本仓库当前版本为阶段性可运行基线，**研究范围、系统边界、模型假设、实验方案、优化维度及交付结构均欢迎组员审阅并按需调整**（并非一成不变的终稿）。
  - **强同步铁律**：凡是对模型结构、核心参数、实验设计、优化策略、仓库目录或分工计划做出任何实质性调整，**必须同步更新 `README.md` 与 `AGENTS.md` 这两份最关键的必读文档**，确保所有组员和后续接手的 AI Agent 始终基于同一份最新事实协作。

---

## 2. 现场规则和模型假设

本版在周日 13:02:32.538 至 14:30 的观测时段内比较方案。以师生服务达标为前提，选择游客主队平均等待最短的已测方案。只保留 [WestGate_Baseline.doe](arena_model/WestGate_Baseline.doe) 和 [WestGate_Optimized.doe](arena_model/WestGate_Optimized.doe)。后者采用**提前备证、均衡引导、全时共享**。S4 现在专指单独动态共享，不能沿用旧版的方案编号和数值。

### 输入和校准

- 六份[原始 CSV](raw_data/)保持只读。周日两份队尾导出是同一批记录，采用采集者确认的校正版（13:07、13:12、13:17 为 271、243、209 人）。长队为估数，短队逐人计数。266 人初始化，无预热，按[原始批次](processed_data/visitor_arrival_replay.csv)回放 831 批 1,386 人。结伴者同时入队，分别核验。8 次弃队只用于流量核算。
- 长队时一般从上一位通过开始计时，通常已含补位。采用[原始拟合分布](processed_data/service_time_fits.csv)，不加准备延迟，不用 2.077、0.55、1.30 分段提速或减速。为兼容模板，三个旧倍率变量均置 1，服务表达式已去掉时间因子。中道、右道普通成功服务的拟合均值分别约 4.58、5.96 秒。
- [打点器](tools/清华西门仿真打点器.html)的个人跟踪未绑定入队 ID，**不参与当前选参或评分**。7 个约五分钟的窗口记录 516 人，含中右道 350 人、左道 45 人、儿童 39 人和劝离 82 人。第一个窗口跨越起点，仅保留分类信息。其余 6 窗按实际秒数统计核验完成时的通过和劝离。主队释放人数、成功入校人数与窗口处理人数各有不同口径。
- [选道校准](processed_data/policy_calibration.csv)复用同一组 11 档无倍率实验，每档 30 轮。分别以 16 个队长点、6 窗处理人数的平均绝对误差除以各自现场均值，再等权平均。0% 至 100% 每隔 10 个百分点试一档，70% 得分最低。这个值是模型中的坚持中道概率，不是实测中道通过占比。本版另测 60%、80% 两种假设，游客平均等待为 2.22、5.40 分钟，说明收益量级对基准设定敏感。
- 选道试验选定偏好后，两版都改为师生优先选空闲闸机，冻结偏好重跑。[同日对照](processed_data/policy_field_checks.csv)中队长 MAE 为 28.79 人，处理人数 MAE 为 23.47 人。13:22:42 现场估数 236 人、模拟 107.8 人，13:32:58 现场 11 人、模拟 18.3 人。[相邻快照核算](processed_data/policy_balance.csv)表明即便不用跟踪计时，13:22 至 13:33 仍隐含约 33.2 人/分钟离开主队。模型没有解释这段急降，不能将同日结果外推到所有周末。
- 周六提供师生到达、刷卡耗时和拍照背景。游客普通服务周六样本均值 9.08 秒、周日 5.30 秒，分开处理。师生 172 次短队快照为选择性记录，不能代表全天概率。刷卡计时不含排队，师生等待由模型计算。[周六交叉检查](processed_data/policy_saturday.csv)冻结周日游客服务与构成，换用 14:28:22–15:57:30 的 35 人存量及 1,282 人到达。0% 和 70% 各跑 30 轮，[17 点队长 MAE](processed_data/policy_saturday_checks.csv)分别为 5.46、4.44 人。15:10:57 实测 46 人，70% 模拟 22.8 人。这是跨日可迁移性检查，未用来重新选择参数。

### 排队和共享规则

1. 游客走同一条 FIFO 主队。中右道各含一名在检和两名等候者。每个队首位置只抽一次偏好，首位按原规则。S0 有 70% 坚持等中道空位，其余人在中道较短时选中道，等长时 70% 选中道，右道较短且中道有位时仍有 20% 选中道。模型先从主队释放，再识别免刷儿童和宽道需要，存在队首阻塞的简化。
2. 推车、行李、人工核验走宽道。普通刷证按 7/194 概率失败，转左复核另走 2.5 秒。S0、单项及未互通对照中，劝离先经小门，10% 转排师生道，其余离场。Full 和 Dynamic 假设当前闸机可以核验有效师生预约，把总概率中的 1.589% 从预约异常转至普通核验。剩余 14.301% 为无预约者（黄鸭），仅走侧门离场。保留 1,652 人总输入。10% 是[周六时间戳试算](processed_data/redirect_time_sensitivity.csv)支持的情景假设，直接师生到达率保持原值，可能与转入者重复。拍照背景独立，不占用入口通道。
3. 师生先选空闲闸机，两道均忙时选等候人数少的，等长时选固定道。第一道固定专用，第二道假设可兼容两类核验，须现场确认。共享时不预筛预约，也不提前判断谁会失败。中右各至少两人、在途游客加共享道等候总人数小于 3 时，允许需要常规核验者走共享道。师生非抢占优先，已在服务的游客不中断，关闭后已出发者仍继续。全时共享表示观测期一直开放分流资格，不代表持续有游客占用。
4. S3 和 Full 的开关阈值都为 0，控制器从零时刻起每 30 秒检查，始终允许共享。S4 和 Dynamic 达开线开启、降至关线关闭，两线间保持原状态。优化版紫色界面上的灯条显示是否允许共享，仪表盘 En route 和 In line 分别为在途游客与共享道等候人数。

## 3. 实验与解释

每组 30 轮，回放同一批到达，其他随机输入随轮次变化。师生管理目标为理想档（均值 ≤10 秒且超 30 秒比例 ≤3%）、可接受档（≤15 秒且 ≤5%）。两档为项目设定。以 30 轮均值满足可接受档为筛选条件，按游客平均等待最短选取。下表等待只计排队，游客止于队首，含随后被劝离者，初始人群只计剩余等待，期末仍排队者不计入等待均值。师生指标统计已完成者。后缀 _hw 是 95% t 置信区间半宽。

| 方案 | 游客等待 min | 师生等待 s | 师生超 30 秒 | 期末主队人数 |
|---|---:|---:|---:|---:|
| S0 现状 | 2.96 | 2.17 | 0.59% | 35.4 |
| S1 提前备证 | 2.32 | 2.34 | 0.66% | 33.2 |
| S2 均衡引导 | 1.42 | 2.25 | 0.67% | 22.1 |
| S3 全时共享 | 1.75 | 3.06 | 0.99% | 28.7 |
| S4 动态共享 T10_5 | 1.82 | 2.99 | 1.00% | 30.4 |
| Both 提醒和引导 | 1.19 | 2.19 | 0.58% | 18.4 |
| Dynamic 动态组合，预约互通 | 0.76 | 2.61 | 0.92% | 7.3 |
| Full 全时组合，预约互通 | 0.70 | 3.30 | 1.17% | 2.4 |

- S1 假设普通成功刷证缩短 10%，5%、15%、20% 的试算分别得到 2.61、2.08、1.88 分钟。S2 取消坚持中道，严格选短队，等长各半。两项均为假设，不代表已测得的干预效果。
- S4 按 Process Analyzer 控制变量矩阵设计。独立 Pan.exe 曾触发学生版 19156:BBLORK，实跑采用 Arena 16.20 COM。开启阈值 10、20、40、60、80，关闭阈值 0、5、10、15，关线必须低于开线。18 组中 10/5 的游客等待点估计最低。Dynamic 沿用该组合，没有对提醒与引导同时开启后再穷举阈值。Full 是已比较方案中的最优点估计。
- Full 比 S0 游客平均少等 2.27 分钟（95% 配对区间 2.13–2.40），降幅约 76.5%。师生平均多等 1.13 秒，实际排过队的人由 7.14 秒升至 7.90 秒。30 轮均符合可接受档，其中 29 轮达理想档。主队至核验结束的累计停留量由每轮 85.67 降至 24.86 人·小时，包含截止时未完成者已耗时间。
- Full 比 Dynamic 游客平均少等 3.76 秒，师生多等约 0.70 秒。Dynamic 平均开放 12.55% 的观察时间，开启 4.73 次。两者都假设预约互通，30 轮分别有 7,046、7,040 人次判定无预约，转排均为零。Full 的 30 轮核算为 42,163 通过、7,046 离场、279 在核验区、72 在主队，共 49,560 人次。
- Separate 是只将 Full 的预约规则恢复为分别核验的诊断对照，不参与选优。游客平均等待 0.718 分钟，每轮约 25.03 人转排。主实验加对照共 31 组，每组 30 轮。预约互通尚未实机验证，不能将人员构成和排队变化全部归因于共享。
- [汇总与控制变量](processed_data/policy_results.csv) · [930 轮明细](processed_data/policy_replications.csv) · [配对差值 A 减 B](processed_data/policy_paired.csv) · [选择结果](processed_data/policy_choice.json) · [原生数据](processed_data/policy_dat/) · [Output Analyzer 实机结果](processed_data/output_analyzer_S0_Full.png)。在 Compare Means 中选 S0 和 Full 的 vis_wait 文件，均选 Lumped，Paired-t，95%。


### 复现与文件

使用 Windows、Arena 16.20、Python、pywin32、Pillow 及 olefile。模型可直接打开，按 1–5 查看现场、仪表盘、同屏、流程和闸机。模型各演示一轮，正式统计来自批量输出。下载后运行 `python scripts/07_verify_delivery.py` 检查两份模型、62 个原生等待文件、控制矩阵和配对结果。

复用仓库中的输入、同一批次的[历史选道逐点记录](processed_data/s0_routing_checks.csv)及底图，在仓库根目录顺序运行以下命令。

```powershell
python scripts/14_global.py
python scripts/15_evaluate.py
python scripts/16_models.py
python scripts/13_s0_counts.py --saturday
python scripts/18_stress_test.py
python scripts/07_verify_delivery.py --reports
python scripts/17_make_report.py
python scripts/11_build_report_docx.py
python scripts/19_make_slide_charts_v2.py
python scripts/20_build_defense_pptx_v2.py
python scripts/21_build_defense_scripts_v2.py
```

- 14 仅在 `processed_data/_tmp_global/` 运行批量模型。程序中断且代码和输入未变时可加 `--resume`。15 用队长和窗口人数单独复核 70% 的设定，验证每轮回放、排队守恒和原生等待数据，输出 `policy_*`。16 复用现状模型的内嵌图槽，检查八项首轮统计、动画对象和学生版额度后才发布。13 的周六缓存位于 `processed_data/_tmp_counts/`。07 加 `--reports` 需要本机本次产生的输出。
- 01 是清洗与拟合来源，02、04、12 的函数由现行脚本复用。若原始输入有变化，须先重估分布和偏好，再更新基准并重跑。原来的 02、04、08、12 独立入口对应历史实验，不用于本版发布。选道旧实验的等待字段仅存档。旧的 16 组表、6 组阈值表、PPT 和讲稿仍对应旧版，不能与新版模型混算。报告图形用 Matplotlib、NumPy、SciPy，Word 编译用 python-docx。实验变化后应同步更新 Output Analyzer 截图与 scripts/policy_report.md.in 中的解读。
- [输入数据核查](processed_data/source_audit.csv) · [逐批到达](processed_data/visitor_arrival_replay.csv) · [抽测窗口](processed_data/split_windows.csv) · [预约转道试算](processed_data/redirect_time_sensitivity.csv)。底图修改时用 Playwright 与 Chromium 执行 `python scripts/render_animation_assets.py`，再执行 16。

### 转道参数的原始依据

**现状游客口拒绝后的去向**。采集者确认，误排的师生预约访客先经队首左侧小门，再去师生通道排队。小门到师生队尾估计步行 10–20 秒。游客口记录一次劝离，师生等待从加入师生队列开始，成功后只计一次师生口通过。转入和高峰共享是两种独立机制。

**周六时间戳试算**。11 月 28 日有 172 条劝离记录，人数栏均为空。师生口有 314 批步行到达，共 405 人。游客口时间戳是交涉结束时刻。若沿用动画中到小门 5 秒的假设，按结束后 15–25 秒一对一匹配，可配到 62 批。将师生到达在各自的 5 分钟段内循环错开 1–299 秒，平均仍可配到 50.06 批，错时结果的第 5 至 95 百分位为 41–64 批。假设转入一定能匹配，其他记录按错时匹配率碰巧配对，可粗算 (62 − 50.06) / (172 − 50.06) ≈ 9.8%。将步行批次按人数展开，结果为 11.7%。若直接取交涉结束后 10–20 秒，按批次仅为 4.8%。设备时钟偏差、漏记、同行人数和途经小门的时间均有不确定性。约一成只供试算，无法从时间戳识别个人或确认周日比例。

## 4. Arena 16.20 自动化建模硬经验（后续改动必读，切勿踩坑！）

1. **学生版硬限额（务必留余量）**：
   - `Module Instances <= 200`、`Siman Objects <= 300`、`Cinema Objects <= 150`、`Concurrent Entities <= 150`。
   - 正式文件共 3 个子模型，限制以 Arena 实机结果为准；每次新增模块后必须在 **运行 → 结束 → 保存** 之后检查 `m.AreDemoLimitsExceeded == False`。
   - 前 45 人动态队列 + `Sub1` 内部上游 FIFO 顺序数组（3500 行，头尾索引递增） + `0.0001 min × 266` 存量注入是防止触发 150 并发实体上限的核心机制（已通过 `1.3×` 346 人存量压测）。
2. **自定义透明 `.plb` 图标库规则**：
   - Arena 32 位渲染器在 EMF+ 中嵌入 32 位 RGBA PNG 会崩溃；必须按 `build_character_plb.py` 先量化为 **8 位透明 `GIF89a`**，再用原生 GDI+ `EmfTypeEmfPlusDual` 封装进克隆自 `General.plb` 的方形槽位（`Embedding 3/4/7/10/11/12` → 1-based `pic_idx = 3/4/12/15/16/17`）。
   - **禁止**复用 Arena 自带状态名（如 `Picture.Person`、`Picture.Green Ball`），否则 `ep.SetPicture` 会追加同名帧造成新旧图标交替闪烁；必须使用全新独立名称 `Picture.WG_*`。
3. **多折线 S 形 `Route` API 规则**：
   - `m.Routes.Create(src, dst, Rotate, Flip, xVals, yVals)` 传入普通 Python 列表会被静默忽略为直线；**必须显式包装为 `win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_I4, [...])`**。
4. **防崩溃批量生成规则**：
   - 避免在单次进程中重复 6 次剪贴板贴图；由 `16_models.py` 复制 `WestGate_Baseline.doe`、替换内嵌底图并更新控制变量。两张图的像素尺寸须相同，动画几何位于 `scripts/arena_animation.py`。
   - 任何临时新建模型的 `m.Close()` 前必须设 `m.QuietMode = True`，避免弹出阻塞模态框。
5. **随机数流隔离**：
   - 北侧拍照外生背景流使用独立流 `stream 9`（`EXPO(8.0, 9)`、`WEIB(7.990, 3.811, 9)`），保证对游客与师生 KPI 零扰动。游客口拒绝后的分流和步行用 stream 10，避免额外抽样改变中右道选择的 stream 8。
6. **DMS-12 / Submodel / Output Analyzer COM 硬规则**：
   - 向 `Submodel` 内创建模块前必须先调用 `sm.Model.Show()`，结束后切回 `m.Show()`；跨子模型跳转用 `Route → Station` 或 `Go to Label → Label` 100% 畅通，但**需要在顶层 2D 舞台显示动态队列的 `Process`（如 `North Photo Queue`）必须留在顶层**，否则 Arena 会把队列动画默认绑到子模型画布内。
   - `Assign` 使用 `Set` 换图时，必须设 `Type(k)="Other"`、`OtherName(k)="Entity.Picture"`、`Value(k)="Set_Visitor_Pics(Attr_VisitorType)"`。
   - `Statistic` 的 `DOutputFile` 必须传**纯 ASCII 相对文件名**（绝对路径含中文目录会触发 `MODVAL: Invalid ASCII value`），由脚本运行后拷贝至 `processed_data/output_analyzer_dat/`。
   - `StatusVariables.Create(..., lineColor, fillColor, textColor, font)` 中第 8 参是边框色、第 10 参才是数字文字色，切勿传反；`m.ActiveView.Paste` 前须 `DeselectAll()` 并留 `0.35s` 剪贴板缓冲防撞锁。
   - 流程图分区线框必须设透明 `brush=0`（`fill_col=None`），避免覆盖底层模块。

---

## 5. 后续交付

**2026-12-26 双人答辩材料升级版（10 分钟展示 + 5 分钟问答）**　[英文答辩 PPT（柔化圆角版）](slides/WestGate_Defense_Ornate_Refined_EN.pptx) · [双人英文讲稿（含中文实机提醒与 12 题 Q&A）](slides/WestGate_Script_EN.docx) · [双人中文协调手册](slides/WestGate_Script_ZH.docx)。10 页主讲加 6 页隐藏附录（A1–A6，第 11–16 页），采用柔化圆角浅暖底清华紫金风格并保留打点器、Arena Animate 2D 实机运行截图及 Input/Output Analyzer 原生窗口；叙事按「背景现状 → 数据采集与 Input Analyzer → 实机演示 1（Baseline）→ 基线诊断与验证 → 优化方向（Process Analyzer）→ 实机演示 2（Full Sharing）→ 优化结果与 Output Analyzer → 压力测试边界与三步落地 → 总结与 Q&A Hub」排布。上台前打开 `WestGate_Baseline.doe` 与 `WestGate_Optimized.doe`，由 **Speaker A（Slides 1–5，0:00–4:15）** 与 **Speaker B（Slides 6–10，4:15–9:30）** 以全团视角接力，总口播 **936 词**（PPT 备注与 Word 1:1 同步），穿插两段共约 2 分钟实机演示（Slide 4 Baseline ~50 s + Slide 7 Full Sharing ~60 s），内嵌中文热键 `1 2 3 4 5` 与「先加速 `>`、再放慢 `<` 切热键 5」提醒及 12 题硬核英文 Q&A（含 70% 偏置现场依据、关键假设与 780 轮数据边界）。由 `scripts/19_make_slide_charts_v2.py`、`20_build_defense_pptx_v2.py`、`21_build_defense_scripts_v2.py` 通过 `officecli` 可复现生成；原 `09`、`10` 脚本及 Markdown 讲稿对应旧版 14 页 PPT。

- [x] 已将答辩 PPT 和双人中英文讲稿全面重构并同步至 2026-12-26 最新模型与 780 轮压力测试边界（`officecli validate` 与 0-issue 检查全部通过）。
- [ ] 补充早峰独立观测（如有条件），重点核查 13:22 前后的放行变化、队长计数范围和右道空闲时间。
- [ ] 2026-12-30 完成全英文小组答辩，2027-01-03 23:59 前将最终报告（`.docx`）、两份 Arena 模型（`.doe`）与英文 PPT 提交网络学堂。
