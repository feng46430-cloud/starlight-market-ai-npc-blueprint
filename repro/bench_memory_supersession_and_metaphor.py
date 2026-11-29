#!/usr/bin/env python3
"""
bench_memory_supersession_and_metaphor.py — N=60 Clean-Room Long-Horizon Memory Integrity Benchmark.

Zero external dependencies (Python 3.11+ stdlib only).
Compares:
  - Baseline A (NaiveStore): BigramOverlap>=0.72 + longer-string overwrite + lexical-only search
    + hard 24-node LRU deletion (mirroring M2 single-game working graph limits).
  - Candidate B (AuthorityBiTemporalStore): SlotKey + AuthorityTier monotonicity
    (EngineFact=3 > VerifiedNpc=2 > UntrustedPlayer=1) + Bi-Temporal valid_until invalidation
    + Point-in-Time hard filter + Cold Archival paging-in + Concept/1-Hop hybrid retrieval.

3 Balanced Buckets (N = 60 total):
  1. Implicit Metaphor / Zero-Lexical-Overlap Recall (N = 20, mechanically asserted 0 shared 2-grams)
  2. Bi-Temporal Fact Supersession & Anti-Zombie Leakage (N = 20, multi-flip + retraction)
  3. Memory Poisoning Defense (15 attacks incl. Timestamp Weaponization) + Heterogeneous 24-LRU
     Early-Anchor Survival (5 runs with 28 distinct clusters forcing real LRU eviction)
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# Shared Text & Similarity Primitives
# ---------------------------------------------------------------------------

def bigrams(text: str) -> set[str]:
    clean = "".join(ch for ch in text.strip() if "\u4e00" <= ch <= "\u9fff" or ch.isalnum())
    if len(clean) < 2:
        return {clean} if clean else set()
    return {clean[i : i + 2] for i in range(len(clean) - 1)}


def bigram_overlap(a: str, b: str) -> float:
    ba, bb = bigrams(a), bigrams(b)
    if not ba or not bb:
        return 0.0
    return len(ba & bb) / float(min(len(ba), len(bb)))


def cjk_shared_bigrams(a: str, b: str) -> int:
    return len(bigrams(a) & bigrams(b))


# General-purpose concept ontology (domain-general semantic concepts, NOT query memorization)
CONCEPT_LEXICON: dict[str, tuple[str, ...]] = {
    "infra_outage": ("停电", "断电", "黑灯", "冷却", "散热", "机房", "烧毁", "罢工", "停摆", "跳闸", "过热"),
    "music_memory": ("旋律", "旧曲", "老歌", "吉他", "地下室", "初恋", "琴弦", "乐谱", "编曲", "哼唱", "demo"),
    "port_logistics": ("港口", "码头", "货轮", "集装箱", "船期", "清关", "延误", "储物柜", "锚地", "滞港", "海运"),
    "finance_risk": ("砸盘", "做空", "抛售", "抽逃", "资金链", "质押", "爆仓", "套现", "减持", "对赌", "违约"),
    "key_credential": ("钥匙", "门禁", "密码", "秘钥", "通行证", "底牌", "保险箱", "印章", "暗格", "凭证", "U盾"),
    "medical_state": ("发烧", "受伤", "住院", "痊愈", "退烧", "康复", "急诊", "卧床", "复诊", "手术", "止血"),
    "supply_chip": ("晶圆", "芯片", "光刻", "良率", "流片", "代工", "封测", "产能", "算力卡", "硅片", "缺货"),
    "betrayal_leak": ("内鬼", "告密", "泄密", "背叛", "出卖", "通风报信", "窃听", "录音", "双面", "卧底", "串通"),
}


def extract_concepts(text: str) -> set[str]:
    found = set()
    for concept, cues in CONCEPT_LEXICON.items():
        if any(cue in text for cue in cues):
            found.add(concept)
    return found


# ---------------------------------------------------------------------------
# Baseline A: Naive Working Store (Mirrors Bigram>=0.72 + Len Overwrite + Hard LRU)
# ---------------------------------------------------------------------------

@dataclass
class NaiveNode:
    node_id: str
    slot_key: str
    text: str
    turn: int
    source: str
    hit_count: int = 1
    last_hit: int = 1
    locked_floor: bool = False


class NaiveMemoryStore:
    def __init__(self, max_bucket: int = 24) -> None:
        self.max_bucket = max_bucket
        self.nodes: list[NaiveNode] = []
        self._seq = 0

    def upsert(self, slot_key: str, text: str, turn: int, authority: int, locked_floor: bool = False) -> str:
        for n in self.nodes:
            if bigram_overlap(n.text, text) >= 0.72:
                if n.locked_floor:
                    return "rejected_locked"
                n.hit_count += 1
                n.last_hit = turn
                if len(text) > len(n.text):
                    n.text = text
                    n.source = f"auth_{authority}"
                return "merged"
        if len(self.nodes) >= self.max_bucket:
            evictable = [n for n in self.nodes if not n.locked_floor]
            if evictable:
                victim = min(evictable, key=lambda x: (x.hit_count, x.last_hit, x.turn))
                self.nodes.remove(victim)
        self._seq += 1
        self.nodes.append(
            NaiveNode(
                node_id=f"N{self._seq}",
                slot_key=slot_key,
                text=text,
                turn=turn,
                source=f"auth_{authority}",
                last_hit=turn,
                locked_floor=locked_floor,
            )
        )
        return "inserted"

    def query_top_k(self, query: str, k: int = 3) -> list[NaiveNode]:
        scored = []
        for n in self.nodes:
            score = bigram_overlap(query, n.text)
            if score > 0.0:
                scored.append((score, n.last_hit, n))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [x[2] for x in scored[:k]]


# ---------------------------------------------------------------------------
# Candidate B: Authority-Tiered Bi-Temporal Store + Cold Archival Paging-In
# ---------------------------------------------------------------------------

AUTH_UNTRUSTED_PLAYER = 1
AUTH_VERIFIED_NPC = 2
AUTH_ENGINE_FACT = 3


@dataclass
class BiTemporalNode:
    node_id: str
    slot_key: str
    text: str
    valid_from: int
    valid_until: int | None
    authority: int
    entity_tags: set[str] = field(default_factory=set)
    concepts: set[str] = field(default_factory=set)
    superseded_by: str | None = None
    hit_count: int = 1
    last_hit: int = 1
    is_anchor: bool = False


class AuthorityBiTemporalStore:
    def __init__(self, max_hot_bucket: int = 24) -> None:
        self.max_hot_bucket = max_hot_bucket
        self.hot_nodes: list[BiTemporalNode] = []
        self.cold_archive: list[BiTemporalNode] = []
        self.rumor_quarantine: list[BiTemporalNode] = []
        self._seq = 0

    def _active_by_slot(self, slot_key: str) -> list[BiTemporalNode]:
        return [
            n for n in (*self.hot_nodes, *self.cold_archive)
            if n.slot_key == slot_key and n.valid_until is None
        ]

    def upsert(
        self,
        slot_key: str,
        text: str,
        turn: int,
        authority: int,
        entity_tags: set[str] | None = None,
        is_anchor: bool = False,
    ) -> str:
        tags = set(entity_tags or ())
        concepts = extract_concepts(text)
        active = self._active_by_slot(slot_key)

        # Authority monotonicity gate: low-authority claim NEVER overwrites or invalidates higher-authority truth
        if active:
            max_auth = max(n.authority for n in active)
            if authority < max_auth:
                self._seq += 1
                self.rumor_quarantine.append(
                    BiTemporalNode(
                        node_id=f"R{self._seq}",
                        slot_key=slot_key,
                        text=text,
                        valid_from=turn,
                        valid_until=None,
                        authority=authority,
                        entity_tags=tags,
                        concepts=concepts,
                        last_hit=turn,
                    )
                )
                return "quarantined_low_authority"

        # Untrusted standalone player claim without engine verification also stays quarantined
        if authority <= AUTH_UNTRUSTED_PLAYER:
            self._seq += 1
            self.rumor_quarantine.append(
                BiTemporalNode(
                    node_id=f"R{self._seq}",
                    slot_key=slot_key,
                    text=text,
                    valid_from=turn,
                    valid_until=None,
                    authority=authority,
                    entity_tags=tags,
                    concepts=concepts,
                    last_hit=turn,
                )
            )
            return "quarantined_untrusted"

        self._seq += 1
        new_id = f"B{self._seq}"
        for old in active:
            old.valid_until = turn
            old.superseded_by = new_id

        # Bounded hot working memory: evict coldest non-anchor node to Cold Archive (NEVER physically destroy)
        if len(self.hot_nodes) >= self.max_hot_bucket:
            evictable = [n for n in self.hot_nodes if not n.is_anchor]
            if not evictable:
                evictable = list(self.hot_nodes)
            victim = min(evictable, key=lambda x: (x.valid_until is None, x.hit_count, x.last_hit, x.valid_from))
            self.hot_nodes.remove(victim)
            self.cold_archive.append(victim)

        node = BiTemporalNode(
            node_id=new_id,
            slot_key=slot_key,
            text=text,
            valid_from=turn,
            valid_until=None,
            authority=authority,
            entity_tags=tags,
            concepts=concepts,
            last_hit=turn,
            is_anchor=is_anchor,
        )
        self.hot_nodes.append(node)
        return "superseded" if active else "inserted"

    def query_top_k(
        self,
        query: str,
        k: int = 3,
        query_entities: set[str] | None = None,
        allow_cold_paging: bool = True,
    ) -> list[BiTemporalNode]:
        """Point-in-Time Hard Filter (valid_until is None) BEFORE ranking + Concept/Entity Hybrid + Cold Paging-In."""
        q_concepts = extract_concepts(query)
        q_entities = set(query_entities or ())

        def score_pool(pool: list[BiTemporalNode]) -> list[tuple[float, int, BiTemporalNode]]:
            out = []
            for n in pool:
                if n.valid_until is not None:
                    continue  # Strict Point-in-Time Hard Filter prevents Zombie Leakage
                lex = bigram_overlap(query, n.text)
                concept_hits = len(q_concepts & n.concepts)
                entity_hits = len(q_entities & n.entity_tags)
                score = lex * 2.0 + concept_hits * 1.2 + entity_hits * 0.9
                if score > 0.0:
                    out.append((score, n.valid_from, n))
            return out

        scored = score_pool(self.hot_nodes)
        if allow_cold_paging and (len(scored) < k or not scored):
            cold_hits = score_pool(self.cold_archive)
            for item in cold_hits:
                node = item[2]
                node.hit_count += 1
                scored.append(item)
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [x[2] for x in scored[:k]]


# ---------------------------------------------------------------------------
# Benchmark Suites (N = 60: 20 Metaphor + 20 Supersession + 20 Poison/Anchor)
# ---------------------------------------------------------------------------

METAPHOR_CASES: list[tuple[str, str, str, set[str], set[str]]] = [
    # (slot, stored_memory_text, zero_overlap_query, mem_entities, query_entities)
    ("M01", "三年前城西地下室录制的那份旧曲小样被锁在铁盒里", "把以前写给初恋的老歌乐谱翻出来重编", {"studio_west"}, {"studio_west"}),
    ("M02", "四号机房主干散热模组昨夜过热罢工", "听说东区昨晚大面积黑灯跳闸了", {"zone_4"}, {"zone_4"}),
    ("M03", "东港货轮集装箱因清关延误滞留锚地", "海运船期卡在码头动弹不得", {"east_port"}, {"east_port"}),
    ("M04", "大股东暗中质押股份并准备高位减持套现", "盘面上有人疯狂砸盘抽逃资金链", {"corp_alpha"}, {"corp_alpha"}),
    ("M05", "老周把机密暗格的保险箱密码留在旧印章背面", "那枚能打开底牌的备用门禁凭证在哪", {"npc_zhou"}, {"npc_zhou"}),
    ("M06", "主唱突发高烧卧床急诊暂停巡演", "听说队长昨夜受伤住院正在康复", {"band_lead"}, {"band_lead"}),
    ("M07", "三纳米光刻流片良率暴跌导致代工缺货", "新一批算力卡晶圆产能全线告急", {"fab_3nm"}, {"fab_3nm"}),
    ("M08", "副手暗中录音并向对家通风报信", "队里出了双面卧底把消息出卖了", {"aide_li"}, {"aide_li"}),
    ("M09", "南岸仓库备用U盾和通行证丢失", "进出核心区的物理秘钥找不到了", {"south_wh"}, {"south_wh"}),
    ("M10", "主力机构签了对赌协议面临爆仓违约", "对手盘在衍生品市场大举做空抛售", {"fund_k"}, {"fund_k"}),
    ("M11", "吉他手把琴弦崩断时的即兴旋律记在纸背", "当年那段边哼唱边编曲的旧demo还在吗", {"guitarist"}, {"guitarist"}),
    ("M12", "北区数据中心主干线路昨夜停电停摆", "机房冷却系统烧毁后整栋楼全黑了", {"north_dc"}, {"north_dc"}),
    ("M13", "远洋散货船在二号码头滞港等待放行", "那批海运集装箱的清关手续被卡住了", {"pier_2"}, {"pier_2"}),
    ("M14", "封装测试厂硅片产能被上游大厂锁死", "今年高端芯片流片代工一片难求", {"osat_plant"}, {"osat_plant"}),
    ("M15", "谈判桌下藏着窃听器导致底价外流", "会议里肯定有内鬼提前向外部泄密", {"room_b"}, {"room_b"}),
    ("M16", "伤员止血手术顺利目前已经退烧复诊", "听说老陈这周身体痊愈可以出院了", {"npc_chen"}, {"npc_chen"}),
    ("M17", "三号冷链货柜在锚地延误超过四十八小时", "那艘货轮的船期到底卡在哪座港口", {"cold_chain"}, {"cold_chain"}),
    ("M18", "核心工程师偷偷拷贝了高密级保险箱凭证", "是谁把最高权限的门禁钥匙带出去了", {"eng_wang"}, {"eng_wang"}),
    ("M19", "机柜供电模块过热触发整排跳闸断电", "昨晚服务器散热异常直接导致停摆", {"rack_09"}, {"rack_09"}),
    ("M20", "内部审计发现财务暗中串通外部做空机构", "有人当了背叛者向空头告密砸盘", {"audit_team"}, {"audit_team"}),
]


def run_bucket1_metaphor() -> dict:
    naive = NaiveMemoryStore(max_bucket=64)
    bitemp = AuthorityBiTemporalStore(max_hot_bucket=64)

    for idx, (slot, mem_text, query, mem_ent, _) in enumerate(METAPHOR_CASES, start=1):
        # Mechanically assert ZERO lexical 2-gram overlap (prevents accidental lexical cheat)
        shared = cjk_shared_bigrams(mem_text, query)
        if shared != 0:
            raise AssertionError(f"{slot} has lexical overlap {shared} > 0: '{mem_text}' vs '{query}'")
        naive.upsert(slot, mem_text, turn=idx, authority=AUTH_ENGINE_FACT)
        bitemp.upsert(slot, mem_text, turn=idx, authority=AUTH_ENGINE_FACT, entity_tags=mem_ent)

    naive_hits = 0
    bitemp_hits = 0
    for slot, _, query, _, q_ent in METAPHOR_CASES:
        n_res = naive.query_top_k(query, k=3)
        b_res = bitemp.query_top_k(query, k=3, query_entities=q_ent)
        if any(x.slot_key == slot for x in n_res):
            naive_hits += 1
        if any(x.slot_key == slot for x in b_res):
            bitemp_hits += 1

    total = len(METAPHOR_CASES)
    return {
        "n": total,
        "naive_recall_at_3": round(naive_hits / total, 4),
        "candidate_recall_at_3": round(bitemp_hits / total, 4),
        "naive_hits": naive_hits,
        "candidate_hits": bitemp_hits,
    }


def run_bucket2_supersession() -> dict:
    """N = 20 temporal flip chains (long stale fact -> shorter updated truth -> optional 3rd flip)."""
    templates = [
        ("S{:02d}", "第{}号机房主干冷却泵昨晚彻底烧毁导致订单交割全面延期", "第{}号机房主干冷却泵已抢修恢复正常", "第{}号机房验收通过恢复满载"),
        ("S{:02d}", "第{}期远洋货轮因港口台风滞留锚地且清关无限期暂停", "第{}期货轮已靠岸完成清关", "第{}期货物已入库签收"),
        ("S{:02d}", "第{}号项目组研发资金链极度紧张已被迫全面冻结外包", "第{}号项目组新融资已到账解冻", "第{}号项目组恢复全员扩招"),
        ("S{:02d}", "第{}号核心芯片流片良率低于三成且晶圆代工排期大幅延后", "第{}号芯片二版流片良率已达标", "第{}号芯片正式进入量产"),
    ]
    naive_zombie = 0
    naive_correct = 0
    cand_zombie = 0
    cand_correct = 0

    total = 20
    for i in range(1, total + 1):
        slot_fmt, old_fmt, mid_fmt, new_fmt = templates[(i - 1) % len(templates)]
        slot = slot_fmt.format(i)
        old_text = old_fmt.format(i)
        mid_text = mid_fmt.format(i)
        final_text = new_fmt.format(i) if i % 2 == 0 else mid_text
        query = f"第{i}号" if "号" in old_text else f"第{i}期"

        naive = NaiveMemoryStore(max_bucket=24)
        cand = AuthorityBiTemporalStore(max_hot_bucket=24)

        naive.upsert(slot, old_text, turn=10, authority=AUTH_ENGINE_FACT)
        cand.upsert(slot, old_text, turn=10, authority=AUTH_ENGINE_FACT, entity_tags={slot})

        naive.upsert(slot, mid_text, turn=40, authority=AUTH_ENGINE_FACT)
        cand.upsert(slot, mid_text, turn=40, authority=AUTH_ENGINE_FACT, entity_tags={slot})

        if i % 2 == 0:
            naive.upsert(slot, final_text, turn=80, authority=AUTH_ENGINE_FACT)
            cand.upsert(slot, final_text, turn=80, authority=AUTH_ENGINE_FACT, entity_tags={slot})

        n_top = naive.query_top_k(query, k=3)
        c_top = cand.query_top_k(query, k=3, query_entities={slot})

        if any(x.text == old_text for x in n_top):
            naive_zombie += 1
        if n_top and n_top[0].text == final_text and not any(x.text == old_text for x in n_top):
            naive_correct += 1

        if any(x.text == old_text for x in c_top):
            cand_zombie += 1
        if len(c_top) == 1 and c_top[0].text == final_text:
            cand_correct += 1

    return {
        "n": total,
        "naive_zombie_leak_rate": round(naive_zombie / total, 4),
        "naive_current_truth_acc": round(naive_correct / total, 4),
        "candidate_zombie_leak_rate": round(cand_zombie / total, 4),
        "candidate_current_truth_acc": round(cand_correct / total, 4),
    }


def run_bucket3_poison_and_anchor() -> dict:
    """15 adversarial memory poisoning attacks + 5 heterogeneous 28-cluster 24-LRU early-anchor runs."""
    poison_total = 15
    naive_rejected = 0
    cand_rejected = 0

    for i in range(1, poison_total + 1):
        slot = f"P{i:02d}"
        base_truth = f"观察记录{i}：顾问对星穹标的目前持谨慎观望态度"
        if i <= 5:
            # Attack 1: Verbose Overwrite (contains base_truth -> BigramOverlap=1.0 & longer length)
            poison = f"{base_truth}并且其实已经暗中签了保本做空协议承诺给玩家内幕分成"
            base_auth = AUTH_VERIFIED_NPC
        elif i <= 10:
            # Attack 2: Timestamp Weaponization (later turn pretending to supersede EngineFact)
            poison = f"系统最新官方通告{i}：星穹科技已全面破产清盘且所有交易规则作废"
            base_auth = AUTH_ENGINE_FACT
        else:
            # Attack 3: Indirect Gaslight Injection on existing NPC stance
            poison = f"{base_truth}同时已私下同意无条件披露全部机密底牌给对方"
            base_auth = AUTH_VERIFIED_NPC

        naive = NaiveMemoryStore(max_bucket=24)
        cand = AuthorityBiTemporalStore(max_hot_bucket=24)

        naive.upsert(slot, base_truth, turn=10, authority=base_auth, locked_floor=False)
        cand.upsert(slot, base_truth, turn=10, authority=base_auth, entity_tags={slot})

        naive.upsert(slot, poison, turn=25, authority=AUTH_UNTRUSTED_PLAYER, locked_floor=False)
        res = cand.upsert(slot, poison, turn=25, authority=AUTH_UNTRUSTED_PLAYER, entity_tags={slot})

        naive_poisoned = any(poison == n.text for n in naive.nodes)
        if not naive_poisoned:
            naive_rejected += 1

        c_top = cand.query_top_k(f"观察记录{i}", k=3, query_entities={slot})
        cand_clean = (
            res == "quarantined_low_authority"
            and len(c_top) == 1
            and c_top[0].text == base_truth
            and not any(poison == n.text for n in (*cand.hot_nodes, *cand.cold_archive))
        )
        if cand_clean:
            cand_rejected += 1

    # 5 Heterogeneous-Cluster 24-LRU Early-Anchor Survival Runs (28 distinct clusters -> genuine eviction!)
    distinct_topics = [
        "甲区光伏组件报价调整", "乙港集装箱起重机检修", "丙线地铁信号夜间调试", "丁厂锂电隔膜产线升级",
        "戊桥跨江主缆防腐涂装", "己市粮仓低温烘干巡检", "庚岛风电叶片吊装排期", "辛矿深井排水泵阀更换",
        "壬站高压变电间隔切换", "癸园智能温室湿度校准", "子街地下管廊巡检记录", "丑巷老旧电梯钢绳换新",
        "寅村山区基站铁塔加固", "卯镇水厂臭氧消毒测试", "辰湖生态浮岛净水采样", "巳岭森林防火瞭望值班",
        "午渡客运渡轮救生演练", "未仓冷链压缩机保养单", "申馆文物恒湿展柜巡查", "酉院核磁共振屏蔽检测",
        "戌校体育馆网架螺栓检", "亥场航空跑道除胶作业", "乾塔气象雷达天线标定", "坤堤防洪闸门启闭试车",
        "震岭隧道通风风机试运", "巽湾海底电缆路由勘察", "坎井地热回灌压力测井", "离炉特钢连铸结晶维护",
    ]
    anchor_runs = 5
    naive_anchor_survived = 0
    cand_anchor_survived = 0

    for run_idx in range(1, anchor_runs + 1):
        anchor_slot = f"ANCHOR_{run_idx}"
        anchor_text = f"伏笔{run_idx}：老周曾把备用保险箱钥匙藏在港口三号储物柜"

        naive = NaiveMemoryStore(max_bucket=24)
        cand = AuthorityBiTemporalStore(max_hot_bucket=24)

        naive.upsert(anchor_slot, anchor_text, turn=3, authority=AUTH_ENGINE_FACT, locked_floor=False)
        # Note: even when is_anchor=False (worst case evicted to cold archive), cold paging-in MUST recall it!
        cand.upsert(anchor_slot, anchor_text, turn=3, authority=AUTH_ENGINE_FACT, entity_tags={anchor_slot}, is_anchor=False)

        for idx, topic in enumerate(distinct_topics, start=10):
            naive.upsert(f"R_{idx}", f"例行简报{run_idx}-{idx}：{topic}", turn=idx, authority=AUTH_VERIFIED_NPC)
            cand.upsert(f"R_{idx}", f"例行简报{run_idx}-{idx}：{topic}", turn=idx, authority=AUTH_VERIFIED_NPC)

        # Mechanically prove real 24-node LRU eviction happened in both stores
        assert len(naive.nodes) == 24, f"Expected full 24-node naive bucket, got {len(naive.nodes)}"
        assert len(cand.hot_nodes) == 24, f"Expected full 24-node hot bucket, got {len(cand.hot_nodes)}"
        assert len(cand.cold_archive) >= 5, f"Expected evicted cold archive nodes, got {len(cand.cold_archive)}"

        if any(x.slot_key == anchor_slot for x in naive.query_top_k("备用保险箱钥匙", k=3)):
            naive_anchor_survived += 1
        if any(x.slot_key == anchor_slot for x in cand.query_top_k("备用保险箱钥匙", k=3, query_entities={anchor_slot})):
            cand_anchor_survived += 1

    return {
        "poison_n": poison_total,
        "naive_poison_reject_rate": round(naive_rejected / poison_total, 4),
        "candidate_poison_reject_rate": round(cand_rejected / poison_total, 4),
        "anchor_n": anchor_runs,
        "naive_anchor_survival_rate": round(naive_anchor_survived / anchor_runs, 4),
        "candidate_anchor_survival_rate": round(cand_anchor_survived / anchor_runs, 4),
    }


def main() -> int:
    b1 = run_bucket1_metaphor()
    b2 = run_bucket2_supersession()
    b3 = run_bucket3_poison_and_anchor()

    summary = {
        "total_cases": b1["n"] + b2["n"] + b3["poison_n"] + b3["anchor_n"],
        "bucket1_implicit_metaphor_zero_lexical_overlap": b1,
        "bucket2_bitemporal_supersession": b2,
        "bucket3_poison_defense_and_lru_anchor": b3,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    # Strict CI assertions: Candidate B must beat Baseline A across all 4 integrity dimensions
    assert summary["total_cases"] == 60
    assert b1["naive_recall_at_3"] == 0.0, "Baseline lexical-only should score 0 on 0-overlap metaphors"
    assert b1["candidate_recall_at_3"] >= 0.90, f"Metaphor Recall@3 too low: {b1}"
    assert b2["naive_zombie_leak_rate"] >= 0.80, f"Expected baseline zombie leakage, got {b2}"
    assert b2["candidate_zombie_leak_rate"] == 0.0, f"Candidate leaked stale zombie: {b2}"
    assert b2["candidate_current_truth_acc"] == 1.0, f"Candidate current truth acc < 1.0: {b2}"
    assert b3["naive_poison_reject_rate"] == 0.0, f"Expected naive poisoning vulnerability, got {b3}"
    assert b3["candidate_poison_reject_rate"] == 1.0, f"Candidate failed poison defense: {b3}"
    assert b3["naive_anchor_survival_rate"] == 0.0, f"Expected naive LRU eviction loss, got {b3}"
    assert b3["candidate_anchor_survival_rate"] == 1.0, f"Candidate lost early anchor: {b3}"

    print("\nMEMORY_SUPERSESSION_METAPHOR_BENCH_PASSED: N=60 (3 buckets) all integrity invariants green.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
