# -*- coding: utf-8 -*-
"""Build the completely rewritten dual-speaker defense scripts (EN + ZH) via officecli."""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLIDES_DIR = ROOT / "slides"
TMP_DIR = ROOT / "processed_data" / "_tmp_global"
TMP_DIR.mkdir(parents=True, exist_ok=True)

OUT_EN = SLIDES_DIR / "WestGate_Script_EN.docx"
OUT_ZH = SLIDES_DIR / "WestGate_Script_ZH.docx"

# Editorial Tsinghua Palette for clean printable Word handbooks
C_PURPLE = "4B2168"
C_PURPLE_BG = "F3EEF7"
C_TEAL = "1B7A6E"
C_TEAL_BG = "ECF5F3"
C_RUST = "B85224"
C_RUST_BG = "FAF1E9"
C_INK = "231D29"
C_SUB = "554C5E"
C_BORDER = "D9CFE2"
C_WHITE = "FFFFFF"

FONT_EN = "Segoe UI"
FONT_ZH = "Microsoft YaHei"


# ---------------------------------------------------------------------------
# Authoritative Dual-Speaker Script (100% synced with the 16-slide PPTX notes)
# Target: ~930–980 spoken English words + ~110s live Arena demos = 9:30 total!
# ---------------------------------------------------------------------------
SLIDE_SCRIPTS = [
    {
        "num": 1,
        "speaker": "Speaker A",
        "time": "0:00 – 0:20",
        "dur": "20 s",
        "title_en": "Cover · Tsinghua West Gate Queue Simulation & Optimization",
        "title_zh": "封面 · 清华西门周末排队仿真与通道优化",
        "cue_zh": (
            "【上台前准备】预先在后台打开两份 Arena 模型（WestGate_Baseline.doe 与 WestGate_Optimized.doe），"
            "均停在视角 1（未启动状态）。\n"
            "【节奏与站位】两位主讲人并肩站立，Speaker A 微笑自然开场，全程使用全团视角（we / our team）。"
        ),
        "en": [
            "Good morning Professor, TA, and everyone.",
            "On weekend afternoons at Tsinghua's West Gate, visitors wait in a long line while students and teachers walk right through next door.",
            "Our team asked a simple question: without building any new gate, can we balance visitor lanes and share one quiet campus lane without slowing campus users?"
        ],
        "zh": (
            "各位老师、助教、同学们好！周末午后在清华西门，一边是游客排长队几乎不动，一栏之隔的师生却随到随走。"
            "我们小组想回答一个很直接的问题：不建一台新闸机，能不能先把游客通道走均衡，再借一条空闲的师生道，同时不拖慢校内师生？"
        ),
    },
    {
        "num": 2,
        "speaker": "Speaker A",
        "time": "0:20 – 1:10",
        "dur": "50 s",
        "title_en": "01 · Background & Current Reality",
        "title_zh": "01 · 背景与西门现状反差（Arena Animate 现场图）",
        "cue_zh": (
            "【画面指向】先指左侧原版 Arena 2D 现场图，交代左 2 条师生道（Fixed / Lane 2）、右 3 条游客道（Wide / Middle / Right）；"
            "再顺着右侧卡片自上而下念清三个数字反差（266 人、中道 90.6% vs 右道 40.4%、师生 2.17 秒与二号道 32%）和师生保护红线。"
        ),
        "en": [
            "Look left at West Gate's five lanes from our Arena model: two campus lanes on the left—Fixed and Lane 2—and three visitor lanes on the right—Wide, Middle, and Right. Visitors join one sidewalk line, and wait ends at the front.",
            "On the right is our Sunday baseline: 266 visitors were already waiting after 1 p.m., averaging almost 3 minutes. Middle is over 90% busy, while Right is only 40% busy. Meanwhile, campus users wait just 2.2 seconds, and Lane 2 is busy only a third of the time.",
            "Our hard rule: keep campus wait under 10 seconds ideal, and never above 15 seconds."
        ],
        "zh": (
            "先看左侧来自 Arena 模型的西门五通道实景：左边两条师生道（固定道与二号道），右边宽道、中道、右道三条游客道，游客先排一条蛇形主队，等待在队首结束。"
            "看右侧周日现状：13 点刚过就有 266 名游客排队，均值近 3 分钟；中道忙超九成，右道只忙四成；而师生仅等 2.2 秒，二号道只忙约三分之一。"
            "我们的硬底线：师生等待理想不超过 10 秒，红线不超过 15 秒。"
        ),
    },
    {
        "num": 3,
        "speaker": "Speaker A",
        "time": "1:10 – 2:10",
        "dur": "60 s",
        "title_en": "02 · Field Data & Arena Input Analyzer",
        "title_zh": "02 · 现场数据采集与 Arena Input Analyzer",
        "cue_zh": (
            "【画面指向】本页保留两张原汁原味截图：左上指手机三端打点器，说明我们真的去现场记录了毫秒数据；"
            "左下指 5 分钟波浪到达（51 跳到 116 人、超六成结伴）；右侧指 Arena Input Analyzer 原生窗口，用大白话讲清“左高右拖尾”，强调零人为变速倍率。"
        ),
        "en": [
            "Three teammates stood at West Gate with our custom mobile timer—top left—logging arrivals, queues, and scans to the millisecond.",
            "On Sunday we logged 831 groups, nearly 1,400 visitors. Bottom left shows sharp waves from 51 to 116 people in five minutes, and over 60% come in groups of two or more. So Arena replays every group's exact time and size.",
            "On the right is the real Arena Input Analyzer window for 117 campus scans. Most pass in 3 to 6 seconds, while slow scans pull a long right tail. We use these raw fits directly, with zero artificial speed factors."
        ],
        "zh": (
            "三位队友用自研的三端手机打点器（左上原图）在西门记录毫秒级到达、队长和刷证耗时。"
            "周日共采集 831 批、近 1,400 名游客。看左下，客流呈波浪涌来（五分钟 51 跳到 116 人），且超六成结伴，因此 Arena 精确回放每批时间与人数。"
            "右侧是 Arena Input Analyzer 对 117 次师生刷卡的原生拟合窗口：大多数 3 到 6 秒通过，少数慢扫拉出长右尾。模型直接用原始拟合分布，不加人造变速倍率。"
        ),
    },
    {
        "num": 4,
        "speaker": "Speaker A",
        "time": "2:10 – 3:10",
        "dur": "60 s (含实机 ~50 s)",
        "title_en": "03 · Live Arena Demo 1 · Baseline Model (S0)",
        "title_zh": "03 · 实机演示 1 · 基线模型（WestGate_Baseline.doe）",
        "cue_zh": (
            "【中文实机操作提醒——请务必提前练熟！】\n"
            "1. 切屏到 WestGate_Baseline.doe，先在空白画布点一下确保键盘焦点在 Arena 内，按 F5（或点顶部 Go）启动。\n"
            "2. 【先快速演示】按键盘 > 键（或向右拉顶部速度滑块）跑快！按热键 1 看全局 266 人长队卡在中道，再按热键 2 看仪表盘紫色队列曲线迟迟下不来。\n"
            "3. 【再放慢看细节】按键盘 < 键（或向左拉回滑块）放慢速度！按热键 5 放大五闸机区：慢动作指给老师看中道满负荷、右道与师生二号道空闲、推车/刷证失败转左宽道、小门橙线送 10% 师生预约转排。\n"
            "4. 最后闪按热键 4 展示 Arena 流程图与三个子模型（可按需提一句热键 3 同屏），按 Pause 暂停，切回 PPT 第 5 页！"
        ),
        "en": [
            "Let's run WestGate_Baseline.doe live in Arena.",
            "[Go → Fast > → Key 1 & 2] Speeding up on Keys 1 and 2, watch the 266-person line stay heavy while campus runs smoothly.",
            "[Slow < → Key 5] Slowing down on Key 5, Middle stays packed while Right and Campus Lane 2 stay mostly empty. Strollers and failed scans move to Wide, and the side exit sends host-booked guests to campus.",
            "[Flash Key 4] Key 4 flashes our flowchart and three submodels. Now let's diagnose why."
        ],
        "zh": (
            "现在切换 Arena 实机运行基线模型。先加速看热键 1 和 2：266 人的长队久久压在人行道上，师生一侧却很顺畅。"
            "现在放慢速度按热键 5 放大闸机：中道一直排满，右道和师生二号道却很空；推车和刷证失败去左宽道，小门橙线把误排的师生预约访客送去师生道。"
            "闪按热键 4 展示流程图和三个子模型，下面回 PPT 诊断原因。"
        ),
    },
    {
        "num": 5,
        "speaker": "Speaker A → Handoff to B",
        "time": "3:10 – 4:15",
        "dur": "65 s",
        "title_en": "04 · Baseline Diagnosis, Calibration & Validation",
        "title_zh": "04 · 基线诊断、校准验证与交接",
        "cue_zh": (
            "【画面指向】先指右上“27.2 > 23.2 / min”抛出反直觉悖论：不是硬件少，是内部偏载；再指左下利用率条与左上曲线；"
            "讲完 70% 校准、周六跨日验证和 13:22 诚实缺口后，【自然把话筒/翻页笔交给 Speaker B】！"
        ),
        "en": [
            "Here is the surprise: on paper, Middle and Right together process 27 people per minute—more than Sunday's 23-person peak. West Gate is not short on gates.",
            "The real bottleneck is lane skew: because visitors stick to Middle, it hits 90.6% busy while Right sits at 40%.",
            "Across eleven bias levels, 70% fits Sunday best and cuts our independent Saturday check from 5.46 down to 4.44 people. All 930 runs keep 100% flow conservation via a 3,500-slot FIFO array for Arena's 150-entity limit. Honestly, our model misses the 1:22 to 1:33 drop, and we kept that open instead of faking speedups.",
            "Now my teammate will show how we fix this with zero construction."
        ],
        "zh": (
            "刚才的演示揭示了一个反直觉瓶颈：中右两道合并理论能力是 27.2 人/分钟，高于周日 23.2 人/分钟的最高波峰，西门并不缺闸机。"
            "真正堵死的是内部偏载——大家扎堆中道（90.6%），右道只忙 40%。11 档偏置测试中 70% 最贴合周日，且把周六跨日误差从 5.46 降到 4.44 人。"
            "依靠 3,500 位 FIFO 数组缓冲绕过学生版 150 实体限额，全部 930 轮 100% 流量守恒。我们也诚实保留 13:22–13:33 的急降缺口，不用人造倍率遮掩。"
            "下面交给我队友讲解零基建优化方案。"
        ),
    },
    {
        "num": 6,
        "speaker": "Speaker B",
        "time": "4:15 – 5:10",
        "dur": "55 s",
        "title_en": "05 · Optimization Directions (Process Analyzer Design)",
        "title_zh": "05 · 四项零基建优化方向与 Process Analyzer 设计",
        "cue_zh": (
            "【接棒提示】Speaker B 微笑接棒！按 S1 → S2 → S3/S4 → ALL 四张卡片用大白话讲清四招，不念复杂控制变量名。"
        ),
        "en": [
            "Thanks! To fix West Gate with zero construction, we tested four levers in one Arena model using Process Analyzer controls—31 scenarios, 30 runs each.",
            "First, S1 sends early ID reminders—assumed 10% faster, also tested at 5 to 20%.",
            "Second, S2 uses floor arrows and a marshal to split Middle and Right evenly—zero cost, zero campus impact.",
            "Third, S3 and S4 open Campus Lane 2 only when Middle and Right hold at least two people each and under three wait at Shared—while campus users always go next.",
            "Fourth, Full and Dynamic combine all three levers plus letting visitor gates read valid host bookings."
        ],
        "zh": (
            "谢谢！围绕零基建思路，我们按 Process Analyzer 控制变量思路在同一模型里测试了 31 组情景（每组 30 轮），包含四招："
            "第一，S1 提前备证提醒，假设快 10%（另测 5%–20%）；第二，S2 用地贴箭头和引导员均衡中右道，零成本零师生影响；"
            "第三，S3/S4 在三重护栏下借用师生二号道（中右各至少 2 人且共享道少于 3 人，师生始终优先），对比全时开放与 18 组动态阈值；"
            "第四，Full 与 Dynamic 叠加三招并打通师生预约就地核验。"
        ),
    },
    {
        "num": 7,
        "speaker": "Speaker B",
        "time": "5:10 – 6:20",
        "dur": "70 s (含实机 ~60 s)",
        "title_en": "06 · Live Arena Demo 2 · Optimized Model (Full Sharing)",
        "title_zh": "06 · 实机演示 2 · 优化模型（WestGate_Optimized.doe）",
        "cue_zh": (
            "【中文实机操作提醒——高光演示环节！】\n"
            "1. 切屏到 WestGate_Optimized.doe，点一下画布获焦，按 F5（Go）启动。\n"
            "2. 【先快速演示】按 > 加速！按热键 1 看全局：中右道瞬间均衡、紫线分流亮起，266 人长队在模拟时间 13:12 左右就快速清零！按热键 2 看紫色仪表盘：队列面积图断崖下降，上方 SHARING 灯条、En route（在途）与 In line（共享排队）实时跳动。\n"
            "3. 【再放慢看细节】按 < 放慢速度！按热键 5 放大五闸机区（或按 3 同屏）：慢动作指给老师看——只有在途+共享排队少于 3 人时才放人过紫线，师生一来立刻排到最前面优先通过；可达鸭现在只走红线离场，不再折返！\n"
            "4. 按 Pause 暂停，切回 PPT 第 8 页讲 30 轮正式统计！"
        ),
        "en": [
            "Now let's run WestGate_Optimized.doe on the exact same Sunday crowd.",
            "[Go → Fast > → Key 1 & 2] Running fast on Keys 1 and 2, watch the 266-person line clear out by around 1:12, while the purple dashboard tracks waits plus visitors en route and in line at Shared.",
            "[Slow < → Key 5] Slowing down on Key 5: Middle and Right stay balanced, the purple path obeys our 3-person cap, campus users always go next, and yellow ducks now exit only. Let's check our 30-run numbers."
        ],
        "zh": (
            "现在实机运行优化版 Full Sharing 模型，面对完全相同的周日客流。先加速按热键 1 和 2：中右道立刻均衡，266 人的长队在 13:12 左右迅速清零，紫色仪表盘实时显示等待与共享在途/排队人数。"
            "再放慢速度按热键 5 看闸机细节：紫色共享路径严格遵守 3 人上限，师生一来立刻优先通过，可达鸭现在仅代表无预约离场。下面回 PPT 看 30 轮结果。"
        ),
    },
    {
        "num": 8,
        "speaker": "Speaker B",
        "time": "6:20 – 7:35",
        "dur": "75 s",
        "title_en": "07 · Optimization Results & Arena Output Analyzer",
        "title_zh": "07 · 优化结果对比与 Arena Output Analyzer 检验",
        "cue_zh": (
            "【画面指向】先扫左侧 8 方案柱状图，强调核心反直觉“S2 单独均衡就砍半等待（2.96→1.42），胜过单独借道 S3（1.75）”；"
            "再指右上 −76.5% 与 3.30 s；最后指右下原生 Arena Output Analyzer 窗口念出区间 [2.13, 2.40] 分钟！"
        ),
        "en": [
            "Here are our 30-run results across all eight main policies.",
            "Look left: balancing Middle and Right alone in S2 cuts wait in half—from 2.96 to 1.42 minutes—with zero campus impact. That beats borrowing a campus lane alone in S3: fix internal skew first.",
            "Combining all levers in Full drops wait to 0.70 minutes—a 76.5% cut, saving 2.27 minutes per visitor, with ending queue down from 35 to just 2.",
            "Bottom right is the native Arena Output Analyzer paired t-test: 95% CI is 2.13 to 2.40 minutes, strongly rejecting zero. Top right: campus wait rises just 1.13 seconds to 3.30 seconds, with 29 of 30 runs hitting ideal."
        ],
        "zh": (
            "这是 8 套主方案的 30 轮结果。先看左图：单靠 S2 均衡引导就能把等待砍半（2.96 降到 1.42 分钟）且零师生影响，甚至强于单独借道 S3（1.75 分钟）——先理顺内部再借外部。"
            "Full 降至 0.70 分钟，降幅 76.5%，每人省 2.27 分钟，期末滞留从 35 人降到 2 人。"
            "右下是 Arena Output Analyzer 原生配对 t 检验窗口：95% 区间 2.13 到 2.40 分钟，高度显著。右上师生仅多等 1.13 秒至 3.30 秒，30 轮中 29 轮达理想档。"
        ),
    },
    {
        "num": 9,
        "speaker": "Speaker B",
        "time": "7:35 – 8:50",
        "dur": "75 s",
        "title_en": "08 · Stress Boundaries & Zero-Construction Rollout",
        "title_zh": "08 · 压力测试边界与零基建三步落地",
        "cue_zh": (
            "【画面指向】先指左下（游客 +30% Full 照样稳在 1.11 分钟，S0 崩溃到 12 分钟），再指左上（师生 1.5–1.8× 切 Dynamic 10/5，超 1.8× 暂停借道）；"
            "最后顺着右侧 01 → 02 → 03 简洁收束三步零基建落地与诚实边界。"
        ),
        "en": [
            "We also ran 780 extra stress-test runs to see where our plan breaks.",
            "Bottom left: even if visitor demand surges 30% under random arrivals, Baseline collapses to 12 minutes while Full holds at 1.11 minutes.",
            "Top left: campus load sets the real limit. Up to 1.5 times normal campus traffic, Full stays safe with zero sign-flipping. From 1.5 to 1.8 times—like graduation or peak class changes—Dynamic 10/5 protects campus wait better. Above 1.8 times, pause sharing.",
            "So we recommend a zero-construction three-step rollout: first balance Middle and Right with arrows and reminders; second add Lane 2 sharing matched to campus load; third unify host-booking checks—after checking scanner support, bike-pedestrian safety, and one more weekend of counts."
        ],
        "zh": (
            "我们还加跑了 780 轮压力测试摸清边界。看左下：即便游客需求在随机日程下激增 30%，现状崩溃到 12 分钟，Full 依然稳在 1.11 分钟。"
            "看左上：真正决定切换的是师生客流。1.5 倍以内用 Full 省心免翻牌；1.5 到 1.8 倍切 Dynamic 10/5 保护师生；超 1.8 倍暂停借道。"
            "据此给出零基建三步落地：先做中右道引导与备证提醒；再按师生客流启用二号道共享；最后打通预约核验——推广前需实测闸机兼容、人车安全并补测一个周末。"
        ),
    },
    {
        "num": 10,
        "speaker": "Speaker B (+ Speaker A)",
        "time": "8:50 – 9:30",
        "dur": "40 s",
        "title_en": "Summary & Q&A Hub",
        "title_zh": "总结与 Q&A（点击按钮跳转隐藏附录 A1–A6）",
        "cue_zh": (
            "【收尾与答疑分工】稳稳在 9:30 左右结束，留 30 秒缓冲绝不超时！停在 Slide 10 进入 5 分钟 Q&A："
            "数据/现场/校准类由 Speaker A 接，策略/统计/边界类由 Speaker B 接，按需点击下方 6 枚浅雾紫圆角按钮跳转 A1–A6，答完点右上角 Back 或 Q&A Hub 回来！"
        ),
        "en": [
            "To wrap up: without building any new gate, Full Sharing cuts visitor wait by over three-quarters—saving more than two minutes per person—for just over one extra second for campus users, with clear rules for heavier commute peaks.",
            "Both Arena models and six backup slides are ready. Thank you—our team welcomes your questions!"
        ],
        "zh": (
            "一句话总结：不建一台新闸机，Full 全时组合帮游客缩短四分之三以上等待、每人省两分多钟，师生仅多等一秒出头，并为高师生负荷划清了切换边界。"
            "两份实机模型和六页附录都已备好，谢谢大家，欢迎提问！"
        ),
    },
]

# ---------------------------------------------------------------------------
# 12 Direct, Tough Q&A Pairs (Plainspoken English + Chinese Strategy Notes)
# ---------------------------------------------------------------------------
QA_ITEMS = [
    {
        "id": "Q1",
        "tag": "【费总必考】现场行为与 70% 偏置",
        "app": "Jump → A3 & A6",
        "q_en": "Why do visitors strongly prefer the Middle lane even when Right is open? Isn't a 70% bias hard to justify?",
        "q_zh": "为什么游客明显偏向中道（70% 坚持中道），右道空着也不走？这怎么解释？",
        "tip_zh": (
            "【最加分的诚实答法】不要硬编高大上的心理学理论！直接坦白：这就是现场真实发生的现状——我们打点器同学在现场肉眼体感非常明显"
            "（蛇形队首正对中道，游客下意识跟着前面走、不太会主动绕到右道），而且周日 11 档校准和周六跨日独立数据都直接证实了它；"
            "顺手点 A6 说明即使偏置改为 60% 或 80%，政策结论排序也丝毫不变！"
        ),
        "a_en": (
            "Honestly, that is simply what happens on site—it is hard to prove one single psychological cause, and we do not pretend to have a deep theory for it. "
            "Our field timers saw it clearly with their own eyes: the sidewalk snake line points straight at the Middle gate, so visitors naturally follow the person ahead and hesitate to step over to the Right gate. "
            "Our data backs up that exact feeling: testing 0% to 100% middle bias, 70% gave the lowest Sunday error, and freezing that same 70% cut our independent Saturday error from 5.46 down to 4.44 people. "
            "Even if real bias is 60% or 80% instead of 70% (Appendix A6), the ranking of our policies does not change at all."
        ),
    },
    {
        "id": "Q2",
        "tag": "【核心难题】哪些关键假设会改变结论？",
        "app": "Jump → A6",
        "q_en": "Which key assumptions in your model could actually change your numbers or your recommendation?",
        "q_zh": "你们模型里有哪些关键假设，一旦变了就会改变数据结果或最终结论？",
        "tip_zh": (
            "【答辩高分逻辑】把假设分成“不改变结论 vs 会改变幅度/落地前提”两层，直接点开 A6 表对照讲，显得团队极度客观扎实！"
        ),
        "a_en": (
            "We tested our assumptions directly in Appendix A6. Two things do NOT flip our recommendation: first, the 10% ID-reminder speedup is an assumption, yet even a conservative 5% gain still helps steadily (2.61 min); "
            "second, unified host-booking checks—our Separate control keeps bookings unlinked and still achieves 0.72 min versus 0.70 in Full, barely one second apart. "
            "What DOES change the numbers or rollout is: (1) how skewed real lane choice is (60% vs. 80% bias shifts Baseline wait from 2.22 to 5.40 min, changing total minutes saved); and (2) confirming physically that Campus Lane 2 scanners can read visitor IDs."
        ),
    },
    {
        "id": "Q3",
        "tag": "【核心难题】哪些关键数据变化会打破结论？",
        "app": "Jump → Slide 9 & A6",
        "q_en": "What changes in real-world traffic data would break your Full-Sharing recommendation?",
        "q_zh": "哪些现实客流数据如果发生变化，会让你们推荐的“全时共享”不再适用？",
        "tip_zh": (
            "【甩出 780 轮压力测试硬边界】游客多 +30% 都打不垮 Full，真正决定要不要切换的是【师生客流强度】！记住三个区间：≤1.5× 用 Full，1.5–1.8× 切 Dynamic 10/5，>1.8× 停借道！"
        ),
        "a_en": (
            "Our 780-run stress test gives a very clean boundary. Higher visitor crowds do NOT break Full—even at +30% random visitor demand, Baseline explodes to 11.9 minutes while Full stays at 1.11 minutes with campus wait at 3.8 seconds. "
            "What DOES break Full is a campus commute surge: up to 1.5 times normal campus traffic (658 people/hr), Full stays safe. Between 1.5 and 1.8 times, campus waits over 30 seconds climb past our threshold first, so campus should switch to Dynamic 10/5. Above 1.8 times, pause sharing completely. "
            "Also, since our main test comes from one Sunday window, collecting one more weekend of counts is our top next step."
        ),
    },
    {
        "id": "Q4",
        "tag": "验证诚实度：13:22 队伍暴跌缺口",
        "app": "Jump → Slide 5 & A3",
        "q_en": "At 1:22 p.m., your field count was 236 people while Baseline predicted 108—why is there such a big gap?",
        "q_zh": "13:22 现场有 236 人，模拟只有 108 人，这么大差距怎么解释？",
        "tip_zh": (
            "【不回避、用质量守恒反推】指出 13:22–13:33 十分钟内实测掉了 225 人、加上新到共 341 人离开，合 33.2 人/分钟，已经超过中右双道满载 27.2 人/分钟的物理上限！我们拒绝用虚假变速倍率硬凑曲线。"
        ),
        "a_en": (
            "Between 1:22 and 1:33, field counts dropped from 236 down to 11 in ten minutes. Adding new arrivals, simple flow balance implies 33.2 people per minute left the line—faster than the 27.2 per minute physical ceiling of Middle and Right combined. "
            "That points either to visual overestimation when counting a 200+ line or an unlogged brief manual speedup by guards. Earlier we tried artificial speed multipliers to force a tighter curve, then removed them because field timestamps showed no sudden 3-second scans. We prefer showing this gap honestly."
        ),
    },
    {
        "id": "Q5",
        "tag": "方案抉择：Full vs Dynamic 10/5",
        "app": "Jump → A5",
        "q_en": "Why recommend Full-Time Sharing instead of Dynamic (10 open / 5 close)? Isn't Dynamic safer for campus?",
        "q_zh": "为什么常规周末推荐全时共享 Full，而不是更保守的动态开关 Dynamic 10/5？",
        "tip_zh": (
            "【戳破字面误解】先澄清“Full-time 全时”不是一直有游客占着师生道，而是“全时段保持借道资格”，依然受三重护栏限制（中右各≥2人且共享<3人）！再给 3 个理由：更快、零人工翻牌、师生仅多 0.7s。"
        ),
        "a_en": (
            "First, 'full-time' only means sharing stays eligible—visitors still cannot cross unless Middle and Right both have at least two people and fewer than three wait at the shared gate. "
            "On a regular weekend, Full beats every dynamic pair (0.70 vs. 0.76 min), adds only 0.7 extra seconds for campus users (3.30 s, far below our 10-second ideal), and removes the burden of guards counting lines and flipping signs almost five times an hour. "
            "Then, whenever campus traffic rises into the 1.5 to 1.8x range, Dynamic 10/5 is ready as our step-down mode."
        ),
    },
    {
        "id": "Q6",
        "tag": "反直觉机理：为什么 S2 胜过 S3？",
        "app": "Jump → Slide 8",
        "q_en": "Why does Lane Guidance alone (S2: 1.42 min) beat Full-Time Sharing alone (S3: 1.75 min)?",
        "q_zh": "为什么只做内部均衡引导（S2）竟然比多借一条师生道（S3）效果还要好？",
        "tip_zh": (
            "【一句话打透排队机理】不改偏置就去借外援，中道照样 79.9% 扛压、右道反跌到 33.9% 空转；先把自家中右道从 90.6%/40.4% 拉平到 67.3%/70.5%，立刻释放一整条闲置通道！"
        ),
        "a_en": (
            "In S3, we borrow Campus Lane 2 without fixing visitors' middle-lane bias—so Middle still runs at 80% load while the Right gate drops even further to 34% busy. You are borrowing an outside lane while leaving two-thirds of your own Right lane idle. "
            "In S2, simple floor guidance pulls Middle and Right from 90.6% and 40.4% to a balanced 67.3% and 70.5%, cutting wait in half with zero campus impact."
        ),
    },
    {
        "id": "Q7",
        "tag": "指标口径：是不是把队挪到了闸机前？",
        "app": "Jump → A2",
        "q_en": "Since shared visitors walk 10–22 seconds to Lane 2, did you just shift waiting from the sidewalk into the gate zone?",
        "q_zh": "共享分流要多走 10–22 秒，主队等待降了这么多，是不是只是把排队从人行道转嫁到了闸机核验区？",
        "tip_zh": (
            "【亮 A2 积分图】直接报数：人行道 80.16→19.14 人·小时，核验区只从 5.51 微微涨到 5.72（+0.21 人·时），全系统净省 60.81 人·小时（−71%），铁证真提速！"
        ),
        "a_en": (
            "No—we checked exact system-wide person-hours in Appendix A2, counting every visitor including those still waiting at 14:30. "
            "From Baseline to Full, sidewalk queue time drops from 80.2 down to 19.1 person-hours, while turnstile-zone time rises by only 0.21 person-hours—from 5.51 to 5.72. That is a net real reduction of 60.8 person-hours, or 71%."
        ),
    },
    {
        "id": "Q8",
        "tag": "Arena 建模工程：150 实体上限如何突破？",
        "app": "Jump → A4",
        "q_en": "You start with 266 visitors—and 346 in stress tests. How did that fit inside Arena Student Edition's 150-entity limit?",
        "q_zh": "开局就有 266 人（压测 346 人），怎么没触发 Arena 学生版的 150 并发实体上限？",
        "tip_zh": (
            "【工程亮点】前 45 人在顶层动态队列里演动画，后面的人在 Sub1 子模型写入 3,500 位 FIFO 顺序数组并释放实体，队首放行一人立刻克隆补回，930 轮 100% 流量守恒！"
        ),
        "a_en": (
            "We keep the front 45 visitors as live animated entities on stage, and store anyone beyond 45 inside Sub1_Sidewalk_FIFO—a 3,500-slot ordered array holding each person's exact arrival time and type. "
            "Whenever the front moves forward, a clone pulls the next person out in strict FIFO order. Every single one of our 930 runs passed 100% flow conservation and Arena's student-limit check."
        ),
    },
    {
        "id": "Q9",
        "tag": "输入建模：为什么用历史回放而不是泊松分布？",
        "app": "Jump → Slide 9 & A6",
        "q_en": "Why did you replay the exact Sunday arrival log instead of fitting a random arrival process?",
        "q_zh": "为什么主实验回放周日真实到达记录，而不直接拟合一个泊松到达分布？",
        "tip_zh": (
            "【两手都做了，无懈可击】主实验用精确回放是为了锁死 62% 结伴脉冲、公平对比 31 组策略；压测时又专门切成了 5 分钟非平稳泊松随机日程（NHPP），1.0× 结果完全吻合（Full 0.73m vs 0.70m）！"
        ),
        "a_en": (
            "We actually used both. For our 31 core policy comparisons, exact replay preserves the real 62% group bursts and 5-minute waves so every scenario faces the exact same Sunday test. "
            "Then, in our stress tests (Slide 9 and A6), we switched to a random 5-minute non-stationary Poisson batch schedule. At 1.0x load, random arrivals give almost identical numbers—Full is 0.73 min versus 0.70 min under replay."
        ),
    },
    {
        "id": "Q10",
        "tag": "师生优先机制：抢占还是非抢占？",
        "app": "Jump → Slide 6 & A6",
        "q_en": "On the shared lane, do campus users interrupt a visitor mid-scan, or wait for the current scan to finish?",
        "q_zh": "共享道上师生优先是“抢占式”（打断正在刷证的游客）还是“非抢占式”？",
        "tip_zh": (
            "【符合现实、数字亮眼】现实里不可能把正在刷证的人推开，所以是非抢占优先（Attr_Prio：师生 1 < 游客 2）+ 3 人上限。因此哪怕排队，师生条件平均等待也只从 7.14 秒升到 7.90 秒（仅多 0.76 秒）。"
        ),
        "a_en": (
            "Non-preemptive priority—you cannot push someone away mid-scan in real life. An arriving campus user jumps ahead of any waiting visitors and goes next as soon as the current scan finishes. "
            "That caps the extra delay to at most one remaining scan time: among campus users who do queue, average wait goes from 7.14 seconds to just 7.90 seconds."
        ),
    },
    {
        "id": "Q11",
        "tag": "课程要求核查：三大 Arena 工具全用了吗？",
        "app": "Jump → A1, A2, A5",
        "q_en": "Did your team actually use all three required Arena tools: Input Analyzer, Output Analyzer, and Process Analyzer?",
        "q_zh": "老师要求的 Input Analyzer、Output Analyzer 和 Process Analyzer 三个工具都用上了吗？",
        "tip_zh": (
            "【直接对应展示】Input Analyzer（Slide 3 & A1 原图）、Output Analyzer（Slide 8 & A2 原图），Process Analyzer 诚实说明独立 Pan.exe 触碰学生版 19156:BBLORK 报错，因此用 Arena 16.20 COM 按完全一致的控制变量矩阵自动跑完 31 组与 18 组阈值（A5）！"
        ),
        "a_en": (
            "Yes—and we show the real tool screens in our deck. Input Analyzer verified our shifted lognormal campus fit (Slide 3 and A1). "
            "Output Analyzer ran the 30-pair t-test between Baseline and Full (Slide 8 and A2). "
            "For Process Analyzer, we structured all 31 scenarios and 18 threshold pairs as control variables inside one model; standalone Pan.exe hit Arena Student Edition's 19156:BBLORK object limit, so we ran the exact same control matrix through Arena 16.20 COM automation (A5)."
        ),
    },
    {
        "id": "Q12",
        "tag": "现实落地安全：步行游客与骑车师生混行",
        "app": "Jump → Slide 9",
        "q_en": "Campus users ride bikes through West Gate—won't borrowing Lane 2 cause bike-pedestrian conflicts?",
        "q_zh": "西门师生很多是骑车进校的，让步行游客借用二号师生道不会造成人车混行危险吗？",
        "tip_zh": (
            "【坦诚直白 + 给出解决边界】承认仿真未做微观人车避让，所以才设计成三步渐进方案：第一步不碰师生道直接砍掉 60% 等待；第二步试行共享前明确要求先做现场物理护栏隔离（固定道给骑车、二号道慢行/步行优先）与安全评估！"
        ),
        "a_en": (
            "That is a very fair operational concern, and we state it openly as a model limit: Arena captures gate queues and walk times, not micro-level bike-pedestrian weaving. "
            "That is why Step 1 in our rollout balances only visitor lanes first—cutting wait by 60% with zero bike interaction—and Step 2 explicitly requires a physical safety check and simple barrier guidance before opening Lane 2 to overflow visitors."
        ),
    },
]


def count_en_words(paragraphs):
    txt = " ".join(paragraphs)
    spoken = re.sub(r"\[[^\]]*\]", " ", txt)
    return len(re.findall(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)*", spoken))


class DocBuilder:
    def __init__(self):
        self.cmds = []
        self.tbl_count = 0

    def p(self, text, *, style="Normal", font=FONT_EN, size=10.5, bold=False, italic=False,
          color=C_INK, align="left", space_before="0pt", space_after="5pt",
          line_spacing="1.20x", pbdr_bottom=None, page_break=False):
        props = {
            "text": text, "style": style, "font": font, "size": f"{size}pt",
            "color": color, "align": align,
            "spaceBefore": space_before, "spaceAfter": space_after,
            "lineSpacing": line_spacing,
        }
        if bold:
            props["bold"] = "true"
        if italic:
            props["italic"] = "true"
        if pbdr_bottom:
            props["pbdr.bottom"] = pbdr_bottom
        if page_break:
            props["pageBreakBefore"] = "true"
        self.cmds.append({"command": "add", "parent": "/body", "type": "paragraph", "props": props})

    def callout(self, title, body, *, fill=C_TEAL_BG, border_col=C_TEAL, title_col=C_TEAL, font=FONT_ZH):
        self.tbl_count += 1
        t = self.tbl_count
        self.cmds.append({
            "command": "add", "parent": "/body", "type": "table",
            "props": {
                "rows": "1", "cols": "1", "width": "100%", "style": "none",
                "border.top": f"single;4;{C_BORDER}",
                "border.bottom": f"single;4;{C_BORDER}",
                "border.right": f"single;4;{C_BORDER}",
                "border.left": f"single;20;{border_col}",
            },
        })
        lines = [ln.strip() for ln in body.split("\n") if ln.strip()]
        cell_path = f"/body/tbl[{t}]/tr[1]/tc[1]"
        # Cell shading and comfortable breathing padding (in twips: 140 = 7pt, 180 = 9pt)
        self.cmds.append({
            "command": "set", "path": cell_path,
            "props": {
                "text": title if title else (lines[0] if lines else ""),
                "fill": fill, "valign": "center",
                "padding.top": "110", "padding.bottom": "110",
                "padding.left": "170", "padding.right": "160",
            },
        })
        # Format title paragraph cleanly
        if title:
            self.cmds.append({
                "command": "set", "path": f"{cell_path}/p[1]",
                "props": {
                    "font": font, "size": "9.5pt", "bold": "true",
                    "color": title_col, "spaceBefore": "0pt", "spaceAfter": "3pt",
                    "lineSpacing": "1.20x",
                },
            })
            body_lines = lines
        else:
            self.cmds.append({
                "command": "set", "path": f"{cell_path}/p[1]",
                "props": {
                    "font": font, "size": "9.5pt", "color": C_INK,
                    "spaceBefore": "0pt", "spaceAfter": "2pt", "lineSpacing": "1.22x",
                },
            })
            body_lines = lines[1:]
        # Add each body line as a separate crisp unbolded paragraph inside the cell
        for idx, ln in enumerate(body_lines):
            self.cmds.append({
                "command": "add", "parent": cell_path, "type": "paragraph",
                "props": {
                    "text": ln, "font": font, "size": "9.3pt", "color": C_INK,
                    "spaceBefore": "0pt",
                    "spaceAfter": "0pt" if idx == len(body_lines) - 1 else "2.5pt",
                    "lineSpacing": "1.22x",
                },
            })

    def table(self, headers, rows, widths_pct, *, font=FONT_EN, size=9.5, header_bg=C_PURPLE, compact=False):
        self.tbl_count += 1
        t = self.tbl_count
        pt_h = "60" if compact else "85"
        pt_r = "48" if compact else "70"
        self.cmds.append({
            "command": "add", "parent": "/body", "type": "table",
            "props": {
                "rows": str(1 + len(rows)), "cols": str(len(headers)),
                "width": "100%", "style": "none",
                "border.all": f"single;4;{C_BORDER}",
                "border.top": f"single;8;{header_bg}",
                "border.bottom": f"single;8;{header_bg}",
            },
        })
        for c, htxt in enumerate(headers, 1):
            self.cmds.append({
                "command": "set", "path": f"/body/tbl[{t}]/tr[1]/tc[{c}]",
                "props": {
                    "text": htxt, "width": f"{widths_pct[c-1]}%", "fill": header_bg,
                    "font": font, "size": f"{size}pt", "bold": "true",
                    "color": C_WHITE, "align": "center" if c > 1 else "left", "valign": "center",
                    "padding.top": pt_h, "padding.bottom": pt_h,
                    "padding.left": "95", "padding.right": "95",
                },
            })
        for r_i, row in enumerate(rows, 2):
            bg = C_WHITE if r_i % 2 == 0 else "F8F6FB"
            for c, val in enumerate(row, 1):
                self.cmds.append({
                    "command": "set", "path": f"/body/tbl[{t}]/tr[{r_i}]/tc[{c}]",
                    "props": {
                        "text": str(val), "width": f"{widths_pct[c-1]}%", "fill": bg,
                        "font": font, "size": f"{size}pt", "color": C_INK,
                        "bold": "true" if c == 1 else "false",
                        "align": "left" if c in (1, len(headers)) else "center", "valign": "center",
                        "padding.top": pt_r, "padding.bottom": pt_r,
                        "padding.left": "95", "padding.right": "95",
                    },
                })


def build_en_script():
    d = DocBuilder()
    total_words = sum(count_en_words(s["en"]) for s in SLIDE_SCRIPTS)
    a_words = sum(count_en_words(s["en"]) for s in SLIDE_SCRIPTS if s["num"] <= 5)
    b_words = sum(count_en_words(s["en"]) for s in SLIDE_SCRIPTS if s["num"] >= 6)

    d.p("Tsinghua West Gate Queue Simulation & Optimization",
        style="Heading1", font=FONT_EN, size=17, bold=True, color=C_PURPLE,
        space_before="0pt", space_after="2pt", pbdr_bottom=f"single;12;{C_PURPLE}")
    d.p(f"双人英文答辩实战讲稿与高难 Q&A 手册（严格 10 分钟展示 + 5 分钟问答 · 总口播 {total_words} 词）",
        font=FONT_ZH, size=10, bold=True, color=C_SUB, space_before="2pt", space_after="6pt")

    d.callout(
        "【上台前 30 秒必查清单 · 中文操作与热键速查】",
        "1. 分工与严格 10 分钟守时：Speaker A 负责 Slides 1–5（0:00–4:15，含 Baseline 实机 ~50s，口播 "
        f"{a_words} 词）；Speaker B 负责 Slides 6–10（4:15–9:30，含 Optimized 实机 ~60s，口播 {b_words} 词）。"
        "全场预算 9:30，留足 30 秒切屏缓冲，绝不超时！\n"
        "2. 后台预开两份模型：WestGate_Baseline.doe（现状）与 WestGate_Optimized.doe（推荐 Full），先停在视角 1，不要提前点运行。\n"
        "3. Arena 热键 1–5（切窗后先单击空白画布获焦）：按 1 = 2D 现场全局｜按 2 = 实时 KPI 仪表盘（含优化版共享灯条/En route/In line）｜"
        "按 3 = 动画+仪表盘同屏｜按 4 = 流程图与 3 子模型｜按 5 = 五闸机特写放大。\n"
        "4. 演示节奏法则【先快后慢】：先按 >（或向右拉速度滑块）快速演示 15–20 秒看 266 人长队积压或 13:12 清零大势；"
        "再按 <（或向左拉回滑块）放慢速度，切热键 5 慢动作展示闸机细节与师生优先插队！按 Pause 随时暂停切回 PPT。",
        fill=C_PURPLE_BG, border_col=C_PURPLE, title_col=C_PURPLE, font=FONT_ZH,
    )

    d.p("1. Dual-Speaker Pacing Overview (Strict 10-Minute Budget)",
        style="Heading1", font=FONT_EN, size=13, bold=True, color=C_PURPLE,
        space_before="8pt", space_after="4pt")

    pace_rows = [
        [f"Slide {s['num']}", s["speaker"], s["time"], f"{count_en_words(s['en'])} w", s["title_zh"]]
        for s in SLIDE_SCRIPTS
    ]
    d.table(
        ["Slide", "Speaker", "Time", "EN Words", "核心内容与演示动作"],
        pace_rows, [11, 21, 16, 11, 41], font=FONT_ZH, size=8.5, header_bg=C_PURPLE, compact=True,
    )

    d.p("2. Full Dual-Speaker Script (Slides 1–10 · Plainspoken English + Chinese Cues)",
        style="Heading1", font=FONT_EN, size=15, bold=True, color=C_PURPLE,
        space_before="12pt", space_after="6pt", page_break=True)

    for s in SLIDE_SCRIPTS:
        wc = count_en_words(s["en"])
        is_demo = s["num"] in (4, 7)
        hdr_col = C_RUST if s["num"] == 4 else (C_TEAL if s["num"] == 7 else C_PURPLE)
        d.p(f"Slide {s['num']} · {s['title_en']} [{s['speaker']} · {s['time']} · {wc} words]",
            style="Heading2", font=FONT_EN, size=12, bold=True, color=hdr_col,
            space_before="9pt", space_after="3pt", pbdr_bottom=f"single;4;{C_BORDER}")

        cue_bg = C_RUST_BG if s["num"] == 4 else C_TEAL_BG
        cue_bdr = C_RUST if s["num"] == 4 else C_TEAL
        d.callout("▶ 中文提示（热键 / 节奏 / 演示操作）" if is_demo else "▶ 中文舞台与视线提示",
                  s["cue_zh"], fill=cue_bg, border_col=cue_bdr, title_col=cue_bdr, font=FONT_ZH)

        for para in s["en"]:
            d.p(para, font=FONT_EN, size=10.5, color=C_INK,
                space_before="3pt", space_after="4pt", line_spacing="1.24x")

    d.p("3. Tough & Direct Q&A Playbook (5 Minutes · 12 High-Frequency Questions)",
        style="Heading1", font=FONT_EN, size=15, bold=True, color=C_PURPLE,
        space_before="10pt", space_after="4pt", page_break=True)
    d.p("中文说明：以下 12 题专攻最容易被老师和助教问倒的硬问题（特别是“为什么游客偏向中道”“哪些假设/数据会改变结论”）。"
        "遇到对应问题，后台或搭档直接点击 Slide 10 下方的浅雾紫圆角按钮（A1–A6）调出图表证据，答完点右上角 Back 或 Q&A Hub 即可返回。",
        font=FONT_ZH, size=9.5, color=C_SUB, space_before="0pt", space_after="7pt")

    for qa in QA_ITEMS:
        d.p(f"{qa['id']} ({qa['tag']} · {qa['app']})",
            style="Heading2", font=FONT_ZH, size=11, bold=True, color=C_PURPLE,
            space_before="8pt", space_after="2pt")
        d.p(f"Q: {qa['q_en']}", font=FONT_EN, size=10.5, bold=True, color=C_INK,
            space_before="1pt", space_after="3pt")
        d.callout("中文应答思路与底气提示", qa["tip_zh"],
                  fill=C_RUST_BG if qa["id"] in ("Q1", "Q2", "Q3", "Q4") else C_PURPLE_BG,
                  border_col=C_RUST if qa["id"] in ("Q1", "Q2", "Q3", "Q4") else C_PURPLE,
                  title_col=C_RUST if qa["id"] in ("Q1", "Q2", "Q3", "Q4") else C_PURPLE,
                  font=FONT_ZH)
        d.p(f"A: {qa['a_en']}", font=FONT_EN, size=10.2, color=C_INK,
            space_before="3pt", space_after="5pt", line_spacing="1.22x")

    return d.cmds, total_words, a_words, b_words


def build_zh_script():
    d = DocBuilder()
    total_words = sum(count_en_words(s["en"]) for s in SLIDE_SCRIPTS)

    d.p("清华大学西门周末排队系统仿真与优化 · 中文答辩统筹与问答手册",
        style="Heading1", font=FONT_ZH, size=15.5, bold=True, color=C_PURPLE,
        space_before="0pt", space_after="2pt", pbdr_bottom=f"single;12;{C_PURPLE}")
    d.p(f"配套英文 PPT（10 页主讲 + 6 页隐藏附录）｜双人全团英文演讲（{total_words} 词，严格 10 分钟）｜5 分钟 Q&A 备援",
        font=FONT_ZH, size=9.5, bold=True, color=C_SUB, space_before="2pt", space_after="6pt")

    d.callout(
        "【全组协同与电脑控屏铁律】",
        "1. 双人分工：Speaker A 负责前半场（Slides 1–5，0:00–4:15，背景 → 数据 → 基线实机 → 诊断验证）；"
        "Speaker B 负责后半场（Slides 6–10，4:15–9:30，优化方向 → 优化实机 → 结果检验 → 压力边界与落地 → 收尾）。\n"
        "2. 控屏与热键 1–5（切到 Arena 后先点画布获焦）：1 = 2D 全局现场｜2 = 实时 KPI 仪表盘｜3 = 左动画+右仪表盘同屏｜4 = 流程图与 3 子模型｜5 = 五闸机特写。\n"
        "3. 演示节奏铁律【先快后慢】：每次进 Arena 先按 > 加速跑 15–20 秒看排队积压/13:12 清零大势，再按 < 放慢切热键 5 看闸机与师生优先细节，绝不干等慢吞吞看完一整轮！",
        fill=C_PURPLE_BG, border_col=C_PURPLE, title_col=C_PURPLE, font=FONT_ZH,
    )

    d.p("一、10 分钟双人全场节奏与演示分工表",
        style="Heading1", font=FONT_ZH, size=12.5, bold=True, color=C_PURPLE,
        space_before="8pt", space_after="4pt")

    rows = [
        [f"第 {s['num']} 页", s["speaker"], s["time"], s["dur"], s["title_zh"]]
        for s in SLIDE_SCRIPTS
    ]
    d.table(
        ["页码", "主讲人", "累计时间", "单页时长", "内容要点"],
        rows, [10, 21, 16, 15, 38], font=FONT_ZH, size=8.5, header_bg=C_PURPLE, compact=True,
    )

    d.p("二、逐页中文口播对应与控屏动作（Slides 1–10）",
        style="Heading1", font=FONT_ZH, size=14, bold=True, color=C_PURPLE,
        space_before="12pt", space_after="5pt", page_break=True)

    for s in SLIDE_SCRIPTS:
        d.p(f"第 {s['num']} 页 ｜ {s['title_zh']} [{s['speaker']} · {s['time']}]",
            style="Heading2", font=FONT_ZH, size=11.5, bold=True,
            color=C_RUST if s["num"] == 4 else (C_TEAL if s["num"] == 7 else C_PURPLE),
            space_before="8pt", space_after="2pt", pbdr_bottom=f"single;4;{C_BORDER}")
        d.callout("控屏与热键提醒", s["cue_zh"],
                  fill=C_RUST_BG if s["num"] == 4 else C_TEAL_BG,
                  border_col=C_RUST if s["num"] == 4 else C_TEAL,
                  title_col=C_RUST if s["num"] == 4 else C_TEAL, font=FONT_ZH)
        d.p(f"中文核心口播含义：{s['zh']}", font=FONT_ZH, size=10, color=C_INK,
            space_before="3pt", space_after="4pt", line_spacing="1.25x")

    d.p("三、6 页隐藏附录速查（Slides 11–16，在 Slide 10 点击胶囊一键跳转）",
        style="Heading1", font=FONT_ZH, size=13.5, bold=True, color=C_PURPLE,
        space_before="10pt", space_after="5pt")
    app_rows = [
        ["A1 (Slide 11)", "Input Analyzer 原图与全部 8 组原始拟合", "老师问输入分布怎么拟合、是否用了 Input Analyzer 时点开"],
        ["A2 (Slide 12)", "Output Analyzer 原图与停留时间守恒积分", "老师问配对 t 检验明细，或质疑“是否把队挪到闸机前”时点开"],
        ["A3 (Slide 13)", "11 档偏置校准曲线 + 周六跨日检验 + 13:22 平衡", "老师问“为什么是 70%”“怎么验证”“13:22 为何不贴合”时点开"],
        ["A4 (Slide 14)", "全部 8 主方案 + Separate 对照 + 3 子模型架构", "老师问完整 KPI 数据、学生版 150 实体上限如何绕过时点开"],
        ["A5 (Slide 15)", "18 组动态阈值热力图 + 组合阈值对照 + PAN 说明", "老师问“为何不选动态 10/5”“Process Analyzer 怎么跑的”时点开"],
        ["A6 (Slide 16)", "关键假设与客流压力敏感性总表（核心防线！）", "老师问“哪些假设/数据改了会变结论”时立刻点开甩表！"],
    ]
    d.table(
        ["附录编号", "页面核心内容", "适用提问场景"],
        app_rows, [18, 38, 44], font=FONT_ZH, size=9.2, header_bg=C_TEAL,
    )

    d.p("四、12 道硬核 Q&A 中文深度应答卡（全组备援用）",
        style="Heading1", font=FONT_ZH, size=14, bold=True, color=C_PURPLE,
        space_before="12pt", space_after="5pt", page_break=True)

    for qa in QA_ITEMS:
        d.p(f"{qa['id']} ｜ {qa['q_zh']}（{qa['app']}）",
            style="Heading2", font=FONT_ZH, size=11, bold=True, color=C_PURPLE,
            space_before="7pt", space_after="2pt")
        d.callout("应答核心逻辑与关键数字", qa["tip_zh"],
                  fill=C_RUST_BG if qa["id"] in ("Q1", "Q2", "Q3", "Q4") else C_PURPLE_BG,
                  border_col=C_RUST if qa["id"] in ("Q1", "Q2", "Q3", "Q4") else C_PURPLE,
                  title_col=C_RUST if qa["id"] in ("Q1", "Q2", "Q3", "Q4") else C_PURPLE,
                  font=FONT_ZH)
        d.p(f"英文直答参考：{qa['a_en']}", font=FONT_EN, size=9.6, color=C_SUB,
            space_before="2pt", space_after="4pt", line_spacing="1.18x")

    return d.cmds


def run_cmd(args, check=True):
    proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and proc.returncode != 0:
        print("CMD FAILED:", " ".join(args))
        print("STDOUT:", proc.stdout)
        print("STDERR:", proc.stderr)
        sys.exit(proc.returncode)
    return proc


def build_docx(path: Path, cmds: list, footer_prefix: str):
    subprocess.run(["officecli", "close", str(path)], capture_output=True)
    time.sleep(0.3)
    if path.exists():
        path.unlink()

    run_cmd(["officecli", "create", str(path)])
    run_cmd(["officecli", "open", str(path)])

    setup_cmds = [
        {"command": "set", "path": "/section[1]", "props": {
            "marginTop": "1.45cm", "marginBottom": "1.45cm",
            "marginLeft": "1.8cm", "marginRight": "1.8cm",
        }},
    ] + cmds
    batch_file = TMP_DIR / f"{path.stem}_batch.json"
    batch_file.write_text(json.dumps(setup_cmds, ensure_ascii=False, indent=2), encoding="utf-8")

    res = run_cmd(["officecli", "batch", str(path), "--input", str(batch_file), "--json"])
    summary = json.loads(res.stdout)
    if not summary.get("success", False):
        print(f"DOCX batch failed for {path.name}:", json.dumps(summary, indent=2)[:4000])
        sys.exit(1)

    run_cmd(["officecli", "add", str(path), "/", "--type", "footer", "--prop", "type=default",
             "--prop", f"text={footer_prefix} — Page ", "--prop", "field=page",
             "--prop", "align=center", "--prop", "size=9", "--prop", "color=8B8196"])

    # Single close flushes and releases cleanly without Windows double-flush contention
    run_cmd(["officecli", "close", str(path)])
    time.sleep(0.2)

    val = run_cmd(["officecli", "validate", str(path)]).stdout.strip()
    iss = run_cmd(["officecli", "view", str(path), "issues"]).stdout.strip()
    print(f"=== {path.name} ===")
    print("Validate:", val)
    print("Issues:", iss)


def main():
    en_cmds, tot, aw, bw = build_en_script()
    print(f"Spoken English word count: Total = {tot} words (Speaker A = {aw}, Speaker B = {bw})")
    for s in SLIDE_SCRIPTS:
        print(f"  Slide {s['num']:2d} [{s['speaker']:24s}] {s['time']:13s} -> {count_en_words(s['en']):3d} words")
    build_docx(OUT_EN, en_cmds, "Tsinghua West Gate Defense Script (EN + 中文提醒)")

    zh_cmds = build_zh_script()
    build_docx(OUT_ZH, zh_cmds, "清华西门排队仿真答辩统筹与 Q&A 手册")


if __name__ == "__main__":
    main()
