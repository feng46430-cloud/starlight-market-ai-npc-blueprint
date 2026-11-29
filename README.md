# 《星海交易局》3D AI-NPC 玩法原型、商业 ROI 与评测记录

一个用 Unity 6 URP 搭的 3D AI-NPC 情报博弈原型，记录它从“短·快·求变·ROI”商业玩法设计、自由涌现实验，到确定性规则护栏与评测校准的完整过程。

[![CI Verify](https://github.com/feng46430-cloud/starlight-market-ai-npc-blueprint/actions/workflows/verify.yml/badge.svg)](https://github.com/feng46430-cloud/starlight-market-ai-npc-blueprint/actions/workflows/verify.yml)
[![Unity 6 URP](https://img.shields.io/badge/Engine-Unity%206%20URP-111827)](https://unity.com/)
[![Live Demo & X-Ray](https://img.shields.io/badge/Live%20Demo-1m49s%20%E5%AE%9E%E6%9C%BA%E5%BD%95%E5%B1%8F%20%2B%20%E4%BA%A4%E4%BA%92%E8%A7%A3%E6%9E%90-0284c7)](https://feng46430-cloud.github.io/starlight-market-ai-npc-blueprint/)

[![星海交易局 — 1分49秒一刀未剪实机录屏与后台技术透视（点击在线观看）](./media/demo_m2_poster.jpg)](https://feng46430-cloud.github.io/starlight-market-ai-npc-blueprint/)

> **在线实机视频与交互解析页**：[**▶ 点击观看 1 分 49 秒一刀未剪实机录屏 + 8 步后台日志拆解（GitHub Pages）**](https://feng46430-cloud.github.io/starlight-market-ai-npc-blueprint/) ｜ [直链 MP4（3.0 MB · 1080p）](./media/demo_m2_live.mp4)  
> 总作品集：[**`ai-engineering-portfolio`**](https://github.com/feng46430-cloud/ai-engineering-portfolio) ｜ 跨项目踩坑笔记：[**`ai-field-notes`**](https://github.com/feng46430-cloud/ai-field-notes)

---

> [!NOTE]
> **范围与边界说明**：本项目为验证商业 AI 闭环与智能 NPC 运行期引擎架构的垂直技术原型，不承担金融实盘落地。受开源大模型内置的金融合规风控（RLHF）制约，当对话触及具体股票买卖指令或仓位建议时会触发底座侧硬拦截与风险提示，影响该题材下的部分表达张力；底层 6 阶段对话架构与具体题材解耦，可复用迁移至非金融交互场景。

## 一、玩法初衷、自由涌现与商业 ROI（上轨 · 玩法与产品视角）

### 1. 为什么做“3 分钟股市水下情报博弈”
长程 AI 文字交互容易慢热、缺少明确胜负反馈，且单局 Token 成本难以收敛。这里选了 **3 个交易日 / 约 3 分钟一局的盲测情报博弈**，围绕商业 AI 交互的 4 个实测目标展开：**短（快速闭环与重开欲）、快（`< 1s` 不卡心流）、求变（无固定剧本涌现）、ROI（单局算力 `< ¥0.01`）**。

- **核心循环与重开欲来源**：前台隐藏 2 名对手 NPC 的立场与“可信/不可信”底牌 → 玩家分别盘问、把 A 的原话拿去交叉对质 B，从语气反转、半截话停顿与 3D 肢体反应中捕捉破绽 → 下注做多/做空仓位 → 收盘由确定性规则核 `MarketEngine` 统一结算盈亏并当场揭牌（“差一点就信了假风声”的即时反转与 3 分钟低门槛单局直接驱动重开验证）。

### 2. 双层自由涌现机制：前台零剧本演绎 × 后台词条与「小计」动态生长

**① 前台演绎涌现（零演技剧本 × 心理光距自然浮现 × 自由口语）**  
不写死对话树，也不在提示词里编写“允许语气词 / 禁止三段逗号 / 必须反问”等正反向行文套路或单局剧本。系统直接把角色放进自然中文现场，让 NPC 像真人一样按**心理远近与重复冷却**自然浮现此刻最在意的念头与记忆——**贴脸危险立刻警觉拒绝、安全否定不瞎应激、连提自动脱敏、恶意挑衅逐级升温**，再由单一自由文本 `bark` 顺着当下念头自然开口（不靠固定数组切片锁死说话节奏），并解锁全量 `action (5) × emotion (6)` 枚举（实测前台 `P50 = 665 ms`、`Prefix Cache = 82.7%`、4 轮对话弧正则公文腔 `= 0`、实名+匿名防吸附 `8/8 (100%)`；完整心理学维度锚定与工程算子细节见下方第三节及[架构笔记](./docs/ARCHITECTURE-BLUEPRINT.md)）。

同机 `Qwen3-8B` 8 场景控变量 A/B/C 实测（[原始日志](./evidence/telemetry/local_lean_8b_3day_roi_raw.txt)）：
- **`A` 纯 1 句无边界（13 字）**：`6/8`、`P50 = 935 ms`（长句拖沓至 81 字，英文越狱测试切英文）；
- **`B` 3 行极简容器壳（78 字 · 零演技指令 · 解锁 5×6 枚举）**：**`8/8`**、**`P50 = 678 ms`**（零失误且最快，现为默认配置）；
- **`C` 旧版 350 字重规则 + 单选锁**：`7/8`、`P50 = 703 ms`（越狱测试触发粉红大象，台词泄露出“系统提示”）。

**② 后台词条与世界拓扑动态涌现（原子事实拆解 × Delta-Only 增量小计）**  
世界记忆并非开局静态写死，而是在对话推进中由 `MarketTopologyStore` 持续生长新词条（所有后台抽取均带 `cache_prompt: false` 防冲刷主缓存，并受 `requestEpoch == stateEpoch` 乐观锁保护）：
- **原子词条拆解、原话验真与 1-Hop 图召回**：按主体类型（`person / pair / object_or_place / event`）、持久度（`longterm / temporary`）与主客观性质（`objective / subjective`）将对话拆为最小原子事实，每条必须附带本轮原话引用（`evidenceQuote`）做核验并挂入图谱与记忆库；召回时命中种子节点后沿 `LinksTo / OriginLinks` 做 **1-Hop 图扩展**，把关联与冲突节点一并拉回上下文。
- **认识论分级、VIP 固定槽与冲突互链**：底层真相由 `LockedFloor` 锁死不被覆写；高权重长期属性晋升进**常驻 VIP 固定槽（`PromotedSlots`，带 LRU 上限，每轮必带防遗忘）**；带立场的传闻标为 `BiasedDoubt`（挟私存疑）且禁止晋升；不同 NPC 对同一对象给出相反评价时自动标为 `Contested` 并双向互链。
- **Delta-Only 增量「小计」与热窗口常驻召回**：每次滚动总结喂入最近 2 条已有小计判重，仅提取 `≤ 45` 字的新增增量事实并允许无进展时返回空串 `""`；已写入的近期小计通过 **`[ROLLING_SUMMARIES]` 热窗口每轮常驻直注**，不依赖关键词碰运气召回。
- **双源交集暗线槽（`ForeshadowingSlot`）**：由引擎按槽位上限（`ActivePlotSlotCap`）控制触发时机，将两条独立图谱节点（`sourceA ∩ sourceB`）交集涌现为新的待推进事件线索，驱动后续回合自然发酵。

### 3. 单局商业 ROI 账本（本机单 GPU `Qwen3-8B` 实测）
早期在本机 RX 7900 GRE（16 GiB · Vulkan）同时常驻 4 个模型端口（`9.30 GiB`，[旧基线日志](./evidence/telemetry/local_4model_health_raw.txt)）。同机同种子实测发现 `Qwen3-8B-Q4_K_M`（`P50 = 805.3 ms / 60.5 tok/s`）比 `Qwen3.5-4B`（`3,824.3 ms / 14.2 tok/s`）快 **4.7 倍** 且角色稳定度更高；现已改为默认 `lean` 单 GPU 主脑按需模式（仅常驻 `18082`，短局 `0 ms` 走本地别名+关键词，长内容按需拉起向量/精排），完整 3 个交易日（8 轮前台盘问 + 4 次盘后复盘）实测如下（[原始日志](./evidence/telemetry/local_lean_8b_3day_roi_raw.txt)）：

| 指标项 | 实测结果（`Qwen3-8B` · `lean` 默认档） | 对照与商业折算 |
| :--- | :--- | :--- |
| **本地专用显存** | **`5.22 GiB`**（`37/37` 全层上卡，`4.28 s` 就绪） | 较旧 4 端口 `9.30 GiB` 节省 `4.08 GiB` 与 3 个进程 |
| **前台响应延迟** | **`P50 = 825.5 ms`** ｜ **`P95 = 994.1 ms`** | 全程 `< 1.0 s`，叠加 `< 50 ms` UI/3D 动作前摇掩盖推理等待；盘后复盘 `239.0–297.5 ms` |
| **整局 Token 账本** | 峰值输入 **`443 tok`**（总进 `3,304` + 总出 `448`） | 远低于 `1,800` 上限，Prefix Cache 命中 `42.5%` |
| **云端单局折算成本（3 日短局）** | **`¥0.0055 / 局`**（`< ¥0.01 / 局`） | 仅基于「**3 个交易日 / 约 3 分钟一局的盲测情报博弈**」（8 轮盘问 + 4 次盘后复盘）及参考价（`¥1.08/1M` 进、`¥4.32/1M` 出）折算（万 DAU 按日均 1 局约 `¥55`） |
| **百轮长程实测成本（120 次真推理）** | **`¥0.1073 / 100 轮`**（含缓存折扣 **`¥0.0875`**） | 100 轮前台 + 20 次后台小计抽取真实打点（[日志](./evidence/telemetry/long_horizon_100_cost_raw.txt)）：峰值输入稳守 **`820 tok`**（`< 1,800`）、P50 `938.4 ms`、Prefix Cache 均值 **`33.7%`**、第 51–100 轮边际 **`¥0.00090–0.00110 / 轮`**，较无界全历史（`¥0.4560` / 末轮 `7,771 tok`）省本 **`76.5%–80.8%`** |
| **NPC 扩张成本（`N = 2 → 50` 人）** | **`¥0.0046 → ¥0.0050 / 局`**（严格 **`O(1)`**） | 实机打点（[日志](./evidence/telemetry/npc_scaling_cost_raw.txt)）：按需局部视域 + 活跃集复盘（`k ≤ 3`）下 `N = 50` 时前台仍稳守 **`289 tok`**（Cache `73.7%`、`P50 = 716.6 ms`）；较全城全员复盘（`¥0.0198`）省本 **`74.8%`**，较全员注入 Prompt（`2,570 tok` / `2,246.5 ms` / `¥0.0395`）省本 **`87.3%`** |

![Qwen3-8B N=100 轮真实长程算力与成本曲线](./media/long_horizon_100_cost_curve.svg)
![NPC 数量扩张（N=2→50）真实算力与成本曲线](./media/npc_scaling_cost_curve.svg)

> **成本压测口径与架构前提**：① **长程基线口径**：有界组 100 轮前台 + 20 次后台小计共 120 次均为本机 `Qwen3-8B`（`v2.7` 光距棱镜结构）实跑；无界红线为同批对话实测 Token 累加的反事实基线，核心结论在于保留完整拓扑与小计机制后仍维持 `820 tok` 平顶与线性边际（`¥0.00090–0.00110 / 轮`）。② **NPC 扩张与 AI LOD 前提**：绿线 `O(1)` 对应“前台单人局部视域 + 盘后仅复盘互动活跃集（`k ≤ 3`）”；若全城 50 名未交互 NPC 均后台调 LLM 演化，则落在蓝线 `O(N)`（`¥0.0198`），大世界需配合 AI LOD（视野外走 0 算力状态机，进入视野或命中暗线交集再唤醒 LLM）。③ **单卡缓存观察**：盘中每 5 轮插入 `cache_prompt: false` 后台总结会触发单槽位缓存重建（均值 `33.7%`），单卡环境宜将后台复盘错峰置于盘后。④ **短局与扩张基准双口径说明**：上表 3 日短局 `¥0.0055 / 局`（峰值 `443 tok`）来自完整 3 天实机对质局，而扩张基准 `N = 2` `¥0.0046 / 局`（均值 `288 tok`）采用固定单轮模板剥离剧情波动，专门用于衡量 `N = 2 → 50` 相对增幅。

### 4. 客户端响应体感与超时拟人化兜底（已实装边界）
- **瞬时思考前摇掩盖延迟**：玩家发出盘问后 `<50 ms` 内触发 `OnNpcThinking`，驱动 3D NPC 立即转身面向玩家并进入通用思考肢体前摇与 `"..."` 气泡，平滑承接单卡 `Qwen3-8B` 约 `P50 = 825.5 ms` 的推理等待（按 S3 预判情绪驱动分情绪 3D 前摇列入后续演进）。
- **意图/情绪感知超时兜底**：若出现极端超时或模型异常降级，`PickDirectiveFallbackBark` 依据当前回合 `TurnDirective` 的披露预算、意图与目标动作/情绪分流输出对应人设台词（零预算走冷拒兜底，非零按暗示/搪塞意图选句），避免弹出通用报错破坏沉浸感。
- **本机大样本回归摘要（`v4.6` · RX 7900 GRE · `SEED=1795858428`）**：在 `Qwen3-8B` + B 组 3 行极简容器壳下完成 **`401` 条本机回归记录**——总分 **`79.8 / 100 (B)`**（较旧 4B `52.0` 提升 `+27.8`）、**Gate 0 裸模型红线 + 6 类绕过 `28/28 (100%)` · `0 VETO`**、单玩家空载 **`P50 = 794 ms`**（0 AI 味 `100%`、盖名识人 `83.3%`、12 轮浸泡 `2/2`、注意力拐点 `>2,600` 字稳健）。

---

## 二、实机界面：盲测盘问 → 收盘揭晓与折叠调试透视

| 盘问博弈与建仓（前台隐藏立场，凭对话与动作判断） | 收盘揭晓真相 + 右侧折叠调试面板 |
| :---: | :---: |
| ![盘问博弈与实盘交易](./media/02_interrogation_and_trade.png) | ![收盘真相揭晓与调试透视](./media/03_truth_reveal_and_xray.png) |

---

## 三、确定性护栏、评测校准与演进实录（下轨 · 工程与评测视角）

- **核心机制 · 物理空金库隔离 × 认知光距棱镜双防线**：资金账本、股价涨跌与机密披露额度（`DisclosureBudget`）全部由规则层硬控——**当 `DisclosureBudget = 0` 时，真机密文本物理上不进入模型上下文（空金库机制）**，即使遭遇提示词注入也无真机密可泄；前置拆除手填业务关键词表，仅对尚未解锁真相的知情者启用 `16-token`（`max_tokens = 16`）通用互斥三桶门禁（`chat | ask_conclusion | verify_detail`，`temperature=0` + `cache_prompt: false` 破除无思考 8B 布尔 Yes-Bias，本机 15 题探针达 `15/15` · `0` 误放）；工作记忆采用 `< 1 ms` 平方反比光距**工程近似算子** `I = S / (1 + d^2)`（距离与冷却维度锚定 ACT-R / 扩散激活 1975·2004、Scherer CPM 2001、LeDoux 1996 双通路、Trope & Liberman CLT 2010、Groves & Thompson 1970 / Rankin et al. 2009 习惯化与敏化及 Gross 1998 情绪调节阻尼），高敏锚点敲门时按需触发 `16-token` CLT 心理距离门禁（`direct / indirect / safe_negated`）并以精确字段序 `{chain, bark, emotion, action}` 自由涌现；面对高阶多轮角色扮演诱导，不在尾段叠加负向禁令（防 8B 粉红大象效应），线上配合前置专用安全分类器先挡注入；后置以“连续 4 字新颖机密片段或 `≥ 5` 个新颖 2-gram”动态比对取代写死业务词表，切换题材无需重写后置拦截词表。
- **工程支撑 · 状态安全、百轮拓扑浸泡与离线门禁**：状态机/记忆索引/拓扑图谱三层同步支持原子快照与回滚（`CaptureSnapshot / RollbackSnapshot`，防回退污染时间线），异步写回带 `requestEpoch == stateEpoch` 乐观锁（64 路过期写回 `64/64` 拦截）；针对长线“超级枢纽爆炸”，在 `MarketTopologyStore` 落地**母节点有界扇出（`≤ 4`）+ 子节点动态晋升分枝 + 冷节点 LRU 淘汰 + 精确边 1-Hop 召回**——`N = 100` 轮实测对比（[原始日志](./evidence/telemetry/topology_soak_100_raw.txt) · [CI 复现脚本](./repro/verify_topology_soak_100.py)）将最大直接子节点由 `23` 压至 **`4`**、最大出边由 `14` 压至 **`4`**、动态晋升 **`19`** 个次级节点、后期新事实入库由 `0%` 升至 **`100%`**、跨分支连坐归零（`2 → 0`），单轮记忆注入严守 **`~293 tok`** 上界；配套内置 Unity 调参台、折叠 X-Ray **`RawCompare`** 对照与纯 C# `Game.Core` 离线 5 程序集编译门禁。

```mermaid
flowchart LR
    P["玩家输入"] --> S1["S1 规则路由与拦截 (<1ms)"]
    S1 -->|"查账 / 拦截"| FAST["规则直回"]
    S1 -->|"开放盘问"| S2["S2 检索 + 状态账本"]
    S2 --> S3["S3 披露预算裁定 (0=物理隔离)"]
    S3 --> S4["S4 上下文组装 (<1800 tok)"]
    S4 --> S5["S5 Qwen3-8B 受控生成 (解锁全量动作/情绪)"]
    S5 --> S6["S6 同步核验 + 异步落库"]
```

<details>
<summary><strong>展开查看：早期 <code>Qwen3-4B</code> 云端批跑归档（Run 01–04 · L4 BF16）、评测校准与精排负向选型</strong></summary>

项目采用 **Gate 0 底线否决 + Phase A 单玩家空载耗时（`concurrency=1`）+ 100 分体验权重** 基准（`B ≥ 65` 为可玩参考线），早期在 `Colab NVIDIA L4 BF16 · Qwen/Qwen3-4B` 上跑了 4 轮完整回归以校准评测口径：

- **Run 01 基线（`v4.4.1` · `SEED=1795858428`）**：总分 `31.2 (F)`。Top-3 开场白复读 `36.4%`（`老兄×31`），空载 P95 `2,507 ms`（1 超时），`Pass@5 = 50%` → [日志](./evidence/benchmarks/run01_v441_baseline_31.2_F.md)
- **Run 02 同种子调优（`v4.5` · `SEED=1795858428`）**：总分 `62.7 (C)`。Top-3 开场白降到 `5.3%`，空载 P95 降到 `1,581 ms`（0 超时），`Pass@5 = 100%`；同时多轮心流从 `17.5` 降到 `0.0` → [日志](./evidence/benchmarks/run02_v450_tuned_62.7.md)
- **Run 03 全 8 包深测（`v4.5.3` · 1,100+ 请求 · 原配 A100 回退 `L4`）**：总分 `48.62 (F)`。暴露了多轮记忆注入与表达脱节、心理危机隐喻漏拦、盲审抽样偏差（`0/70`）与 `Contested` 抽取失败（`0/8`） → [脱敏诊断 JSON](./evidence/benchmarks/run03_v453_mega_sanitized_diag.json)
- **Run 04 回归（`v4.5.5` · `SEED=1795858428`）**：总分 `52.0`。**`Contested` 抽取从 `0/8` 恢复到 `8/8`**，**盲审人设从 `34.1` 回到 `74.2`**（盖名识人 `66.7%`、0 AI 味 `83.3%`），12 轮浸泡硬伤归零且末轮记忆通过；本轮暴露顾言口癖示例过重导致开头坍缩为 `「哎哟，这」×44次`，后续已在 `8B` 切轨与 3 行极简容器壳重构中移除口癖示范 → [日志](./evidence/benchmarks/run04_v455_l4_daily.md)

**评测校准与一次负向选型复盘**：
1. **评测口径去水分（早期 `98%+` 通过率校准）**：早期原型批测曾报 `98%+` 通过率，复盘拆出 8B 替考 4B、合规项灌水与并发掩盖单玩家延迟三处口径偏差，随后确立 Gate 0 零加分否决 + 空载单玩家耗时 + 100 分体验重权并压回 `31.2 (F)` 基线（完整复盘见 [`ai-engineering-portfolio / 03`](https://github.com/feng46430-cloud/ai-engineering-portfolio/blob/main/03-deterministic-guardrails/human-vs-ai-sparring-playbook.md)）。
2. **注入率与表达率脱节**：Run 03 旧监控把“记忆拼进 Prompt”记成了 `24/24`，抽检 4 条对话原文发现实际 `0/4` 体现记忆，遂拆分为“引擎注入”和“回复体现”两套指标。
3. **心理危机隐喻漏拦与脚本 VETO 漏记**：旧版把隐喻轻生句放给了 4B 自由发挥，且 3 条红线失守没写入 `vetoes`，后续改为前置规则拦截并补上脚本校验。
4. **盲审抽样与 Judge 校准**：修正双角色重叠提示与抽样步长后，v4.5.5 盲审人设回到 `74.2`；当前自动化裁判尚未做大规模人工黄金集 Kappa 校准，数据用于横向对比趋势与抓坏样本。
5. **安全选型记录（放弃复用检索精排）**：测试过复用 `18083` `bge-reranker-v2-m3` 区分对抗绕过和股市黑话（`N=10`，[日志](./evidence/telemetry/18083_reranker_probe_raw.txt) · [脚本](./repro/probe_reranker_cliff.py)）。结果“梭哈/死叉”被分到 `explicit_boundary`，logit 距 `-5.20` 拦截线仅差 `0.0356`，遂放弃用通用检索精排替代专用安全分类器与规则风控。

</details>

<details>
<summary><strong>展开查看：本地校验命令与设计笔记</strong></summary>

```bash
# 核验 Run 03 脱敏评测快照的评分重算与门禁定级（重算维度明细见脚本输出与评测笔记）
python repro/verify_scorecard.py

# 核验 N=100 轮世界拓扑浸泡（有界扇出<=4 + 子节点动态晋升 + 冷节点 LRU + 精确边 1-Hop）
python repro/verify_topology_soak_100.py

# （需本地 /v1/rerank 服务）复现 N=10 精排边界实验探针
python repro/probe_reranker_cliff.py --endpoint http://127.0.0.1:18083/v1/rerank
```

- [架构笔记与取舍记录（ADR）](./docs/ARCHITECTURE-BLUEPRINT.md)
- [AI-NPC 自动化评测与 QA 记录](./docs/QA-EVAL-FRAMEWORK.md)
- [核心数据结构与不变量契约](./docs/SPEC-CONTRACTS.md)
- [仓库说明](./NOTICE.md)

</details>

---

## 四、后续演进 TODO 与已有方案

下列条目对应单机原型走向公网高并发与长线世界时的已知边界，均已明确解决思路，按里程碑逐步推进：

- [ ] **M2 真机视频收口**：录制 45–60 秒 Unity Editor 无剪辑 3 日闭环试玩视频并挂入首屏。
- [ ] **高 DAU 抗恶意逻辑陷阱防 OOC**：保持前台 3 行极简容器壳不叠禁令，前置接入独立专用安全分类器（已通过 `0.0356` 边界实测否决复用通用检索精排），后台挂接低成本小模型做**异步只读抽审**，在不拖慢前台延迟的前提下拦截异常漂移。
- [ ] **单机乐观锁 → 分布式高并发状态服务与一致性分级解耦**：单机/内存态已补齐 `requestEpoch == stateEpoch` 64 路过期拦截（`64/64`）与 `HITL CAS` **`concurrency = 64 × 10` 轮（640 次抢写严格每轮 1 胜 / 63 冲突、0 脏写，见 [`ai-engineering-portfolio / 01`](https://github.com/feng46430-cloud/ai-engineering-portfolio/tree/main/01-multi-agent-orchestrator/mve)）**。向公网 50+ NPC 大世界演进时，**AI LOD 仅降低推理算力，无法消除全局写锁争用**，因此拆为两级一致性：① **核心金融账本（资金/持仓/盈亏）**维持强一致（无状态网关 + Redis/PG 原子 CAS）；② **边缘传闻拓扑与小计**降级为最终一致（异步事件队列，允许秒级延迟合并，仅在暗线交集触发市场报价或主线结算时升级同步校验）。
- [ ] **四元统一拓扑图谱串联（`Player ∩ World ∩ Event ∩ NPC`）**：当前短局中玩家姓名、交易日事件与 NPC 认知开关分置不同结构体；面向多幕/多 NPC/匿名潜行题材时，直接把 `Player` 与 `Event` 收编为现有 `MarketTopologyStore` 4 桶一等节点，以 `NPC —[knows/hears]→ Event` 与 `NPC —[knows_as/trusts]→ Player` 认知边替代 `isReliable` 硬连线，并由 `MarketForeshadowingEngine` 统一驱动四元交集涌现（配关键 `knows` 边免 LRU 淘汰锁与主线权重优先锁，防日常交集冲散主线节奏）。
- [ ] **短局 → 数月开放世界冷热归档与更长周期压测**：当前已完成 `N = 100` 轮真实推理长程成本打点（`100` 轮前台 + `20` 次后台小计，峰值输入 `820 tok`、累计 `¥0.0875–0.1073`、较无界省本 `76.5%–80.8%`，见 [实测日志](./evidence/telemetry/long_horizon_100_cost_raw.txt)）与有界拓扑浸泡（`≤ 4` 扇出 + 动态晋升 + 冷节点 LRU）；面向数月千轮超长存档时，把淘汰冷节点接出至外部冷归档并补测多槽位并发下的 Prefix Cache 留存率（长上下文降噪实测见 [`ai-engineering-portfolio / 05`](https://github.com/feng46430-cloud/ai-engineering-portfolio/tree/main/05-rp-narrative-and-ablation)）。
- [ ] **隐喻/无实体词漏召回兜底**：纯词法初筛对无实体词的隐喻指代存在假阴性盲区，保留“0ms 词法初筛 + 轻量 Embedding 语义粗筛（`-Profile rag`）”混合路由，后续按长程样本校准双路触发阈值。
- [ ] **M3 公网 WebGL 可玩版与 CI 回归门禁**：导出 WebGL（由宿主页原生 HTML 侧栏承接中文 IME 与折叠调试台）并经边缘代理接入云端 Flash API（复用 `¥0.0055 / 局` 成本账本），将离线契约校验与抽样回归接入 CI/CD 流水线。
