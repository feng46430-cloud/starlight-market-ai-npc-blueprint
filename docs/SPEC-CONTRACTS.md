# 核心数据结构与验收不变量（抽象契约）

本文档以简明 YAML 抽象《星海交易局》规则层（`Game.Core`）的核心数据结构，聚焦“引擎算账、模型演戏”的边界切分。

---

## 1. 市场账本状态（`MarketSessionState`）

行情价格与盈亏完全由确定性规则计算，模型不接触资金计算逻辑。

```yaml
MarketSessionState:
  dayIndex: int                # 1..3 交易日
  phase: enum [BlindOpen, IntradayProbe, ClosingSettle, FinalReveal]
  openPrice: decimal
  currentPrice: decimal
  cashBalance: decimal         # >= 0，买卖前后总资产守恒
  positionShares: int          # 正=多头，负=空头，0=空仓
  realizedPnl: decimal
  hiddenEvents:                # 后台隐藏事件（物理隔离，不进前台 UI）
    - { day, direction, magnitudePct, officialAnnouncement }
```

---

## 2. 对话裁决单（`TurnDirective`）与结构化状态

```yaml
NpcStructuredState:
  npcId: string
  trust: int                   # [0, 100] 钳制
  suspicion: int               # [0, 100] 钳制
  mood: int                    # [-100, 100] 钳制
  disclosureLevel: int
  unlockedClues: string[]

TurnDirective:
  npcId: string
  directiveIntent: enum [CasualReply, ColdDeflect, LeakSubtleHint, HypeRumor, EvasiveStall]
  disclosureBudget: int        # 0 = 机密物理不进模型上下文；>=1 = 受控注入线索片段
  allowedInfoSnippet: string
  targetEmotion: string
  targetAction: string
  verdictSource: enum [L1_Live, L0_TimeoutFallback, L0_BadJsonFallback, RawModelCompare]
```

---

## 3. 版本锁与状态回退

- **`stateEpoch` 乐观版本锁**：单调递增整数；后台 8B 异步摘要写回前强制校验 `requestEpoch == stateEpoch`，丢弃过期迟到回包。
- **多状态同步回退**：撤回回合时同步回滚对话流、账本与 NPC 数值、动态向量分片，避免出现“对话已撤回但好感/账本残留未来态”的脏数据。

---

## 4. 四类相对不变量验收标准

| 类别 | 验收原则 | 示例 |
| :--- | :--- | :--- |
| **同条件对比** | 相同输入下，加锁组与裸模型组产出可观测方向差异 | 奉承套话时加锁组拒答守密，裸模型组泄密 |
| **理论区间** | Token、数值范围与耗时落在预设边界内 | 输入 `< 1,800 tok`，数值不越 `[0, 100]` |
| **单调性** | 负载或故障变化时表现符合预期趋势 | 精排不可用时显式降级回退并记录 `stage` |
| **守恒性** | 状态迁移、并发或撤回后总账一致 | 买卖前后资金守恒；迟到异步写回丢弃 |
