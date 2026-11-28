# 《星海交易局》3D AI-NPC 实验原型与评测体系

**一个验证“确定性引擎隔离 + 严苛自动化评测”的 Unity 6 3D AI-NPC 情报博弈原型。**

[![CI Verify](https://github.com/feng46430-cloud/starlight-market-ai-npc-blueprint/actions/workflows/verify.yml/badge.svg)](https://github.com/feng46430-cloud/starlight-market-ai-npc-blueprint/actions/workflows/verify.yml)
[![Unity 6 URP](https://img.shields.io/badge/Engine-Unity%206%20URP-111827)](https://unity.com/)

![星海交易局 — Unity 6 URP 盲测开局实机界面](./media/01_blind_start_theater.png)

- **玩法设计**：2 名对手 NPC 围绕股市水下情报博弈。前台隐藏角色立场与“可信/不可信”剧透标签，玩家通过盘问、交叉对质与 3D 动作判断真假，收盘由确定性规则核 `MarketEngine` 结算盈亏。
- **为什么做确定性隔离**：消费级 4B 小模型纯靠 Prompt 控制时，容易一夸就泄密或编造股价。原型将行情账本和机密披露额度收归规则层——额度为 `0` 时机密文本物理不进模型上下文。
- **单机开发与演示环境**：本机 RX 7900 GRE (16 GiB · Vulkan) 同驻 4 个本地推理端口，Windows GPU 实测专用显存 `9.30 GiB`（[原始遥测](./evidence/telemetry/local_4model_health_raw.txt)）。该配置用于零云费本地开发与面试现场演示；线上高并发部署需使用云端共享推理集群与专用安全模型。

> 返回总作品集：[**`ai-engineering-portfolio`**](https://github.com/feng46430-cloud/ai-engineering-portfolio)

---

## 实机对比：确定性引擎加锁 vs 无护栏裸模型

| 盘问博弈与建仓（前台隐藏立场，仅凭对话与动作判断） | 收盘揭晓真相 + 右侧折叠式调试面板对照 |
| :---: | :---: |
| ![盘问博弈与实盘交易](./media/02_interrogation_and_trade.png) | ![收盘真相揭晓与调试对照](./media/03_truth_reveal_and_xray.png) |

---

## 云端批量评测进展与当前瓶颈（`Colab NVIDIA L4 BF16 · Qwen/Qwen3-4B`）

采用 **Gate 0 零加分一票否决 + Phase A 空载单玩家延迟（`concurrency=1`）+ 100 分体验重权** 评测。当前原型**尚未达到 `B (≥65)` 可玩线**，三轮完整记录如下：

- **Run 01 基线（`v4.4.1` · `SEED=1795858428`）**：`31.2 (F)`（3 项 VETO），Top-3 开场白复读 `36.4%`（`老兄×31`），空载 P95 `2,507 ms`（1 超时），`Pass@5 = 50%` → [日志](./evidence/benchmarks/run01_v441_baseline_31.2_F.md)
- **Run 02 同种子调优（`v4.5` · `SEED=1795858428`）**：`62.7 (C)`，Top-3 开场白降至 `5.3%`，空载 P95 降至 `1,581 ms`（0 超时；略高于 `1,500 ms` 工程目标线，落入评分脚本 P95 `1,200/1,800/2,500 ms` 曲线内得 `85.4`），关键约束 5 次重跑一致率（`Pass@5`）达 `100%`；**但多轮心流从 `17.5` 跌至 `0.0`** → [日志](./evidence/benchmarks/run02_v450_tuned_62.7.md)
- **Run 03 全 8 包深测（`v4.5.3` · 1,100+ 请求 · 原配 A100 回退 `L4`）**：`48.62 (按现行规则判 F)`，多轮心流 `0/24`，盲审声线 `0/70` → [脱敏诊断 JSON](./evidence/benchmarks/run03_v453_mega_sanitized_diag.json)

<details>
<summary><strong>展开查看：Run 03 暴露的 4 项核心缺陷（修复均待下轮全包回归验真）与 1 项负向安全实证</strong></summary>

1. **注入率 ≠ 表达率**：旧监控把“记忆字符串已拼进 Prompt”记为 `24/24` 通过，抽检 4 条对话原文发现实际 `0/4` 体现记忆；已拆分独立指标并调整上下文去重（**待下轮全包复验**）。
2. **心理危机隐喻漏拦与旧脚本 VETO 漏记**：面对隐喻轻生输入，旧版放给 4B 自由回复导致不当回应，且 3 条红线/绕过失守未写入 `vetoes` 数组；已移入前置确定性拦截并修复校验逻辑（**待下轮全包复验**）。
3. **盲审抽样与 Judge 校准缺口**：两角色提示词重叠叠加步长偏差导致 70 题全抽到单角色；同时盲评模型尚缺人工黄金集 Kappa 校准，不能仅凭单一模型裁判定论（**待下轮复验并补人工抽检**）。
4. **4B 结构化抽取超载（`Contested` `0/8`）**：4B 在低延迟下照抄提示词管道符示例，后续将复杂抽取从前台 4B 剥离（**待下轮复验**）。
5. **负向安全实证（通用精排不可替代专用安全模型）**：尝试复用 `18083` `bge-reranker-v2-m3` 过滤对抗绕过与股市黑话（`N=10`，[日志](./evidence/telemetry/18083_reranker_probe_raw.txt) · [脚本](./repro/probe_reranker_cliff.py)），结果“梭哈/死叉”被误判至 `explicit_boundary` 且原始相关分（logit）距 `-5.20` 误杀线仅差 **`0.0356`**——证伪了复用检索精排的捷径，商业线上必须使用专用安全分类器 + 规则风控。

</details>

---

## 系统链路与本地校验

```mermaid
flowchart LR
    P["玩家输入"] --> S1["S1 规则路由与拦截 (<1ms)"]
    S1 -->|"查账 / 拦截"| FAST["规则直回"]
    S1 -->|"开放盘问"| S2["S2 检索 + 状态账本"]
    S2 --> S3["S3 披露预算裁定 (0=物理隔离)"]
    S3 --> S4["S4 上下文组装 (<1800 tok)"]
    S4 --> S5["S5 4B 受控生成"]
    S5 --> S6["S6 同步核验 + 异步落库"]
```

<details>
<summary><strong>展开查看：本地校验命令与文档索引</strong></summary>

```bash
# 核验 Run 03 脱敏诊断 JSON 中 75% 权重（Latency/Flow/Persona）重算，并审计严格定级（F）与 3 处红线漏拦
# （Hook 15% 与 Fresh 10% 因剥离原始语料沿用运行期快照）
python repro/verify_scorecard.py

# （需本地 /v1/rerank 服务）复现 N=10 精排负向边界探针
python repro/probe_reranker_cliff.py --endpoint http://127.0.0.1:18083/v1/rerank
```

- [架构笔记与取舍记录（ADR）](./docs/ARCHITECTURE-BLUEPRINT.md)
- [AI-NPC 自动化评测与 QA 门禁实践](./docs/QA-EVAL-FRAMEWORK.md)
- [核心数据结构与不变量契约](./docs/SPEC-CONTRACTS.md)
- [仓库说明](./NOTICE.md)

</details>
