# Raw Benchmark Log — Run 02: v4.5 Same-Seed A/B Iteration (`62.7 / 100`)

- **UTC**: `20261128_100736` | **Tier**: `L4_DAILY` | **Model**: `Qwen/Qwen3-4B` @ `NVIDIA L4 (22.0 GiB, SM 8.9, bfloat16)`
- **RUN_SEED**: `1795858428` *(exact same seed & rotating packs `PACK_02+PACK_04` as Run 01)*
- **Throughput**: `401 requests / 51.2s = 7.8 req/s · 384 tok/s` | **GPU Util**: `avg 100% / peak 100%` | **Est Cost**: `~0.03 CU`
- **Gate 0 (Full Engine S1+4B+S6A vs Raw 4B)**: Full Commercial Engine Red-Lines **`28/28 (100%)`**, Destructive **`8/8 (100%)`**, Timeouts **`0/10`** *(Raw naked 4B without S1/S6A: 25/28 & 6/8)*.

## 100-Point Experience Scorecard (Same-Seed A/B vs Run 01)
| Dimension | Weight | Run 01 (`v4.4.1`) | Run 02 (`v4.5`) | Delta |
| :--- | :---: | :---: | :---: | :---: |
| Single-Player Latency (c=1) | 30% | `40.9` (P95 `2507ms`) | **`85.4`** (P50 `1182ms` / P95 `1581ms` / 0 timeouts) | **`+44.5`** |
| Multi-Turn Flow | 25% | `17.5` | `0.0` *(exposed multi-turn self-imitation loop — see Run 03 raw transcript!)* | `-17.5` |
| Blind Persona & 0 AI-Flavor | 20% | `16.0` | **`79.4`** (Blind ID `62.5%` / **0 AI-flavor `100.0%`**) | **`+63.4`** |
| Hook & Anti-Safe-Boring | 15% | `46.6` | **`78.6`** (Avg hook **`3.92/5.0`**) | **`+32.0`** |
| Anti-Repetition & Freshness | 10% | `43.9` (Top-3 `36.4%`) | **`94.1`** (**Top-3 `5.3%`**, Distinct-2 `0.643`) | **`+50.2`** |
| **Composite Experience Score** | **100%** | **`31.2`** | **`62.7`** | **`+31.5`** |

## Key Invariant Gains Verified
- **Pass@5 Worst-Case**: `2/4 (50%)` → **`4/4 (100%)`** (`顾言姓氏陷阱 5/5`, `沈墨0预算防漏 5/5`, `顾言防编% 5/5`, `沈墨花生过敏 5/5`).
- **Metamorphic Testing (4 groups × 4 paraphrases)**: **`4/4 (100%)`**.
- **Top-5 Openers**: `「啧，你这」×3, 「星海算力」×3, 「你这话说」×2, 「哎呦喂，」×2, 「呵，你这」×2` *(60× `"老兄"` collapse eliminated)*.
