# English Presentation Script & Q&A Guide (10 min + 5 min Q&A)

> **Deck**: [WestGate_Simulation_Optimization_EN.pptx](WestGate_Simulation_Optimization_EN.pptx) (12 Slides)  
> **Target Pace**: ~115–125 words/min → **~8.5 min speaking + ~1.5 min live Arena switching = 10.0 min total**  
> **Notation**: Difficult / technical words are marked inline as `word [中文注音]` (hyphens separate syllables, bold/caps hint stress).  
> **Pre-Stage Prep**: Open **both** `WestGate_S0_Baseline.doe` and `WestGate_S4_Combined.doe` in Arena before your turn starts, set a comfortable run speed, and keep `Alt+Tab` ready.

---

## 0. Pre-Stage Pronunciation Warm-Up (Special & Technical Words)

| English Word | 中文注音 | Meaning |
|---|---|---|
| **simulation** | [西谬-**雷**-申] | 仿真 |
| **optimization** | [奥普提迈-**泽**-申] | 优化 |
| **turnstile** | [**特恩**-斯泰尔] | 旋转闸机 |
| **bottleneck** | [**博**特尔-内克] | 瓶颈 |
| **analytical** | [安纳-**利**提-考] | 解析的 |
| **hysteresis** | [希斯-特**瑞**-西斯] | 滞回（防抖开关） |
| **non-preemptive** | [农-普瑞-**艾姆**提夫] | 非抢占式 |
| **synchronized** | [**辛克**-罗奈兹德] | 同步的 |
| **Lognormal** | [洛格-**诺**莫尔] | 对数正态分布 |
| **Gamma** | [**伽**马] | 伽马分布 |
| **Kolmogorov-Smirnov (K-S)** | [科尔莫戈罗夫-斯米尔诺夫 / 简称 K-S] | K-S 拟合优度检验 |
| **verification** | [维瑞菲-**凯**-申] | 模型核验（查程序对错） |
| **validation** | [瓦利-**戴**-申] | 模型确认（查现实保真） |
| **calibration** | [卡利-**布雷**-申] | 校准 |
| **ablation** | [阿布-**雷**-申] | 消融实验 |
| **utilization** | [尤提莱-**泽**-申] | 利用率 |
| **Paired-t** | [**佩尔**德-t] | 配对 t 检验 |
| **Pareto** | [帕-**瑞**-托] | 帕累托（最优前沿） |
| **replication** | [瑞普利-**凯**-申] | 仿真重复次数 |
| **threshold** | [**斯瑞什**-霍尔德] | 阈值 |
| **stochastic** | [斯托-**卡斯**-蒂克] | 随机的 |
| **resilience** | [瑞-**齐**利-恩斯] | 韧性/抗压能力 |
| **stanchion** | [**斯坦**-申] | 排队护栏/铁马 |
| **reroute** | [瑞-**劳特**] | 改道/转道 |
| **backlog** | [**巴克**-洛格] | 积压存量 |

---

## 1. Slide-by-Slide Spoken Script

### Slide 1 · Cover *(0:00 – 0:20, ~20 sec)*
Good morning Professor Wei, and everyone.  
Today our group is presenting **Tsinghua West Gate: Queue Simulation [西谬-雷-申] and Optimization [奥普提迈-泽-申]**.

---

### Slide 2 · Weekend Contrast & Why Simulation *(0:20 – 1:15, ~55 sec)*
This project actually started from a real observation [奥布泽-维-申] in my own weekend routine.  
Every weekend, when I head out through the West Gate for my part-time job, I see the exact same contrast [康-特拉斯]. On the visitor side, more than 260 tourists are packed along the sidewalk, waiting nearly 19 minutes during the early peak. Yet just a few meters away, at the campus turnstiles [特恩-斯泰尔], students and faculty [法考提] walk straight in within 3.5 seconds — and Campus Lane 2 is only 23 percent utilized [尤提莱兹德].

So when this term project was announced, I immediately thought: **can we borrow that idle campus capacity to relieve the tourist queue, without slowing down students and faculty?**

Why do we need discrete-event [迪斯克瑞特-伊文特] simulation instead of textbook M/M/c formulas? Because five real features couple together: a 266-person initial backlog [巴克-洛格] with bursty [伯斯蒂] group arrivals, a hysteresis [希斯-特瑞-西斯] sharing switch, strict campus priority [普莱奥瑞提], failed ID scans moving to the wide gate, and denied visitors rerouting [瑞-劳廷] through the side gate. Analytical [安纳-利提-考] formulas simply cannot solve this system.

---

### Slide 3 · AI-Built 3-Role Field Survey Tool *(1:15 – 2:10, ~55 sec)*
To capture clean, synchronized [辛克-罗奈兹德] field data, we didn't use pen and paper. With the help of AI, we built this custom mobile web timer tailored specifically to the West Gate layout.

It supports three observers working simultaneously [赛莫尔-泰尼厄斯利] on three tabs:
- **Tab 1** times the three visitor turnstiles and runs five-minute split counts;
- **Tab 2** logs batch arrivals, five-minute queue snapshots, and individual wait-time trackers;
- **Tab 3** records campus arrivals, campus gate service times, and the photo plaza [普拉扎] flow.

Every tap saves a millisecond [米利-塞肯德] timestamp directly to CSV. On a Sunday peak from 13:02 to 14:30, we collected **831 batches — 1,386 visitors**, plus **266 initial backlog**, **18 queue snapshots**, **14 end-to-end wait tracks**, and **7 split-count windows** covering 516 visitors, supplemented [萨普利-门提德] by Saturday campus and photo observations.

---

### Slide 4 · Input Analysis via Arena Input Analyzer *(2:10 – 2:55, ~45 sec)*
Next, we exported our cleaned samples to **Arena Input Analyzer**.  
On the left is the native Input Analyzer fit for the campus turnstile with 117 observations: a shifted Lognormal [洛格-诺莫尔] distribution `1 + LOGN(5.6, 4.7)`, with a tiny square error of **0.0021**, Chi-Square [卡方 / 凯-斯奎尔] p-value above **0.75**, and K-S p-value above **0.15**.  
On the right, our Middle and Right visitor gates fit Gamma [伽马] and Lognormal distributions, all passing K-S tests with p-values above 0.35.

Following the simulation life-cycle framework, we clearly documented our structural, operational, and numerical [纽梅瑞考] data, and drew a clean scope boundary: the North Exit is excluded, and the photo plaza runs on an isolated random stream — Stream 9 — so it never perturbs [珀-特布] our queuing KPIs.

---

### Slide 5 · Key KPIs, Architecture & Validation *(2:55 – 3:50, ~55 sec)*
Let's keep the model overview brief and focus on what matters most: **three KPIs**.
1. Our primary objective: **Average Visitor Sidewalk Wait** in minutes;
2. Our campus protection constraint: **Average Campus Wait** kept under **5 seconds**;
3. Our tail-risk guard: **Share of Campus Users Waiting Over 30 Seconds** kept under **2 percent**.

To respect Arena Student Edition's 150-entity limit even with 266+ people in line, we organized the model into **three modular submodels** plus a 3,500-slot FIFO [法伊福] array. Batch experiments turn off animation to run 30 replications [瑞普利-凯-申] rapidly, while the demo models replicate Run 1 identically.

For **verification [维瑞菲-凯-申]**, every replication passes exact flow conservation (`arrivals = served + remaining backlog`). For **validation [瓦利-戴-申]**, as shown on the left, our calibrated [卡利-布雷-提德] S0 tracks the 16 field queue snapshots with a mean absolute error of **9.81 people**, and 12 post-peak wait tracks within **11.5 seconds**. Remember the error triangle inequality: 30 replications cut sampling error, while our calibration checks bound modeling error.

---

### Slide 6 · Live Arena Demo 1: Current Baseline (S0) *(3:50 – 5:00, ~70 sec)*
Now let me switch to Arena and show you the **current baseline system, S0**, running live.

> **[ACTION: `Alt+Tab` → Arena `WestGate_S0_Baseline.doe` → Press `Go` → Pause briefly at ~13:06–13:10]**
- **[Key `1` — 2D Stage]**: Look at the sidewalk queue — around 250 visitors backed up, while on the left, Campus Lane 2 is mostly idle. The legend on the left maps each character: regular visitors, panda with stroller going to the Wide gate, Psyduck [赛达克] for booking issues, purple campus users, and Pikachu [皮卡丘] taking photos.
- **[Key `5` — Gate Zoom]**: Zooming into the gates, failed scans step over to the Wide gate, while denied visitors exit through the side gate — with 10 percent host-booking visitors rerouting to the campus entrance.
- **[Key `2` — Dashboard]**: Switching to the slate-gray baseline dashboard, across 30 replications S0 averages **4.21 minutes** visitor wait and **3.54 seconds** campus wait.

> **[ACTION: `Alt+Tab` back to Slide 7]**  
Of course, as we learned in class, we never trust a single animation run alone — all evaluations below come from 30 replications.

---

### Slide 7 · Multi-Strategy Improvement Design *(5:00 – 5:45, ~45 sec)*
Seeing those bottlenecks live, we designed **three low-cost operational levers** — no new gates, no construction:
- **S1, Pre-Entry ID Reminder**: App pop-ups and queue prompts so visitors have IDs ready before the scanner — modeled as a 10 percent scan-time reduction, and also tested at 5 and 15 percent.
- **S2, Active Lane Guidance**: Ground arrows and guard cueing to enforce strict shortest-lane routing across Middle and Right gates.
- **S3, Dynamic Gate Sharing**: Borrowing Campus Lane 2 during heavy visitor surges using a hysteresis [希斯-特瑞-西斯] switch — **open at 40 visitors, close at 15** — while strictly preserving non-preemptive [农-普瑞-艾姆提夫] campus priority.

Finally, **S4 Combined** integrates all three levers. Borrowing the multi-objective constraint idea from Lecture 13, we frame this as: **minimize visitor sidewalk wait, subject to campus wait ≤ 5 seconds and over-30-second risk ≤ 2 percent**.

---

### Slide 8 · S0–S4 Ablation & Output Analyzer *(5:45 – 6:45, ~60 sec)*
Here are the 30-replication ablation [阿布-雷-申] results across S0 through S4.
- **S2 Guidance alone** saves only **0.04 minutes**, because both ID gates are already saturated [萨丘-瑞提德] at 88 percent utilization [尤提莱-泽-申].
- **S1 Reminder alone** saves **0.44 minutes** — over 10 percent — with zero impact on campus users.
- **S3 Dynamic Sharing** is the biggest single lever, cutting wait by **1.27 minutes**, though campus wait nudges [纳吉兹] slightly above our target at **5.07 seconds**.
- Combining all three in **S4** achieves **2.57 minutes** — a **39 percent reduction** overall, slashing early-peak wait from **18.5 down to 11.3 minutes** — while pulling campus wait back safely to **4.92 seconds** and over-30-second risk to **1.91 percent**.

On the right is the native **Arena Output Analyzer Paired-t [佩尔德-t]** comparison on our 30-replication `.dat` files: the 95 percent confidence interval for `S0 minus S4` is **1.64 plus or minus 0.06 minutes**, clearly rejecting H0 at the 0.05 level.

---

### Slide 9 · Constrained Threshold Optimization *(6:45 – 7:40, ~55 sec)*
Next, how did we pick the exact sharing thresholds [斯瑞什-霍尔德] `(40, 15)`?  
Since Arena Student Edition does not include OptQuest [奥普特-奎斯特], we applied the **Process Analyzer control-sweep method** from Lecture 13 — sweeping `Ctrl_TidalOpen` and `Ctrl_TidalClose` across six threshold pairs, 30 replications each.

Look at Panel A and Panel B:
- Aggressive pairs like **(20, 10)** and **(30, 10)** shave less than 1.5 seconds off visitor wait, yet push campus wait **over our 5-second red line** (5.16 and 5.05 seconds).
- Inside the green feasible [菲泽-博] zone, **(30, 15)**, **(40, 15)**, **(50, 20)**, and **(60, 25)** have completely overlapping confidence intervals on visitor wait — statistically tied around 2.57 minutes.
- Breaking the tie by secondary impact, **(40, 15)** delivers the **lowest campus wait at 4.92 seconds** and **lowest over-30-second risk at 1.91 percent**, while giving guards a wide 25-person hysteresis buffer so the sign doesn't flip back and forth.

---

### Slide 10 · Live Arena Demo 2: S4 Sharing in Action *(7:40 – 8:55, ~75 sec)*
Now let's watch our optimized **S4 Combined** model in Arena and compare it directly with S0.

> **[ACTION: `Alt+Tab` → Arena `WestGate_S4_Combined.doe` → Press `Go`]**
- **[Key `1` — Peak Surge, Q ≥ 40]**: Immediately at peak, notice the **orange sharing lamp** under the Shared lane lights up, and visitors smoothly branch along the purple `"When open"` arc into the Shared turnstile while campus users still keep priority.
- **[Key `1` — Auto Close, Q ≤ 15]**: Fast-forwarding past the peak, as soon as the sidewalk queue drops to 15, the lamp switches back to **gray** — closing sharing automatically so Campus Lane 2 returns exclusively to students and faculty.
- **[Key `2` — Tsinghua Purple Dashboard]**: On the S4 dashboard, you can watch the queue dissipate much faster, with the live `SHARING` lamp and `Open ≥ 40 / Close ≤ 15` controls tied directly to our model variables.

> **[ACTION: `Alt+Tab` back to Slide 11]**

---

### Slide 11 · Robustness & 1.3× Surge Stress Test *(8:55 – 9:25, ~30 sec)*
To test whether S4 holds up beyond one Sunday, we ran **16 total scenarios** across 30 replications each.  
Under a **1.3× holiday surge** on the left, baseline **S0 collapses** — average wait jumps to **12.44 minutes**, leaving **323.7 visitors stranded** at 14:30. Under **S4**, wait stays at **3.80 minutes** (−69.5%) and remaining backlog drops **91 percent** to just **29.5 people**.  
On the right, switching to stochastic [斯托-卡斯-蒂克] 5-minute arrivals, 30 percent denied rerouting, or uncalibrated flat service times leaves S4's advantage completely intact.

---

### Slide 12 · Zero-Hardware Rollout & Conclusions *(9:25 – 10:00, ~35 sec)*
To translate this for West Gate security managers, S4 requires **zero new hardware**:
1. Paint or tape two stanchion [斯坦-申] markers at the **40-person** and **15-person** sidewalk lines — guards flip the `Shared` sign by sight, no sensors needed;
2. Add an ID-ready pop-up to the booking app plus queue audio prompts;
3. Place ground arrows at the queue head to split Middle and Right traffic evenly.

In short, S4 cuts visitor wait by **39 percent** and surge backlog by **91 percent**, while keeping campus access under **5 seconds**.  
We also remain candid [坎迪德] about our limitations: same-day calibration calls for an independent peak-day validation, and Saturday campus rates and the 10% reroute share are scenario assumptions. A weekend pilot of the 40/15 sign is the natural next step.

Thank you very much! We welcome your questions — and we can also pull up our Arena flowchart or models live for Q&A.

---

## 2. 5-Minute Q&A Cheat Sheet (English + 中文注音)

### Q1. Did you run Process Analyzer (PAN) directly? Why COM batch instead of `.pan`?
> **Answer**: Yes, we built all control variables (`Ctrl_BorrowMode`, `Ctrl_TidalOpen`, `Ctrl_TidalClose`, etc.) strictly in PAN-compatible form and tested our compiled `.p` file inside native `Pan.exe`. However, Arena 16.20 Student Edition's standalone `siman.exe` triggers error `19156:BBLORK` (element limit) on our full 3-submodel replay `.p` file, even though `Arena.exe` runs it cleanly with `DemoLimitsExceeded = False`. So we executed the **exact same PAN control-sweep matrix** via Arena COM automation across 30 replications per configuration and applied PAN's confidence-interval and constrained-selection logic.  
> **Key words**: `standalone [斯坦德-阿隆]`, `compatible [康-帕提-博]`, `automation [奥托-梅-申]`.

### Q2. Why did you use piecewise calibration factors (`2.077 / 0.55 / 1.30`)? Aren't you overfitting?
> **Answer**: Great question. Using raw uncalibrated stopwatch service times alone gave a queue MAE [平均绝对误差] of 53.2 people because the early peak dissipated much more slowly than mid-day spot timing suggested, followed by a rapid clearing phase. We explicitly tested 8 candidate combinations and kept the piecewise factors strictly as a **descriptive dissipation pace**, not a physical claim about machine speed. Crucially, we also ran an uncalibrated flat-service control (`Cal_100` vs. `Sens_Flat_S4`), where S4 still cuts visitor wait by **46%** (`1.42 → 0.77 min`), proving our policy ranking does not depend on calibration.  
> **Key words**: `piecewise [皮斯-怀斯]`, `overfitting [欧沃-菲廷]`, `dissipation [迪西-佩-申]`, `descriptive [迪斯克瑞普-提夫]`.

### Q3. How did you handle Arena Student Edition's 150 concurrent entity limit with 266+ visitors in line?
> **Answer**: We split the sidewalk queue into two parts inside **Submodel 1**: only the front **45 visitors** exist as live Arena entities in the visible snake queue, while upstream arrivals beyond 45 are stored in a **3,500-slot FIFO array** (`Arr_EnterTime`, `Arr_VType`) with incrementing head and tail indices. Whenever someone leaves the front queue, an upstream visitor is immediately promoted into a live entity with their exact original arrival timestamp — zero accuracy loss, and it even survives our **1.3× stress test** (346 initial backlog) with zero entity-limit errors.  
> **Key words**: `concurrent [康-卡伦特]`, `upstream [阿普-斯吹姆]`, `incrementing [因克瑞-门廷]`, `promoted [普罗-莫提德]`.

### Q4. Where did the 10% denied-visitor reroute share come from?
> **Answer**: Field collectors confirmed that visitors holding a host (faculty/student) reservation sometimes mistakenly join the tourist line, get turned away through the side gate, and walk 10–20 seconds to the campus queue. Because CSV counts cannot tag individuals, we ran a Saturday timestamp-matching check against circularly shifted null baselines, yielding roughly **10%** (around 9.8% by batch, 11.7% by headcount). Since this is uncertain, we treated 10% as a scenario assumption and ran a **30% sensitivity test**, where S4 only adds **+0.38 seconds** to campus wait (`5.30 s`).  
> **Key words**: `reservation [瑞泽-维-申]`, `circularly [瑟丘-拉利]`, `sensitivity [森西-提维提]`.

### Q5. How do you distinguish Verification and Validation in your study?
> **Answer**: **Verification [维瑞菲-凯-申]** asks whether we built the model right: we automated strict checks in `07_verify_delivery.py` confirming exact flow conservation across all 480 replications, isolated random streams (Streams 8, 9, 10), and bit-exact agreement between our demo Run 1 and batch Run 1. **Validation [瓦利-戴-申]** asks whether the model mimics reality: we compared S0 against 16 field queue snapshots (MAE 9.81), 14 tracked waiting times, and 6 complete five-minute split windows — while candidly noting that same-day calibration is not independent out-of-sample validation.  
> **Key words**: `conservation [康泽-维-申]`, `mimics [米米克斯]`, `out-of-sample [奥特-奥夫-桑波]`.

### Q6. Your animation looks very polished — can we judge S4 just by watching the animation?
> **Answer**: Definitely not! As emphasized in Lecture 13 — *"don't trust animation too much"* — an animation shows only a single stochastic [斯托-卡斯-蒂克] sample path. We use the 2D animation to verify routing intuition and communicate clearly with non-technical stakeholders like West Gate security, while every quantitative [宽提-泰提夫] claim and policy decision rests strictly on **30-replication means, 95% confidence intervals, and Output Analyzer Paired-t tests**.  
> **Key words**: `stakeholders [斯泰克-霍尔德兹]`, `quantitative [宽提-泰提夫]`.
