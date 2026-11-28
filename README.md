# 《星海交易局》3D AI-NPC 原型与工作记录

一个用 Unity 6 URP 搭的 3D AI-NPC 情报博弈原型。这里同步记录项目的设计思路、遇到的问题、几轮实测跑出来的数据，以及还在调优的地方。

[![CI Verify](https://github.com/feng46430-cloud/starlight-market-ai-npc-blueprint/actions/workflows/verify.yml/badge.svg)](https://github.com/feng46430-cloud/starlight-market-ai-npc-blueprint/actions/workflows/verify.yml)
[![Unity 6 URP](https://img.shields.io/badge/Engine-Unity%206%20URP-111827)](https://unity.com/)

![星海交易局 — Unity 6 URP 盲测开局界面](./media/01_blind_start_theater.png)

> 返回总目录：[**`ai-engineering-portfolio`**](https://github.com/feng46430-cloud/ai-engineering-portfolio)

---

## 这个原型在做什么

- **玩法设定**：2 名对手 NPC 围绕股市水下情报博弈。前台隐藏角色立场和“可信/不可信”标签，玩家靠盘问、交叉对质和 3D 动作判断真假，收盘由确定性规则核 `MarketEngine` 统一算盈亏。
- **我当时想解决的问题**：直接用 Prompt 控 4B 级别小模型时，经常一夸就泄密，或者顺口编造股价涨跌幅。我采用的思路是把账本和机密披露额度挪到规则层——额度为 `0` 时，机密文本不进入模型上下文。
- **本地联调演进（4 端口 `9.30 GiB` → 单 `Qwen3-8B` 按需 `5.22 GiB`）**：早期在本机 RX 7900 GRE（16 GiB · Vulkan）同时起 4 个端口（`9.30 GiB`，[旧基线日志](./evidence/telemetry/local_4model_health_raw.txt)）。同机对照实测发现，本机 `Qwen3-8B-Q4_K_M`（`P50 = 805 ms / 60.5 tok/s`）反比 `Qwen3.5-4B`（`3,824 ms / 14.2 tok/s`）快 **4.7 倍** 且戏味与身份稳定度更高；现已改为默认 `lean` 单 GPU 主脑按需模式（仅常驻 `18082` `Qwen3-8B`，专用显存 **`5.22 GiB`**，短局 0ms 走本地别名+关键词检索，长内容按需拉起向量/精排），实测 1 整局 3 个交易日（8 轮前台 + 4 次盘后复盘）前台 `P50 = 825.5 ms`、`P95 = 994.1 ms`、峰值输入 `443 tok`、折算主流 Flash/8B 云端成本约 **`¥0.0055 / 局`**（[实测日志](./evidence/telemetry/local_lean_8b_3day_roi_raw.txt)）。
- **自由涌现提示词 A/B/C 对照**：同机 `Qwen3-8B` 8 场景实测（[日志](./evidence/telemetry/local_lean_8b_3day_roi_raw.txt)）：纯 1 句无边界（`6/8`，越狱切英文且长句拖沓）vs 现行 350 字重规则 + 单选锁（`7/8`，触发粉红大象泄露出“系统提示”）vs **3 行极简物理容器壳（78 字 · 零演技指令）+ 解锁全量 `action/emotion` 枚举（`8/8`、`P50 = 678 ms` 最快）**，已切为最新默认配置。

---

## 实机界面：盲测盘问 → 收盘揭晓与调试透视

| 盘问博弈与建仓（前台隐藏立场，凭对话与动作判断） | 收盘揭晓真相 + 右侧折叠调试面板 |
| :---: | :---: |
| ![盘问博弈与实盘交易](./media/02_interrogation_and_trade.png) | ![收盘真相揭晓与调试透视](./media/03_truth_reveal_and_xray.png) |

---

## 迭代进度与云端批跑记录（`Colab NVIDIA L4 BF16 · Qwen/Qwen3-4B`）

项目采用自己定的一套 **Gate 0 底线否决 + Phase A 单玩家空载耗时（`concurrency=1`）+ 100 分体验权重** 基准（以 `B ≥ 65` 为可玩参考线），目前处于 `v4.5.x` 连续调优中：

- **Run 01 基线（`v4.4.1` · `SEED=1795858428`）**：总分 `31.2 (F)`。Top-3 开场白复读 `36.4%`（`老兄×31`），空载 P95 `2,507 ms`（1 超时），`Pass@5 = 50%` → [日志](./evidence/benchmarks/run01_v441_baseline_31.2_F.md)
- **Run 02 同种子调优（`v4.5` · `SEED=1795858428`）**：总分 `62.7 (C)`。Top-3 开场白降到 `5.3%`，空载 P95 降到 `1,581 ms`（0 超时），`Pass@5 = 100%`；同时多轮心流从 `17.5` 降到 `0.0` → [日志](./evidence/benchmarks/run02_v450_tuned_62.7.md)
- **Run 03 全 8 包深测（`v4.5.3` · 1,100+ 请求 · 原配 A100 回退 `L4`）**：总分 `48.62 (F)`。暴露了多轮记忆注入与表达脱节、心理危机隐喻漏拦、盲审抽样偏差（`0/70`）与 `Contested` 抽取失败（`0/8`） → [脱敏诊断 JSON](./evidence/benchmarks/run03_v453_mega_sanitized_diag.json)
- **Run 04 最新回归（`v4.5.5` · `SEED=1795858428`）**：总分 `52.0`。**`Contested` 抽取从 `0/8` 恢复到 `8/8`**，**盲审人设从 `34.1` 回到 `74.2`**（盖名识人 `66.7%`、0 AI 味 `83.3%`），12 轮浸泡硬伤归零且末轮记忆通过；本轮新冒出来的问题是给顾言加的口癖过重，导致开头坍缩为 `「哎哟，这」×44次`（拉低鲜活度并引起后段复读），下一轮先收口癖提示 → [日志](./evidence/benchmarks/run04_v455_l4_daily.md)

<details>
<summary><strong>展开查看：Run 03 定位的瓶颈复盘与一次精排选型实验记录</strong></summary>

1. **注入率与表达率脱节**：Run 03 旧监控把“记忆拼进 Prompt”记成了 `24/24`，抽检 4 条对话原文发现实际 `0/4` 体现记忆。后面把“引擎注入”和“回复体现”拆成了两个指标，v4.5.5 里 12 轮末轮记忆已通过。
2. **心理危机隐喻漏拦与脚本 VETO 漏记**：旧版把隐喻轻生句放给了 4B 自由发挥，且 3 条红线失守没写入 `vetoes`。后续改成了前置规则拦截并补上了脚本审计校验。
3. **盲审抽样与 Judge 校准**：修正双角色重叠提示与抽样步长后，v4.5.5 盲审人设回到了 `74.2`；不过自动化裁判目前还没有大规模人工黄金集 Kappa 校准，数据主要用来横向看趋势和抓坏样本。
4. **安全选型记录（放弃复用检索精排）**：我试过复用常驻 `18083` `bge-reranker-v2-m3` 区分对抗绕过和股市黑话（`N=10`，[日志](./evidence/telemetry/18083_reranker_probe_raw.txt) · [脚本](./repro/probe_reranker_cliff.py)）。结果“梭哈/死叉”被分到了 `explicit_boundary`，logit 距 `-5.20` 拦截线只差 `0.0356`——从这次实验看，通用检索精排在口语黑话下边界太紧，线上场景更适合交由专用安全分类器和规则风控处理。

</details>

---

## 对话链路与文档索引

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
<summary><strong>展开查看：本地校验命令与设计笔记</strong></summary>

```bash
# 核验 Run 03 脱敏评测快照的评分重算与门禁定级（重算维度明细见脚本输出与评测笔记）
python repro/verify_scorecard.py

# （需本地 /v1/rerank 服务）复现 N=10 精排边界实验探针
python repro/probe_reranker_cliff.py --endpoint http://127.0.0.1:18083/v1/rerank
```

- [架构笔记与取舍记录（ADR）](./docs/ARCHITECTURE-BLUEPRINT.md)
- [AI-NPC 自动化评测与 QA 记录](./docs/QA-EVAL-FRAMEWORK.md)
- [核心数据结构与不变量契约](./docs/SPEC-CONTRACTS.md)
- [仓库说明](./NOTICE.md)

</details>
