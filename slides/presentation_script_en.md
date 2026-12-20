# English Presentation Script & Q&A Guide (15 min Total: ~10 min Talk + 5 min Q&A)

> **Deck**: [WestGate_Simulation_Optimization_EN.pptx](WestGate_Simulation_Optimization_EN.pptx) (14 Slides)  
> **Total Slot (15 min)**: ~8.5 min speaking + ~1.7 min live Arena demos = **~10.2 min presentation**, leaving **~4.8 min Q&A** (with Slide 14 cleanly displayed during Q&A).  
> **Annotation Rule**: Only specialized, uncommon, or easily mispronounced terms carry inline **IPA phonetic transcription + brief Chinese meaning** (e.g., `hysteresis /ˌhɪstəˈriːsɪs/ 滞回`).  
> **Pre-Stage Prep**: Open both `WestGate_S0_Baseline.doe` and `WestGate_S4_Combined.doe` in Arena beforehand, set a smooth run speed, and keep `Alt+Tab` ready.

---

## 0. Technical & Less-Common Vocabulary Reference (IPA + 中文释义)

| Term | IPA | 中文释义 |
|---|---|---|
| **hysteresis** | `/ˌhɪstəˈriːsɪs/` | 滞回（防抖开闭机制） |
| **non-preemptive** | `/ˌnɒn priːˈemptɪv/` | 非抢占式 |
| **Kolmogorov-Smirnov** | `/ˌkɒlməˈɡɒrɒf ˈsmɪərnɒf/` | K-S 拟合优度检验 |
| **perturb** | `/pərˈtɜːrb/` | 扰动 |
| **ablation** | `/æbˈleɪʃən/` | 消融实验 |
| **stochastic** | `/stəˈkæstɪk/` | 随机的 |
| **stanchion** | `/ˈstæntʃən/` | 排队护栏/铁马 |
| **dissipation** | `/ˌdɪsɪˈpeɪʃən/` | 消散 |
| **piecewise** | `/ˈpiːswaɪz/` | 分段的 |
| **nudge** | `/nʌdʒ/` | 略微推高/微调 |
| **candid** | `/ˈkændɪd/` | 坦诚的 |

---

## 1. Slide-by-Slide Spoken Script

### Slide 1 · Cover *(0:00 – 0:20, ~20 sec)*
Good morning Professor Wei, and everyone.  
Today our group is presenting **Tsinghua West Gate: Queue Simulation and Optimization**.

---

### Slide 2 · Weekend Contrast & Why Simulation *(0:20 – 1:15, ~55 sec)*
This project actually started from a real observation in my own weekend routine.  
Every weekend, when I head out through the West Gate for my part-time job, I see the exact same contrast. On the visitor side, over 260 tourists are packed along the sidewalk, waiting nearly 19 minutes during the early peak. Yet just a few meters away, at the campus gates, students and faculty walk straight through in 3.5 seconds — and Campus Lane 2 is only 23 percent utilized.

So when this term project was announced, I immediately thought: **can we borrow that idle campus capacity to relieve the tourist queue, without slowing down students and faculty?**

Why do we need discrete-event simulation instead of analytical M/M/c formulas? Because five real features couple together: a 266-person initial backlog with bursty group arrivals, a hysteresis (`/ˌhɪstəˈriːsɪs/` 滞回) sharing switch, strict campus priority, failed ID scans moving to the wide gate, and denied visitors rerouting through the side gate. Analytical formulas simply cannot solve this system.

---

### Slide 3 · AI-Built 3-Role Field Survey Tool *(1:15 – 2:10, ~55 sec)*
To capture clean, synchronized field data, we didn't rely on pen and paper. With the help of AI, we built this custom mobile web timer tailored specifically to the West Gate layout.

It supports three observers working simultaneously across three tabs:
- **Tab 1** times the three visitor gates and runs five-minute split counts;
- **Tab 2** logs batch arrivals, five-minute queue snapshots, and individual wait-time trackers;
- **Tab 3** records campus arrivals, campus gate service times, and the photo plaza flow.

Every tap logs a millisecond timestamp directly to CSV. During a Sunday peak from 13:02 to 14:30, we collected **831 batches — 1,386 visitors**, plus **266 initial backlog**, **18 queue snapshots**, **14 end-to-end wait tracks**, and **7 split-count windows** covering 516 visitors, supplemented by Saturday campus and photo observations.

---

### Slide 4 · Input Modeling & Arena Input Analyzer *(2:10 – 2:55, ~45 sec)*
Next, we fitted service-time distributions to our cleaned field samples.  
On the right are the exact **Python MLE distributions** that run inside our Arena models: Gamma for Middle Gate, Lognormal for Right Gate, and a shifted Lognormal `1.33 + LOGN(5.381, 5.280)` (mean **6.71 seconds**) for the Campus Gate — all passing Python K-S tests with p-values above 0.35.  
On the left is our independent **Arena Input Analyzer cross-check** on the same 117 campus observations: it identifies the exact same Shifted Lognormal family, `1 + LOGN(5.6, 4.7)` (mean **6.60 seconds**, just 0.11 seconds apart), with a square error of **0.0021**, Chi-Square p-value above **0.75**, and Kolmogorov-Smirnov (`/ˌkɒlməˈɡɒrɒf ˈsmɪərnɒf/` K-S 检验) p-value above **0.15**.

Following the simulation life-cycle framework, we organized our structural, operational, and numerical data, and set a clear scope boundary: the North Exit is excluded, and the photo plaza runs on an isolated random stream — Stream 9 — so it never perturbs (`/pərˈtɜːrb/` 扰动) our queuing KPIs.

---

### Slide 5 · Key KPIs, Architecture & Validation *(2:55 – 3:50, ~55 sec)*
Let's keep the model overview concise and focus on **three core KPIs**:
1. Our primary objective: **Average Visitor Sidewalk Wait** in minutes;
2. Our campus protection constraint: **Average Campus Wait** kept under **5 seconds**;
3. Our tail-risk guard: **Share of Campus Users Waiting Over 30 Seconds** kept under **2 percent**.

To stay within Arena Student Edition's 150-entity limit even with 266+ people in line, we structured the model into **three modular submodels** plus a 3,500-slot FIFO array. Batch runs turn off animation for fast 30-replication statistics, while our demo models match Run 1 identically.

For **verification**, every replication satisfies exact flow conservation (`arrivals = served + remaining backlog`) across all 480 runs. For **same-day calibration**, as shown on the left, piecewise (`/ˈpiːswaɪz/` 分段的) pace factors (`2.077 / 0.55 / 1.30`) track 16 field queue snapshots with a mean absolute error of **9.81 people**, and 12 post-peak wait tracks within **11.5 seconds**. We are transparent about remaining gaps: the 13:17 snapshot differs (`209 vs. 262`), late-window pass counts differ (`267 vs. ~379`), and the `0.55` factor describes queue dissipation rather than observed scanner speedup — so this is same-day calibration, not independent out-of-sample validation, and we test an uncalibrated flat-service control in Slide 11.

---

### Slide 6 · Live Arena Demo 1: Current Baseline (S0) *(3:50 – 5:00, ~70 sec)*
Now let me switch to Arena and show you the **current baseline system, S0**, running live.

> **[ACTION: `Alt+Tab` → Arena `WestGate_S0_Baseline.doe` → Press `Go` → Pause briefly at ~13:06–13:10]**
- **[Key `1` — 2D Stage]**: Look at the sidewalk queue — around 250 visitors backed up, while on the left, Campus Lane 2 is mostly idle. The legend on the left maps each entity type: regular visitors, panda with stroller heading to the Wide gate, Psyduck for booking issues, purple campus users, and Pikachu at the photo spot.
- **[Key `5` — Gate Zoom]**: Zooming into the gates, failed scans transfer to the Wide gate, while denied visitors leave via the side gate — with 10 percent host-booking visitors rerouting to the campus entrance.
- **[Key `2` — Dashboard]**: Switching to the slate-gray baseline dashboard, across 30 replications S0 averages **4.21 minutes** visitor wait and **3.54 seconds** campus wait.

> **[ACTION: `Alt+Tab` back to Slide 7]**  
Of course, as emphasized in class, we never draw conclusions from a single animation run — all policy evaluations rely on 30 replications.

---

### Slide 7 · Multi-Strategy Improvement Design *(5:00 – 5:45, ~45 sec)*
Seeing those bottlenecks live, we designed **three low-cost operational levers** — requiring zero new gates or construction:
- **S1, Pre-Entry ID Reminder**: App pop-ups and queue prompts so visitors have IDs ready before the scanner — modeled as a 10 percent scan-time reduction, and tested across 5 and 15 percent.
- **S2, Active Lane Guidance**: Ground arrows and staff cueing to enforce strict shortest-lane routing across Middle and Right gates.
- **S3, Dynamic Gate Sharing**: Borrowing Campus Lane 2 during visitor surges via a hysteresis (`/ˌhɪstəˈriːsɪs/` 滞回) switch — **open at 40 visitors, close at 15** — while strictly enforcing non-preemptive (`/ˌnɒn priːˈemptɪv/` 非抢占式) campus priority.

Finally, **S4 Combined** integrates all three levers. Applying the multi-objective constraint reformulation from Lecture 13, we frame this as: **minimize visitor sidewalk wait, subject to campus wait ≤ 5 seconds and over-30-second risk ≤ 2 percent**.

---

### Slide 8 · S0–S4 Ablation & Output Analyzer *(5:45 – 6:45, ~60 sec)*
Here are the 30-replication ablation (`/æbˈleɪʃən/` 消融) results from S0 through S4.
- **S2 Guidance alone** saves just **0.04 minutes**, because both ID gates are already saturated near 88 percent utilization.
- **S1 Reminder alone** saves **0.44 minutes** — over 10 percent — with zero impact on campus users.
- **S3 Dynamic Sharing** is the single largest lever, cutting wait by **1.27 minutes**, though campus wait nudges (`/nʌdʒ/` 略微推高) slightly above our limit at **5.07 seconds**.
- Combining all three in **S4** achieves **2.57 minutes** — a **39 percent reduction** overall, slashing early-peak wait from **18.5 down to 11.3 minutes** — while pulling campus wait back to **4.92 seconds** and over-30-second risk to **1.91 percent**.

On the right is the native **Arena Output Analyzer Paired-t** comparison on our 30-replication `.dat` files: the 95 percent confidence interval for `S0 minus S4` is **1.64 ± 0.06 minutes**, clearly rejecting H0 at the 0.05 level.

---

### Slide 9 · Threshold Sensitivity & Practical Selection *(6:45 – 7:40, ~55 sec)*
Next, how sensitive is S4 to the exact sharing thresholds `(Open, Close)`?  
Since Arena Student Edition removes OptQuest, we applied the **Process Analyzer control-sweep method** from Lecture 13 — sweeping `Ctrl_TidalOpen` and `Ctrl_TidalClose` across six threshold pairs, 30 replications each.

Look at Panel A and Panel B, which display **95 percent confidence intervals** for both KPIs:
- On **visitor wait** (Panel A), all six pairs tie statistically between **2.55 and 2.57 minutes** — less than 1.6 seconds apart — because the Sunday peak starts at 266 people, well above any opening threshold.
- On **campus wait** (Panel B), the most aggressive pair **(20, 10)** trends above both reference targets (**5.16 seconds**, **2.04 percent >30s**) for negligible visitor gain. Meanwhile, **(30, 15)** through **(60, 25)** form a **statistically flat plateau** (`4.92–4.96 ± 0.26 seconds`, overlapping CIs).
- Operationally, a flat plateau is great news: S4 is **highly robust to visual headcount estimation errors** on the sidewalk. We select **(40, 15)** as our **practical operating point** — not because 4.92 seconds statistically beats 4.94, but because it sits at the lowest point average while giving guards a clean 25-person hysteresis buffer against rapid sign flipping.

---

### Slide 10 · Live Arena Demo 2: S4 Sharing in Action *(7:40 – 8:55, ~75 sec)*
Now let's watch our optimized **S4 Combined** model run live and compare it directly with S0.

> **[ACTION: `Alt+Tab` → Arena `WestGate_S4_Combined.doe` → Press `Go`]**
- **[Key `1` — Peak Surge, Q ≥ 40]**: Right at peak, notice the **orange sharing lamp** beneath the Shared lane lights up, and visitors smoothly branch along the purple `"When open"` path into the Shared gate while campus users retain priority.
- **[Key `1` — Auto Close, Q ≤ 15]**: Fast-forwarding past the peak, once the sidewalk queue drops to 15, the lamp switches back to **gray** — closing sharing automatically so Campus Lane 2 returns exclusively to students and faculty.
- **[Key `2` — Tsinghua Purple Dashboard]**: On the S4 dashboard, you can watch queue dissipation (`/ˌdɪsɪˈpeɪʃən/` 消散) speed up dramatically, with the live `SHARING` lamp and `Open ≥ 40 / Close ≤ 15` controls bound directly to our model variables.

> **[ACTION: `Alt+Tab` back to Slide 11]**

---

### Slide 11 · Robustness & 1.3× Surge Stress Test *(8:55 – 9:25, ~30 sec)*
To verify that S4 holds up beyond one Sunday, we ran **16 scenarios** at 30 replications each.  
Under a **1.3× holiday surge** on the left, baseline **S0 stalls** — average wait jumps to **12.44 minutes**, leaving **323.7 visitors stranded** at 14:30. Under **S4**, wait drops **69.5 percent** to **3.80 minutes** and remaining backlog falls **91 percent** to **29.5 people**.  
On the right, switching to stochastic (`/stəˈkæstɪk/` 随机的) 5-minute arrivals (−39%), 30 percent denied rerouting, or uncalibrated flat service times (`1.42 → 0.77 min`, −46%) preserves the **consistent policy ranking** — though the exact magnitude naturally depends on arrival and calibration assumptions.

---

### Slide 12 · Zero-Hardware Rollout & Core Impact *(9:15 – 9:55, ~40 sec)*
Pulling everything together: on **Sunday replay**, S4 cuts visitor wait by **39 percent** (`4.21 → 2.57 min`) while keeping campus access at **4.92 seconds** (`1.91% > 30s`). Under the **1.3× surge stress test**, it cuts end-of-period backlog by **91 percent** (`324 → 30 people`).

Best of all, **Phase 1 requires zero new hardware**:
1. Mark two stanchion (`/ˈstæntʃən/` 排队护栏) lines at the **40-person** and **15-person** sidewalk points — guards flip the `"Shared (Campus Priority)"` sign by sight, with no electronic counters needed;
2. Add an ID-ready pop-up 30 minutes before entry plus a 5-second queue audio prompt;
3. Place ground arrows at the queue head to split Middle and Right traffic evenly.

As an optional **Phase 2 software extension**, Campus Security could also unify host-booking and official-booking checks at the visitor gates — eliminating roughly 26 to 77 misrouted second-queue trips per peak while keeping dedicated campus lanes intact.

---

### Slide 13 · Limitations, Method Boundaries & Next Steps *(9:55 – 10:30, ~35 sec)*
Before concluding, we want to be candid (`/ˈkændɪd/` 坦诚的) about our model boundaries:
1. **Same-day calibration is not independent validation**: our `0.55` recovery factor describes Sunday's queue dissipation rather than observed scanner speedup, and gaps remain at the 13:17 snapshot (`209 vs. 262`) and late-window pass counts (`267 vs. ~379`).
2. **Cross-day and scenario assumptions**: campus and photo flows were sampled on Saturday, while S1's 10% gain, S0 lane bias, and the 10% denied-reroute share are scenario assumptions bounded by our sensitivity runs.
3. **Tool boundary**: Arena Student Edition's standalone `Pan.exe` hits limit `19156:BBLORK` on our 3-submodel `.p` file, so we ran the identical PAN control sweep via Arena COM (`DemoLimitsExceeded = False`).

Our concrete next steps are an independent peak-day count across 13:15–13:35 and a low-risk weekend field pilot of the 40/15 flip-sign.

---

### Slide 14 · Thank You & Live Q&A *(10:30 – 15:00 · Closing + ~4.5 min Q&A)*
Thank you very much for listening!  
We welcome your questions — both `S0 Baseline` and `S4 Combined` are open live in Arena right now, so we can pull up the 2D stage, dashboard, flowchart, or gate zoom at any time.

---

## 2. 5-Minute Q&A Cheat Sheet

### Q1. Did you run Process Analyzer (PAN) directly? Why COM batch instead of `.pan`?
> Yes — we built every control variable (`Ctrl_BorrowMode`, `Ctrl_TidalOpen`, `Ctrl_TidalClose`, etc.) in PAN-compatible form and tested our compiled `.p` file inside native `Pan.exe`. However, Arena 16.20 Student Edition's standalone `siman.exe` triggers error `19156:BBLORK` (element limit) on our full 3-submodel replay `.p` file, even though `Arena.exe` runs it cleanly with `DemoLimitsExceeded = False`. Therefore, we executed the **exact same PAN control-sweep matrix** via Arena COM automation across 30 replications per configuration and applied PAN's confidence-interval and constrained-selection logic.

### Q2. Why did you use piecewise (`/ˈpiːswaɪz/` 分段的) calibration factors (`2.077 / 0.55 / 1.30`)? Aren't you overfitting?
> Using raw uncalibrated stopwatch times alone produced a queue MAE of 53.2 people because the early peak dissipated much more slowly than mid-day spot timing suggested, followed by rapid clearing. We tested 8 candidate combinations and treat the piecewise factors strictly as a **descriptive dissipation pace**, not a physical claim about scanner speed. Crucially, we also ran an uncalibrated flat-service control (`Cal_100` vs. `Sens_Flat_S4`), where S4 still reduces visitor wait by **46%** (`1.42 → 0.77 min`), confirming that our policy ranking does not depend on calibration.

### Q3. How did you handle Arena Student Edition's 150 concurrent entity limit with 266+ visitors in line?
> Inside **Submodel 1**, we split the sidewalk queue into two layers: only the front **45 visitors** exist as live Arena entities in the visible snake queue, while upstream arrivals beyond 45 are stored in a **3,500-slot FIFO array** (`Arr_EnterTime`, `Arr_VType`) with incrementing head and tail indices. Whenever someone leaves the front queue, an upstream visitor is immediately promoted into a live entity with their exact original arrival timestamp — zero accuracy loss, and it even handles our **1.3× stress test** (346 initial backlog) with zero limit errors.

### Q4. Where did the 10% denied-visitor reroute share come from?
> Field collectors confirmed that visitors holding a host reservation occasionally join the tourist line by mistake, exit via the side gate, and walk 10–20 seconds to the campus queue. Since CSV counts cannot tag individuals, we ran a Saturday timestamp-matching check against circularly shifted null baselines, yielding roughly **10%** (~9.8% by batch, 11.7% by headcount). Because this parameter is uncertain, we treated 10% as a scenario assumption and ran a **30% sensitivity test**, where S4 adds only **+0.38 seconds** to campus wait (`5.30 s`).

### Q5. How do you distinguish Verification and Validation in your project?
> **Verification** checks whether we built the model right: our script `07_verify_delivery.py` verifies exact flow conservation across all 480 replications, isolated random streams (Streams 8, 9, 10), and bit-exact agreement between Demo Run 1 and Batch Run 1. **Validation** checks whether the model mimics reality: we compared S0 against 16 field queue snapshots (MAE 9.81), 14 tracked waits, and 6 complete five-minute split windows — while candidly noting that same-day calibration is not independent out-of-sample validation.

### Q6. Your animation looks polished — can we judge S4 just by watching the animation?
> Definitely not. As Lecture 13 warns — *"don't trust animation too much"* — an animation shows only one stochastic (`/stəˈkæstɪk/` 随机的) sample path. We use the 2D animation to check routing intuition and communicate clearly with non-technical stakeholders like West Gate security, while every quantitative claim and policy decision rests strictly on **30-replication means, 95% confidence intervals, and Output Analyzer Paired-t tests**.

### Q7. Why not let host-booked visitors pass directly at visitor gates, or merge campus and visitor lanes completely?
> Two reasons. First, merging all lanes completely would break Tsinghua's policy priority of fast, predictable campus access — our S4 semi-pooled design (one dedicated campus lane + one priority-protected shared lane) already captures most pooling benefits while holding campus wait under 5 seconds. Second, allowing host-booked visitors to pass at visitor gates requires backend verification software integration; our sensitivity runs (10% vs. 30% reroute) show eliminating reroutes changes overall mean wait by under 0.2 seconds, so we kept Phase 1 strictly zero-hardware/zero-software and documented booking unification as a clean Phase 2 UX upgrade (Slide 12).
