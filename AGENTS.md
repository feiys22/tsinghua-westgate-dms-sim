# 清华大学西门周末排队系统仿真（DMS 2026 秋小组大作业）· 项目与 Agent 协作指南

> **最后更新**：2026-12-09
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

## 2. 第一性原理研究主线（答辩与报告叙事骨架）

后续撰写报告、制作英文 PPT 或扩展实验时，统一围绕以下四问展开：

1. **解决什么问题？**
   - 周末清华西门南侧蓝棚游客入校出现脉冲式严重拥堵与人行道外溢，而紧邻的南门洞师生通道周末负载较低；北门洞为统一出校帐篷、中门洞被打卡拍照人流占据（外生空间约束），因此核心权衡聚焦于 **南侧蓝棚 × 南门洞师生道** 的资源协同与师生权益保护。
2. **为什么必须用仿真？**
   - 开闸存量（266 人）+ 5 分钟非平稳结伴到达 + 异质 3+2 闸机 + 刷脸失败返工（3.61%）+ 行为偏置（“中忙右空” 72%）+ 滞回双阈值动态开关（40 开 / 15 关）+ 师生非抢占优先权——不存在解析闭式解，且仿真可零风险开展 `1.3×` 节假日压测与统计显著性比较。
3. **发现了什么？（10-Rep 公平排队规则 + 终版 Submodel 架构标定结果）**
   - **公平排队规则（已核对现实）**：所有推婴儿车/拉杆箱游客均先在南侧人行道正常排队，抵蓝棚闸机区后才分流至左宽道；源头预筛（`Ctrl_PreScreen == 1`）严格仅在队尾拦截未预约（85%）与误排师生（90%）；同时移除了缺乏实测依据的弃队假设。
   - 现状 `S0`：游客均等 `2.43 ± 0.20 min`（早峰 `9.06 min`）、推车均等 `2.61 min`、重度拥堵（>100 人）占 `15.8%` 时长、师生均等 `10.4 s`（`3.0% > 30s`）、中道利用率 `83.3%` vs 右道 `31.7%`。
   - 单做源头预筛 `S1` 可令平均队长降 `-35%`、游客均等降 `-24%`（`1.85 min`）；静态借道 `S2` 虽降游客等待 `-46%`，却令师生等待飙升 `+43%`（`14.9 s`）、`>30s` 风险增至 3.4 倍（`10.3%`）。
   - **组合最优 `S4`（源头预筛 + 师生优先动态潮汐）实现帕累托最优**：潮汐仅开启 **`11.1%`** 时长，游客均等 **`-46%`**（`1.31 min`，优于静态借道！）、早峰 **`-61%`**（`3.51 min`）、推车 **`-53%`**（`1.23 min`）、平均队长 **`-59%`**、重度拥堵时长 **`-60%`**（`15.8% → 6.3%`），师生均等仅 `11.9 s`（`+1.5 s`）。
   - **`1.3×` 节假日压测**：现状系统完全锁死（均等 `7.46 min`，`84.9%` 时长 >100 人，中道 `97.5%` 饱和），`S4` 稳压在 **`1.98 min`（`-73%`）**、重度拥堵时长骤降 **`-86%`**（`11.8%`）。
   - **导流偏置对照（`Sens_MidBias_0.50`）**：单降中道偏置 `72%→50%` 可提升右道分担（`31.7%→37.5%`），但总等待不变（`2.50 min`），定量印证高峰主瓶颈在于棚口咽喉与总闸机能力。
4. **如何多元化优化？（实体物理 × 虚拟规则/数字）**
   - **实体维度**：南门洞南侧单台双模潮汐闸机 + 骑行/步行物理分道 + 蓝棚右道地面导流标识（纠正中忙右空）。
   - **虚拟维度**：滞回双阈值优先调度算法 + 队尾前置源头预筛流程 + 预约小程序 30 分钟细化波次与实时拥堵分流提示（需求侧削峰）。

---

## 3. 当前仓库结构与核心资产（已验证）

- `raw_data/`：周六（11-28）与周日（11-29）双日 6 份原始只读打点 CSV（禁止修改）。
- `tools/清华西门仿真打点器.html`：离线 3+2 通道手机采集工具存档。
- `processed_data/`：
  - `arena_model_parameters.json`：全套标定参数（到达率、Batch Size、服务分布、返工率、验证基准）。
  - `arena_multi_rep_results.csv`：10 组场景（S0/S1/S2/S3/S4、N=20/60 敏感性、MidBias=0.50 对照、1.3× 压测）× 10 次重复完整 KPI 汇总（含 95% Student-t 半宽与 `Frequency` 拥堵等级时间占比）。
  - `arena_q_trajectories.json`：10 组场景 10-Rep 均值 5 分钟间隔队长轨迹（由 `DStat_Total_Snake_Q` 导出的 `.dat` 直接解析）。
  - `input_analyzer_txt/`：11 份 Input Analyzer 专用单列数据文件。
  - `output_analyzer_dat/`：20 份 10-Rep Arena 原生 **Output Analyzer** `.dat` 文件（游客均等 & 师生均等），可直接用于第 13 讲 `Compare Means`。
- `scripts/`：
  - `01_clean_and_fit_inputs.py`：从 `raw_data/` 读取并生成 `processed_data/`。
  - `build_character_plb.py`：从 `arena_model/assets/icons_png/` 构建透明 `GIF89a` EMF+ 符号库 `WestGate_Characters.plb`（3 人物主体 + 3 卡通彩蛋：皮卡丘/可达鸭/萌系小熊猫）。
  - `02_build_arena_model.py`：一键构建原生 Submodel 分层版 `WestGate_Baseline.doe`，派生 `WestGate_Optimal_S4.doe`，并逐一运行校验 `State == 12` 及保存后 `DemoLimitsExceeded == False`。
  - `04_run_experiments.py`：复用 `02_build_arena_model.py` 同源逻辑（递归挂接 Submodel 探针），一键跑全 10 场景 × 10 次重复实验，输出 CSV、5 分钟队列轨迹与 20 份 Output Analyzer `.dat`。
  - `03_make_charts.py`：输出 4 张统计与优化对比图至 `report/figures/`。
- `arena_model/`：
  - **精简为 2 个已实机验证通过的正式 `.doe` 模型**（`WestGate_Baseline.doe` 默认 S0 主模型 + `WestGate_Optimal_S4.doe` 最优组合对比模型，均可直接改 4 个控制变量切换方案或接入 PAN；`TopModules = 125`，`3 Submodels`，`AreDemoLimitsExceeded = False`）。
  - **第一性原理 Submodel 分层架构**：开闸 266 存量由单 `Create (0.0001 min × 266)` 直入主干（砍 9 模块循环）；底层 150 实体 FIFO 缓冲、4 轨出闸动画与 KPI 统计、40/15 潮汐滞回控制器分别收进 3 个可双击展开的 `Submodel`（`Sub1_FIFO_Buffer_PreScreen`、`Sub2_Exit_Routes_and_KPI`、`Sub3_Tidal_Controller`），顶层 0 跨区黑线、0 可避免交叉线，跳转标签采用自解释命名 `To_Sub1_* / To_Sub2_*`；配 **5 热键**（`[4]` 52% 全览、`[5]` 78% 核心闸机/潮汐特写）。
  - **2D 舞台与极简大屏**：采用低饱和建筑总平图质感（去除抢眼红绿灯）、清华路固定/潮汐**并行双出闸车道**（7 条精准对齐动画路径）、“人群主体 + 少数卡通彩蛋”6 角色；`[2]` 重构为 4 张帕累托核心大卡（含师生均等 & >30s 风险）+ 队长/潮汐阈值联动图 + 5 闸机均衡条。

---

## 4. Arena 16.20 自动化建模硬经验（后续改动必读，切勿踩坑！）

1. **学生版硬限额（务必留余量）**：
   - `Module Instances <= 200`、`Siman Objects <= 300`、`Cinema Objects <= 150`、`Concurrent Entities <= 150`。
   - 当前终版为 `TopModules = 125 / 3 Submodels / ~278 SIMAN 对象`；每次新增模块后必须在 **运行 → 结束 → 保存** 之后检查 `m.AreDemoLimitsExceeded == False`。
   - 前 45 人动态队列 + `Sub1` 内部上游 FIFO 环形数组 + `0.0001 min × 266` 存量注入是防止触发 150 并发实体上限的核心机制（已通过 `1.3×` 346 人存量压测）。
2. **自定义透明 `.plb` 图标库规则**：
   - Arena 32 位渲染器在 EMF+ 中嵌入 32 位 RGBA PNG 会崩溃；必须按 `build_character_plb.py` 先量化为 **8 位透明 `GIF89a`**，再用原生 GDI+ `EmfTypeEmfPlusDual` 封装进克隆自 `General.plb` 的方形槽位（`Embedding 3/4/7/10/11/12` → 1-based `pic_idx = 3/4/12/15/16/17`）。
   - **禁止**复用 Arena 自带状态名（如 `Picture.Person`、`Picture.Green Ball`），否则 `ep.SetPicture` 会追加同名帧造成新旧图标交替闪烁；必须使用全新独立名称 `Picture.WG_*`。
3. **多折线 S 形 `Route` API 规则**：
   - `m.Routes.Create(src, dst, Rotate, Flip, xVals, yVals)` 传入普通 Python 列表会被静默忽略为直线；**必须显式包装为 `win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_I4, [...])`**。
4. **防崩溃批量生成规则**：
   - 避免在单次进程中重复 6 次剪贴板贴图；统一完整构建 `Scenario0_Baseline.doe` 后用 `derive_scenario_from_s0()` 复制并更新控制变量与金色徽章。
   - 任何临时新建模型的 `m.Close()` 前必须设 `m.QuietMode = True`，避免弹出阻塞模态框。
5. **随机数流隔离**：
   - 北侧拍照外生背景流使用独立流 `stream 9`（`EXPO(8.0, 9)`、`WEIB(7.990, 3.811, 9)`），保证对游客与师生 KPI 零扰动。
6. **DMS-12 / Submodel / Output Analyzer COM 硬规则**：
   - 向 `Submodel` 内创建模块前必须先调用 `sm.Model.Show()`，结束后切回 `m.Show()`；跨子模型跳转用 `Route → Station` 或 `Go to Label → Label` 100% 畅通，但**需要在顶层 2D 舞台显示动态队列的 `Process`（如 `North Photo Queue`）必须留在顶层**，否则 Arena 会把队列动画默认绑到子模型画布内。
   - `Assign` 使用 `Set` 换图时，必须设 `Type(k)="Other"`、`OtherName(k)="Entity.Picture"`、`Value(k)="Set_Visitor_Pics(Attr_VisitorType)"`。
   - `Statistic` 的 `DOutputFile` 必须传**纯 ASCII 相对文件名**（绝对路径含中文目录会触发 `MODVAL: Invalid ASCII value`），由脚本运行后拷贝至 `processed_data/output_analyzer_dat/`。
   - `StatusVariables.Create(..., lineColor, fillColor, textColor, font)` 中第 8 参是边框色、第 10 参才是数字文字色，切勿传反；`m.ActiveView.Paste` 前须 `DeselectAll()` 并留 `0.35s` 剪贴板缓冲防撞锁。
   - 流程图分区线框必须设透明 `brush=0`（`fill_col=None`），避免覆盖底层模块。

---

## 5. 下一步推进清单（Next Steps）

- [x] 双日西门实地踩点与 3+2 通道全量数据采集（2026-11-28 / 11-29）
- [x] 数据清洗、分布拟合、10-Rep 多方案仿真及 4 张核心图表生成
- [x] 第一性原理原生 `Submodel` 终版重构（`WestGate_Baseline.doe` + `WestGate_Optimal_S4.doe` 双模型、0 跨区黑线、0 可避免交叉线、5 热键含 78% 特写）
- [x] 雅致建筑总平图 2D 舞台（无红绿灯、清华路并行双道、人群 + 皮卡丘/可达鸭/小熊猫彩蛋）与极简 4 核心帕累托 KPI 大屏实机截屏验收
- [x] 预埋 `Frequency`（5 档拥堵频次）+ 2 项 `Output` 统计量，导出 20 份 10-Rep `.dat` 文件至 `processed_data/output_analyzer_dat/`
- [x] 双文档 `README.md` / `AGENTS.md` 同步更新并推送 GitHub
- [ ] **第 13 讲统计分析与 PAN 截图**：
  1. 在 Arena 原生 **Output Analyzer** 中导入 `processed_data/output_analyzer_dat/*.dat` 做 `Compare Means`（S4 vs S0、S4 vs S2、1.3× 压测）置信区间截图；
  2. 在 **Process Analyzer (PAN)** 中导入 `WestGate_Baseline` 编译后的 `.p` 文件，跑参数矩阵与帕累托前沿截图。
- [ ] **最终报告（`report/`）**：按六部分要求（系统背景、数据收集与 Input Analyzer、逻辑与说明、Arena 模型结构、统计评估与 Output Analyzer、多元优化与 PAN）成稿。
- [ ] **英文答辩 PPT 与录屏（`slides/`）**：2026-12-30 前完成 12–15 页英文 PPT、2D 动画演示录屏与英文 Q&A 备答卡。
