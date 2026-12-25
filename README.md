# 清华大学西门周末入校仿真

**Balancing Visitor Queues and Campus Access at Tsinghua West Gate**

清华大学《数据建模与仿真分析》2026 秋小组项目 · 2026-12-26 更新

**2026-12-26 正式研究报告、压力测试与双人答辩材料同步升级**　[中文报告 Word（29 页正式版）](report/清华大学西门周末排队系统仿真与优化研究报告.docx) · [Markdown](report/清华大学西门周末排队系统仿真与优化研究报告.md) · [英文答辩 PPT（10 分钟柔化版）](slides/WestGate_Defense_Ornate_Refined_EN.pptx) · [双人英文讲稿（含中文实机提醒与 12 题 Q&A）](slides/WestGate_Script_EN.docx) · [双人中文协调手册](slides/WestGate_Script_ZH.docx)。两版 `.doe` 模型与 31 组主实验保持不变；新增 `scripts/18_stress_test.py` 补充 26 组（780 轮）客流压力与策略边界测试（`processed_data/policy_stress.csv`），中文报告重构为 7 章正式清华学术版，并基于 `officecli` 全面重制柔化圆角英文答辩 PPT 与双人接力讲稿（`scripts/19`–`21`）。

## 1. 打开模型

[现状基准](arena_model/WestGate_Baseline.doe) · [推荐组合](arena_model/WestGate_Optimized.doe)。在 Arena 16.20 中打开并点击 Go。

| 快捷键 | 内容 |
|---|---|
| 1 | 现场动画。左栏显示时钟、排队总人数和五行角色图例。人物只展示队列前段，门柱间短条表示忙闲 |
| 2 | 实时队长、累计入校游客、时钟与队长历史。下方依次为游客平均等待（分钟）、师生平均等待（秒）、师生等待超过 30 秒的比例 |
| 3 | 动画和指标同屏 |
| 4 | 逻辑全览。下方三个子模型管理排队缓冲、出口统计与共享控制 |
| 5 | 五个闸机、转左复核及小门去向特写 |

按 `5` 放大闸机区。红线表示离场。仅现状中持师生预约的误排访客沿橙线转道。[查看早期现状截图](report/figures/arena_gate_detail.png)

在 Variable 表调整参数后，重新运行。场景标题标记原始文件，手动改参后保持不变。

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

## 4. 交付进度

**2026-12-26 双人答辩材料升级版（10 分钟展示 + 5 分钟问答）**　[英文答辩 PPT（柔化圆角版）](slides/WestGate_Defense_Ornate_Refined_EN.pptx) · [双人英文讲稿（含中文实机提醒与 12 题 Q&A）](slides/WestGate_Script_EN.docx) · [双人中文协调手册](slides/WestGate_Script_ZH.docx)。
- **PPT 设计与结构**：10 页主讲 + 6 页隐藏附录（A1–A6，第 11–16 页），采用柔和浅暖底圆角清华紫金风格，完整保留手机三端打点器、Arena Animate 2D 实机运行图、Input Analyzer 与 Output Analyzer 原生窗口；叙事按「背景现状 → 数据采集与 Input Analyzer → 实机演示 1（Baseline）→ 基线诊断与验证 → 优化方向（Process Analyzer）→ 实机演示 2（Full Sharing）→ 优化结果与 Output Analyzer → 压力测试边界与三步落地 → 总结与 Q&A Hub」展开；正文页脚与第 10 页支持点击跳转附录 A1–A6，右上角 `← Back` 回原页、`Q&A Hub` 回第 10 页。
- **双人分工与实机演示**：全团视角重写，由 **Speaker A（第 1–5 页，0:00–4:15）** 与 **Speaker B（第 6–10 页，4:15–9:30）** 接力，英文口播共 **936 词**（与 PPT 备注 1:1 同步，预留 30 秒缓冲）；上台前后台打开 `WestGate_Baseline.doe` 与 `WestGate_Optimized.doe`，分两段穿插约 **2 分钟**实机演示（第 4 页 Baseline ~50 s + 第 7 页 Full Sharing ~60 s），讲稿内嵌中文提醒标明热键 `1 2 3 4 5` 切换与「先加速 `>` 看宏观趋势、再放慢 `<` 切热键 5 看闸机细节」手法，并附 12 题直白硬核 Q&A（含 70% 中道偏置现场体感、关键假设敏感性与 780 轮客流切换边界）。
- **复现脚本**：`scripts/19_make_slide_charts_v2.py`、`scripts/20_build_defense_pptx_v2.py`、`scripts/21_build_defense_scripts_v2.py`（基于 `officecli` 生成并均通过 `validate` 与 0-issue 检查；旧 `09`、`10` 脚本及 Markdown 讲稿仅作存档）。

[课程要求](docs/DMS-Final_Project_Requirements-2026.pdf) · [协作指南](AGENTS.md)。2026-12-30 英文答辩，2027-01-03 23:59 前提交报告、模型和英文 PPT。实质调整请同步更新两份说明。
