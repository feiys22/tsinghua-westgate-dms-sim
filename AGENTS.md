# 清华大学西门周末排队系统仿真（DMS 2026 秋小组大作业）· 项目与 Agent 协作指南

> **最后更新**：2026-12-16
> 本文档面向本组同学及后续接手的 AI Agent，记录项目第一性原理研究框架、当前已验证的仓库资产、DMS-12 模块化升级与公平排队规则、Arena 16.20 自动化工程硬经验，以及答辩前的收尾清单。

---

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

研究问题是周末怎样缩短西门游客排队，同时保护师生通行。北门洞用于出校，中门洞拍照流独立。可共享资源为南门洞两条师生道中的一条。

### 现场记录如何使用

- **原始数据**。六份 CSV 只读。周日 `t2_queue` 和 `t3_campus` 的 871 条有效记录描述同一批游客。保留两版队长并按采集者确认采用 13:07、13:12、13:17 的校正值 **271、243、209**。长队为现场估数，短队为逐人计数。周日共 831 批 1,386 人、18 次队长记录、14 次跟踪计时和 8 次弃队。
- **抽样范围**。闸机计时用于估计耗时。7 个不连续的约 5 分钟分流窗口共记录 516 人，其中中右道 350 人、左道 45 人、儿童 39 人、劝离 82 人。首个窗口跨越仿真起点，保留分类比例，只对照其余 6 个完整窗口。周六游客样本另列，普通服务均值 9.08 秒，周日为 5.30 秒。师生与拍照背景采用周六样本，存在跨日差异。
- **到达**。13:02:32.538 按 266 人初始化，14:30 截止，无预热。S0–S4 使用[逐批记录](processed_data/visitor_arrival_replay.csv)。每批保留原始毫秒时刻和人数，结伴者同时入队，分别核验。8 次弃队只用于流量核算。S0–S4 的每次重复共享这一天的到达过程，游客类型、耗时、选道和师生到达仍然随机。
- **另一种客流**。`Schedule_S0/S4` 根据每 5 分钟人数及全日平均每批人数生成批到达率，批大小服从经验分布。首段用 2.458 分钟。1.3 倍压测在同一随机到达模型上放大初始队长和批到达率，师生直接到达率保持不变。可用这两组随机基准判断对到达方式的敏感性。

### [打点器](tools/清华西门仿真打点器.html)的三个口径

| 打点操作 | 实际记录 | 模型如何比 |
|---|---|---|
| 现场点「+几人」 | 一次为一批，手动输入当前队长时另存快照 | 用到达记录作为输入，队长单独比较 |
| 「开始追踪」到「排到闸机」 | 走入队尾到迈向闸机，跟踪按钮不会自动新增到达，也没有关联到达 ID | 记录到达队首的时间，按入队前后各 30 秒取每次重复的均值，再平均 30 次 |
| 「5分钟人数抽测」 | 中右通过、左道通过、免刷小孩和劝离人数。劝离另存批数 | 按实际开始时间加计数秒数，在核验完成、进入出闸动画前统计通过，劝离另计，再相加与窗口总数对照 |

单点秒表只记录抽中的服务。早段记录中道 55 次、右道 15 次，13:24:35 到 13:32:58 则为 7 次、50 次。两段普通成功刷证样本均值为 4.82、6.21 秒。[样本构成](processed_data/service_sample_by_period.csv)不能代表选道概率。13:50:33 那位游客入队前 60 秒记录到 46 人，随后 67 秒的等待期间没有新增打点。使用记录回放可以保留短时集中到达，也会保留潜在漏记。

### 游客怎么走

1. 所有人先排一条长队，队首先等下游有空位。中右道各设两个等候位。比较含服务中人员的两边人数，中道较短就选中道，等长时 70% 选中道，右道较短且中道未满时 80% 选右道。两个概率均为假设。中道已满时走有空位的右道。
2. 推车、行李、人工核验以及中右道刷证失败者走左宽道。儿童免单独刷证。刷证转左概率取 7/194，转左按辅助刷卡近似。计时已含部分找证时间，不重复加准备环节。
3. 预约问题或误排通常到闸机才发现。现场确认，持师生预约的访客应走师生通道，误排游客队后会从游客口转往师生道。未获准入校者从队首左侧小门离开。两类人都可能被记为游客口劝离。周日 7 个窗口仅能确认共 39 批 82 人，无法从 CSV 识别各自去向。按人分摊交涉时间，保留抽样耗时分布。
4. S3、S4 每 30 秒检查一次队长，达到 40 人开启共享，降至 15 人关闭。中右道各至少两人且共享道在途与等候游客合计少于 3 人时才分流。师生优先，正在服务的游客继续完成，关停后已出发者继续。

**游客口拒绝后的去向**。采集者确认，误排的师生预约访客先经队首左侧小门，再去师生通道排队。小门到师生队尾估计步行 10–20 秒。游客口记录一次劝离，师生等待从加入师生队列开始，成功后只计一次师生口通过。转入和高峰共享是两种独立机制。

**周六时间戳试算**。11 月 28 日有 172 条劝离记录，人数栏均为空。师生口有 314 批步行到达，共 405 人。游客口时间戳是交涉结束时刻。若沿用动画中到小门 5 秒的假设，按结束后 15–25 秒一对一匹配，可配到 62 批。将师生到达在各自的 5 分钟段内循环错开 1–299 秒，平均仍可配到 50.06 批，错时结果的第 5 至 95 百分位为 41–64 批。假设转入一定能匹配，其他记录按错时匹配率碰巧配对，可粗算 (62 − 50.06) / (172 − 50.06) ≈ 9.8%。将步行批次按人数展开，结果为 11.7%。若直接取交涉结束后 10–20 秒，按批次仅为 4.8%。设备时钟偏差、漏记、同行人数和途经小门的时间均有不确定性。约一成只供试算，无法从时间戳识别个人或确认周日比例。

**实验口径**。S0–S4 默认在游客口被拒绝的人中按 10% 转入师生队列，其余 90% 离场。比例是情景假设，每人只抽一次。S0 和 S4 各另测 30%，对应 `Sens_Redirect30` 和 `Sens_Redirect30_S4`。两组对照均保持直接到达率不变。师生步行到达样本可能已含误排访客，另加转入者可能高估师生侧负荷。运行 `python scripts/06_estimate_redirect.py` 可复核[不同时间窗](processed_data/redirect_time_sensitivity.csv)与[候选配对](processed_data/redirect_time_candidates.csv)。

**看动画**。被拒者先经队首左侧小门。红色直箭头（Entry denied）表示离场，橙色虚线（Host booking only）仅供师生预约访客转道。闸机到小门假设 5 秒，转道者另走 10–20 秒，最可能 15 秒。两段合计 15–25 秒。核验失败但可以复核的游客自行转到左宽道，步行 2.5 秒后正常排队。转左复核不计作劝离。

### 怎样拟合队伍消散

以先到先服务近似，初始人数加跟踪者入队前的新到人数，减去其到达队首前的已知弃队，除以从观察开始到其到达队首的时间。前两次计时反推平均约 13.10 人/分。若这几人都在被跟踪者身后弃队，则约 13.33 人/分。用中右道按人员构成折算的名义能力 27.21 人/分除以 13.10，得到第一个系数 2.077。

第二人到队首时约有 243 人在其身后，随后新到 99 人、弃队 2 人，到 13:32:58 实测 11 人。这段约 8.38 分钟反推平均每分钟有 39.28 人离开主队。把整个区间统一设成同一节奏，会忽略后半段队伍已经缩短的可能性。

历史校准在 0% 转入假设下完成。[8 组候选结果](processed_data/queue_calibration_trials.csv)按 16 个队长时点的平均绝对误差比较。先试原推算倍率及四组消散期与后段倍率组合，再用第一轮入选的组合试 13:30、13:31、13:32 三个分界。初始 266 人和 14:30:06 末次队长均未参与评分。观察期间没有完整覆盖消散阶段的闸机计数，**系数仅描述队伍消散节奏，不能据此断定设备变速、人员变动或漏记了多少人**。

| 中右道及共享道游客开始服务的时间 | 等效耗时倍率 | 参数 |
|---|---:|---|
| 观察开始至第二人到达队首（约 13:24:35） | 2.077 | `Ctrl_PeakFactor` |
| 第二人到达队首至 13:31 | 0.55 | `Ctrl_Recovery` |
| 13:31 至结束 | 1.30 | `Ctrl_LateFactor` |

左道与师生耗时不变。分界 `Ctrl_EndRecovery` 用从仿真起点起算的分钟数。三项倍率全设为 1 可取消分段。最短一段的系数 0.55 隐含很高的有效放行能力，实际抽样没有观察到相应的刷证提速。政策推演假设相同的时段效应可沿用，建议同时看无分段对照。

## 3. 实验与解释

每组运行 30 次。游客与师生的平均等待直接汇总原生 `.dat` 文件中的双精度数据。游客等待的 ± 值为均值 95% t 置信区间半宽，只反映给定输入假设下的仿真波动。早段按 13:04–13:07 入队分组。期末指 14:30。

| 方案 | 人行道等待 min | 早段 min | 平均队长 | 师生等待 s | 师生 >30s | 共享开启 | 期末队长 |
|---|---:|---:|---:|---:|---:|---:|---:|
| S0 现状 | 4.21 ± 0.08 | 18.52 | 78.1 | 3.54 | 0.95% | 0.0% | 32.9 |
| S1 提醒 | 3.77 ± 0.06 | 17.10 | 70.1 | 3.51 | 0.88% | 0.0% | 29.5 |
| S2 引导 | 4.17 ± 0.07 | 18.52 | 77.4 | 3.53 | 0.89% | 0.0% | 32.5 |
| S3 共享 | 2.94 ± 0.05 | 12.44 | 54.7 | 5.07 | 1.88% | 27.9% | 32.8 |
| S4 组合 | 2.57 ± 0.05 | 11.28 | 47.8 | 4.92 | 1.91% | 27.0% | 29.0 |
| 随机到达 S0 | 4.20 ± 0.17 | 18.79 | 78.7 | 3.49 | 0.69% | 0.0% | 10.8 |
| 随机到达 S4 | 2.57 ± 0.09 | 11.63 | 48.5 | 4.92 | 1.84% | 27.1% | 9.5 |
| 随机 1.3 倍 S0 | 12.44 ± 0.54 | 20.84 | 284.9 | 3.50 | 0.77% | 0.0% | 323.7 |
| 随机 1.3 倍 S4 | 3.80 ± 0.10 | 15.81 | 92.0 | 5.62 | 2.35% | 41.6% | 29.5 |

**等待口径**。游客计至队首，包含后来被劝离者。初始人群只计剩余等待。师生统计已完成者在闸机前的等待。期末仍在队中的人员未计入等待均值，压测须同时看剩余队长。

### 转入比例敏感性

| 方案 | 设定比例 | 游客口拒绝 | 转往师生口 | 离场 | 实际转入占比 | 师生等待 s | 师生 >30s |
|---|---:|---:|---:|---:|---:|---:|---:|
| S0 | 10% | 258.8 | 26.0 | 232.8 | 10.05% | 3.54 | 0.95% |
| S0 | 30% | 255.2 | 77.8 | 177.4 | 30.48% | 3.70 | 0.84% |
| S4 | 10% | 258.2 | 26.6 | 231.7 | 10.29% | 4.92 | 1.91% |
| S4 | 30% | 256.1 | 76.8 | 179.3 | 29.99% | 5.30 | 2.08% |

人数为每轮平均，按拒绝时确定的去向统计。各列独立四舍五入，合计可能相差 0.1 人。实际转入占比为 30 轮转入总人数除以游客口拒绝总人数。转入者仍要排师生队，不能与共享道使用人数相加。提高转入比例后，S0 师生平均多等 0.16 秒，S4 多等 0.38 秒。

### 同一天的现场对照

| 指标 | 12 月 13 日存档 | 当前 S0（10% 转入） |
|---|---:|---:|
| 16 次队长平均绝对误差 | 13.23 人 | 9.81 人 |
| 前两次计时平均绝对误差 | 12.4 秒 | 26.4 秒 |
| 后 12 次计时平均绝对误差 | 31.3 秒 | 11.5 秒 |
| 13:33 后 10 人的匹配均值，现场 29.9 秒 | 约 13 秒 | 28.7 秒 |
| 14:30 模拟队长，6 秒后现场 28 人 | 2.8 人 | 32.9 人 |

[历史分项对照](processed_data/wait_input_comparison.csv)固定 0% 转入，用于区分回放到达和分段校准的作用。当前主实验沿用已选系数，仅用当前 S0 重新计算现场对照。

13:26:50、13:32:46 两次现场计时为 194.2、25.9 秒。按实际入队时刻前后各 30 秒匹配，分别有 5 人、13 人入队，当前模拟均值为 196.8、28.7 秒。若只看打点时刻最近的一批，则为 218.7、29.8 秒，后 12 次计时平均绝对误差为 14.0 秒。前两次计时和 16 个队长点用于校准，后 12 次等待与校准数据来自同一天，不能当作独立现场验证。

**剩余偏差**。13:17:40 估数 209 人，模拟 262.4 人。后段五个计数窗口里，队尾记录 447 人，游客口现场通过和劝离合计 339 人，模型合计约 453 人。现场劝离 72 人，模拟约 74 人。现场通过 267 人，模拟约 379 人。各项按原值保留。中右道模拟利用率 88.3%、88.4%，仍未复现印象中的明显差距。

**方案比较**。S1 假设提醒使普通成功刷证耗时缩短 10%，另测 5%、15%。S2 严格走短队，等长各半。S3 只共享，S4 合并三项。回放日 S4 比 S0 游客平均少等 1.64 分钟，师生平均多等 1.38 秒。取消耗时分段后，游客等待从 1.42 降至 0.77 分钟。随机到达下从 4.20 降至 2.57 分钟。效果依赖模型假设，S4 仅作候选方案。

[六份源数据核查](processed_data/source_audit.csv) · [队长](processed_data/queue_validation_comparison.csv) · [14 次计时](processed_data/wait_validation_comparison.csv) · [7 个计数窗口](processed_data/split_validation_comparison.csv) · [上版对照](processed_data/baseline_reference_20261213.csv) · [16 组结果](processed_data/arena_multi_rep_results.csv)

[现场拟合图](report/figures/fig1_validation_queue_and_wait.png) · [五方案图](report/figures/fig2_scenario_kpi_comparison.png) · [闸机图](report/figures/fig3_gate_utilization_balance.png) · [压力测试](report/figures/fig4_sensitivity_and_stress.png) · [后段计时与分流](report/figures/fig5_observation_checks.png) · [转入敏感性](report/figures/fig6_campus_rerouting.png) · [阈值寻优](report/figures/fig7_threshold_optimization.png)

- 阈值寻优：`scripts/08_threshold_optimization.py` 产出 [pan_threshold_optimization.csv](processed_data/pan_threshold_optimization.csv) 与 [fig7_threshold_optimization.png](report/figures/fig7_threshold_optimization.png)（6 组阈值 × 30 次重复，锁定 `(40,15)` 为师生 ≤ 5.0 s / >30s ≤ 2.0% 约束下最优）。实测确认 Arena 16.20 学生版独立 `Pan.exe`/`siman.exe` 运行完整 3 子模型 `.p` 会触发 `19156:BBLORK` 元素限额，而 `Arena.exe` 内 COM 批量运行不超限（`DemoLimitsExceeded = False`）。
- 原生工具与答辩材料：[arena_input_analyzer.png](report/figures/arena_input_analyzer.png)、[arena_output_analyzer.png](report/figures/arena_output_analyzer.png)、[field_timer_tool.png](report/figures/field_timer_tool.png)；英文 PPT 由 `scripts/09_make_slide_assets.py` + `scripts/10_build_slides_pptx.py` 生成于 [WestGate_Simulation_Optimization_EN.pptx](slides/WestGate_Simulation_Optimization_EN.pptx)，逐字英文演讲稿（含生僻术语 IPA 国际音标与中文释义）与 Q&A 速查见 [presentation_script_en.md](slides/presentation_script_en.md)。

### 关键文件

- 现场左栏使用六张原始角色图标组成五行图例，步行和骑车师生共用一行。黄色图标表示预约问题，其中包含可以转去师生入口的访客。仪表盘仅保留一张队长图。三项累计指标为游客平均等待（分钟）、师生平均等待（秒）及师生等待超过 30 秒的比例，第三项取 `100 * TAVG(Tally_Campus_Over30s)`。
- S0 为深石板灰封面，S4 为清华紫。S4 的共享路径为条件提示，地图和仪表盘的共享灯均绑定 `Var_TidalOpen`。阈值分别读取 `Ctrl_TidalOpen` 和 `Ctrl_TidalClose`，每 30 秒检查一次。门柱间的忙闲条仍读取各自资源状态。
- 只更新演示画面时，先执行 `python scripts/render_animation_assets.py`，再执行 `python scripts/02_build_arena_model.py --animation-only`。该路径复用 S0 内嵌位图槽，避免剪贴板粘贴失败。流程或输入变动时按 README 全量重建。

- 两个正式模型为 `arena_model/WestGate_S0_Baseline.doe`、`arena_model/WestGate_S4_Combined.doe`。1–5 键依次为现场、仪表盘、同屏、流程图、闸机特写。模型各跑一次，统计以批量结果为准。
- 参数和模型同源。按 README 中 01 → 02 → 04 → 03 的顺序复现。S1 改 `Ctrl_ReminderGain`，S2 改 `Ctrl_MidTie` 与 `Ctrl_MidLonger`，S3 改 `Ctrl_BorrowMode`，S4 合并三组。共享开关由 `Ctrl_TidalOpen` 和 `Ctrl_TidalClose` 控制。校准改 `Ctrl_PeakFactor`、`Ctrl_Recovery`、`Ctrl_EndRecovery` 和 `Ctrl_LateFactor`，劝离者转入比例改 `Ctrl_RedirectShare`。
- `processed_data/arena_multi_rep_results.csv` 汇总 16 组 × 30 次实验，`arena_q_trajectories.json` 每组对应 16 个现场时刻，`queue_validation_comparison.csv` 是校准对照。输出目录 `processed_data/output_analyzer_dat/` 含 32 份原生数据，六张图在 `report/figures/`。
- 检查每次重复入队人数等于到达队首人数加期末人行道队长。读取 .out 时先截掉 Output Summary，避免最后一次重复值被总均值覆盖。运行缓存位于忽略目录 `processed_data/_tmp_exp_run/`。

- `scripts/05_check_calibration.py` 复查 8 组候选误差，带 `--rerun` 可另跑同一套 Arena 校准对照。存档 `baseline_reference_20261213.csv` 只作上版比较。
- 回放通过间隔数组配合一个 Create 实现。初始队列注入必须在首批打点前结束，Create 的首个时刻和间隔均为秒。每次重复按人核对 1,386 个到达时刻。
- 先配置流程模板，再建控制变量，避免生成时默认资源暂占对象。批量模型用四条累计曲线记录入队、到队首、完成通过和劝离。早晚等待在 Python 中按 FIFO 配对计算，避免增加 Arena 对象。

- `scripts/07_verify_delivery.py` 校验随仓库交付的模型和结果。重建 02 与 04 后附加 `--reports`，再核验每次重复及两份演示的首轮。动画底图源码在 `arena_model/assets/animation/scene.html`，需要重绘时运行 `scripts/render_animation_assets.py`。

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
   - 避免在单次进程中重复 6 次剪贴板贴图；统一完整构建 `WestGate_S0_Baseline.doe` 后用 `derive_combined_from_baseline()` 复制、替换内嵌底图并更新控制变量。两张图的像素尺寸须相同，动画几何位于 `scripts/arena_animation.py`。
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

- [x] 使用 Input Analyzer 复核拟合（`arena_input_analyzer.png`），并在 Output Analyzer 对比同单位等待指标（`arena_output_analyzer.png`，Paired-t `1.64 ± 0.062 min`，拒绝 H0）。
- [x] 按 PAN 控制变量扫参方法完成 6 组共享阈值矩阵（30 次重复，`pan_threshold_optimization.csv` + `fig7_threshold_optimization.png`），记录独立 `Pan.exe`/`siman.exe` 的学生版 `19156:BBLORK` 边界。
- [x] 完成 12 页英文答辩 PPT（`slides/WestGate_Simulation_Optimization_EN.pptx`，已通过 `officecli validate` 与 0-issue 视觉检查）与 10 分钟英文逐字演讲稿（含生僻术语 IPA 音标及 5 分钟 Q&A，`slides/presentation_script_en.md`）。
- [ ] 补充早峰独立观测（如有条件），重点核查 13:22 前后的放行变化、队长计数范围和右道空闲时间。
- [ ] 完成最终课程报告正文（2027-01-03 23:59 前连同 `.doe` 与 PPT 提交网络学堂）。不要把仿真假设、预测或校准误差当成现场验证结果。
