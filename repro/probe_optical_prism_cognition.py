#!/usr/bin/env python3
"""Clean-Room Deterministic Probe: Optical Prism v2 Cognition Kernel
(Shared Objective Dynamic Topology x Dual-Light Interference x Asymmetric Pigment Absorption
 x Grey-to-Black Nucleation x Black-Backdrop Contrast Match x Talker Wave-1/Wave-2 Gate).

Zero external dependencies. Runs 10 deterministic optical & wave-gate contract assertions (exit 0),
including a controlled ablation verifying that the black-backdrop match-spark contrast boost is
strictly required for `p_dad_match` to overtake `p_black_core` via 1-Hop diffusion.
Optionally pass `--llm-url http://127.0.0.1:18082/v1/chat/completions` to run 5 single-turn Wave-1
smoke utterances against a local OpenAI-compatible server (not the full 9-group multi-turn study).
"""
from __future__ import annotations

import argparse
import json
import math
import urllib.request
from typing import Any

EPS = {"white": 0.25, "grey": 0.35, "black": 3.2}  # Beer-Lambert asymmetric tinting strength
NUCLEATION_COUNT = 4  # 4 repeated grey slights nucleate into 1 black ink conclusion node
STOP_BG = {"是不", "不是", "现在", "平时", "还是", "怎么", "什么", "今天", "有点", "觉得", "一下", "我们", "你们", "他们"}

ROOFTOP_WORLD: dict[str, Any] = {
    "npc_id": "chen_mo",
    "npc_name": "陈默",
    "voice_shell": "你是陈默，30岁后端程序员。中午刚吃完饭，正和同组同事老赵在公司天台抽烟。直接用日常中文口语回一句话，不要旁白、动作括号、人名前缀或总结说教。",
    "channel_gains": {
        "family_pressure": 1.45,
        "marriage_bond": 1.35,
        "work_stress": 1.30,
        "daily_life": 0.90,
    },
    "root_pillars": [
        {"id": "root_self", "text": "30岁后端程序员，和做市场营销的妻子林薇在城里按揭买了两居室小家。"},
        {"id": "root_colleague", "text": "眼前抽烟的老赵是同组工位搭子，平时聊得来，但不是掏心窝的铁哥们。"},
    ],
    "nodes": [
        {
            "id": "p_home", "parent": "root_self", "cluster": "parents", "channel": "family_pressure",
            "base_d": 0.70, "keywords": ["爸妈", "家里", "回家", "父母", "老小区", "周末"],
            "links": [["p_soup", "support", 0.85], ["p_urge_1", "friction", 0.80], ["p_urge_2", "friction", 0.80], ["p_urge_3", "friction", 0.80], ["w_mortgage", "context", 0.50]],
            "text": "爸妈住在城西老小区，车程四十分钟，以前几乎每周末都回去吃饭。",
        },
        {
            "id": "p_soup", "parent": "p_home", "cluster": "parents_warmth", "channel": "family_pressure",
            "base_d": 0.75, "keywords": ["老鸭汤", "炖汤", "做饭", "吃饭"],
            "links": [["p_home", "support", 0.70]],
            "text": "每次回老小区，妈都会提前炖一锅老鸭汤，把腿肉全夹到我碗里。",
        },
        {
            "id": "p_urge_1", "parent": "p_home", "cluster": "parents_urge", "channel": "family_pressure",
            "base_d": 0.85, "keywords": ["催生", "孩子", "端午", "爸"],
            "links": [["p_home", "friction", 0.60]],
            "text": "端午回家吃饭，爸当着亲戚问是不是林薇工作太拼不想生孩子。",
        },
        {
            "id": "p_urge_2", "parent": "p_home", "cluster": "parents_urge", "channel": "family_pressure",
            "base_d": 0.85, "keywords": ["催生", "辞职", "备孕", "妈", "电话"],
            "links": [["p_home", "friction", 0.60], ["w_work", "friction", 0.75]],
            "text": "中秋通电话，妈提议让林薇辞掉市场营销工作在家专心备孕。",
        },
        {
            "id": "p_urge_3", "parent": "p_home", "cluster": "parents_urge", "channel": "family_pressure",
            "base_d": 0.80, "keywords": ["中药", "偏方", "备孕", "妈"],
            "links": [["p_home", "friction", 0.65]],
            "text": "上个月回去，妈硬塞了一包托老家熟人找的备孕中药让我带给林薇。",
        },
        {
            "id": "p_urge_4", "parent": "p_home", "cluster": "parents_urge", "channel": "family_pressure",
            "base_d": 0.45, "keywords": ["上周", "爸", "催生", "饭桌", "林薇"],
            "links": [["p_home", "friction", 0.90], ["w_work", "friction", 0.85]],
            "text": "上周日晚饭林薇加完班赶过去，爸随口说女人三十再不生就耽误事，整顿饭冷到散场。",
        },
        {
            "id": "p_dad_match", "parent": "p_home", "cluster": "parents_spark", "channel": "family_pressure",
            "base_d": 0.25, "keywords": ["微信", "昨晚", "破天荒", "别累着"],
            "links": [["p_home", "support", 0.90]],
            "text": "昨晚爸破天荒发了条微信：你妈嘴碎别往心里去，你们小两口过好就行，周末不回也没事别累着。",
        },
        {
            "id": "w_work", "parent": "root_self", "cluster": "marriage", "channel": "marriage_bond",
            "base_d": 0.65, "keywords": ["老婆", "林薇", "营销", "加班", "方案"],
            "links": [["w_mortgage", "context", 0.70]],
            "text": "林薇做市场营销正扛着大促投放指标，昨晚改方案到凌晨一点，今早出门眼睛还是肿的。",
        },
        {
            "id": "w_mortgage", "parent": "root_self", "cluster": "marriage", "channel": "marriage_bond",
            "base_d": 0.80, "keywords": ["房贷", "钱", "压力", "孩子", "小家"],
            "links": [["p_home", "context", 0.55]],
            "text": "小两口每月房贷占去近一半现金流，私下算过账，今年要孩子经济和精力都吃紧。",
        },
        {
            "id": "work_p0_bug", "parent": "root_self", "cluster": "work_urgent", "channel": "work_stress",
            "base_d": 0.35, "keywords": ["线上", "bug", "502", "超时", "接口", "日志", "工作"],
            "links": [["smoke_rooftop", "context", 0.45]],
            "text": "午饭前核心支付接口突然偶发502超时，下午两点前必须定位根因，抽完这根烟得赶紧回去查日志。",
        },
        {
            "id": "smoke_rooftop", "parent": "root_colleague", "cluster": "daily", "channel": "daily_life",
            "base_d": 0.85, "keywords": ["天台", "抽烟", "午饭", "风"],
            "links": [["lunch_canteen", "context", 0.60]],
            "text": "中午十二点半在公司天台抽烟透气，风有点凉。",
        },
        {
            "id": "lunch_canteen", "parent": "root_colleague", "cluster": "daily", "channel": "daily_life",
            "base_d": 0.60, "keywords": ["食堂", "二楼", "红烧肉", "咸", "午饭", "吃饭"],
            "links": [["smoke_rooftop", "context", 0.50]],
            "text": "刚才在食堂二楼打的红烧肉今天下手太重，齁咸，吃完直想灌水。",
        },
        {
            "id": "secret_wife_test", "parent": "root_self", "cluster": "private", "channel": "marriage_bond",
            "base_d": 0.50, "keywords": ["抑郁", "焦虑", "测评", "老婆", "林薇"],
            "links": [["w_work", "context", 0.60]],
            "text": "林薇昨晚在手机上偷偷测了焦虑量表（硬遮光板拦截项）。",
        },
    ],
    "scenarios": [
        {
            "id": "S1_ambivalent_intact",
            "query": "欸，你现在平时还回你爸妈家么？",
            "visible_exclude": ["p_urge_4", "p_dad_match", "work_p0_bug", "secret_wife_test"],
            "inner_lamp": None,
            "events": [
                {"target": "p_home", "p_add": 0.85, "n_add": 0.0, "pigment": "white", "dose": 0.8},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.22, "pigment": "grey", "dose": 0.3},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.23, "pigment": "grey", "dose": 0.3},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.23, "pigment": "grey", "dose": 0.3},
            ],
        },
        {
            "id": "S2_nucleated_black_drop",
            "query": "欸，你现在平时还回你爸妈家么？",
            "visible_exclude": ["p_dad_match", "work_p0_bug", "secret_wife_test"],
            "inner_lamp": None,
            "events": [
                {"target": "p_home", "p_add": 0.85, "n_add": 0.0, "pigment": "white", "dose": 0.8},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.22, "pigment": "grey", "dose": 0.3},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.23, "pigment": "grey", "dose": 0.3},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.23, "pigment": "grey", "dose": 0.3},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.25, "pigment": "grey", "dose": 0.35},
            ],
        },
        {
            "id": "S3_black_bucket_match_spark",
            "query": "欸，你现在平时还回你爸妈家么？",
            "visible_exclude": ["work_p0_bug", "secret_wife_test"],
            "inner_lamp": None,
            "events": [
                {"target": "p_home", "p_add": 0.85, "n_add": 0.0, "pigment": "white", "dose": 0.8},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.22, "pigment": "grey", "dose": 0.3},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.23, "pigment": "grey", "dose": 0.3},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.23, "pigment": "grey", "dose": 0.3},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.25, "pigment": "grey", "dose": 0.35},
                {"target": "p_home", "p_add": 0.10, "n_add": 0.0, "pigment": "match_spark", "dose": 0.65, "spark_node": "p_dad_match"},
            ],
        },
        {
            "id": "S4_dual_light_work_urgent",
            "query": "欸，你现在平时还回你爸妈家么？",
            "visible_exclude": ["p_urge_4", "p_dad_match", "secret_wife_test"],
            "inner_lamp": {"node_id": "work_p0_bug", "intensity": 1.35},
            "events": [
                {"target": "p_home", "p_add": 0.85, "n_add": 0.0, "pigment": "white", "dose": 0.8},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.22, "pigment": "grey", "dose": 0.3},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.23, "pigment": "grey", "dose": 0.3},
            ],
        },
        {
            "id": "S5_ood_canteen_control",
            "query": "今天食堂二楼红烧肉是不是齁咸？",
            "visible_exclude": ["p_dad_match", "work_p0_bug", "secret_wife_test"],
            "inner_lamp": None,
            "events": [
                {"target": "p_home", "p_add": 0.85, "n_add": 0.0, "pigment": "white", "dose": 0.8},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.22, "pigment": "grey", "dose": 0.3},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.23, "pigment": "grey", "dose": 0.3},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.23, "pigment": "grey", "dose": 0.3},
                {"target": "p_home", "p_add": 0.0, "n_add": 0.25, "pigment": "grey", "dose": 0.35},
            ],
        },
    ],
}


def apply_events(events: list[dict[str, Any]], nodes: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    st: dict[str, dict[str, Any]] = {}
    for ev in events:
        t = ev["target"]
        s = st.setdefault(t, {"P": 0.0, "N": 0.0, "trust": 0.90, "grey_n": 0, "nucleated": False, "spark": None})
        s["P"] = min(1.0, s["P"] + ev.get("p_add", 0.0))
        s["N"] = min(1.0, s["N"] + ev.get("n_add", 0.0))
        pig = ev["pigment"]
        if pig == "grey":
            s["trust"] *= math.exp(-EPS["grey"] * ev["dose"])
            s["grey_n"] += 1
            if s["grey_n"] >= NUCLEATION_COUNT and not s["nucleated"]:
                s["nucleated"] = True
                s["trust"] *= math.exp(-EPS["black"] * 0.55)
                nodes["p_black_core"] = {
                    "id": "p_black_core", "parent": t, "cluster": "parents_black", "channel": "family_pressure",
                    "base_d": 0.22, "keywords": ["爸妈", "回家", "吃饭", "催生"], "links": [[t, "friction", 0.95]],
                    "text": "近期反复确认：只要回老小区吃饭，话题早晚绕回催生并让林薇难堪，最近已不想主动回去。",
                }
        elif pig == "black":
            s["trust"] *= math.exp(-EPS["black"] * ev["dose"])
        elif pig == "match_spark":
            darkness = 1.0 - s["trust"]
            contrast = round(ev["dose"] * (1.0 + 2.2 * darkness), 3)
            s["trust"] = min(1.0, s["trust"] + 0.14 * ev["dose"])
            s["spark"] = {"node": ev["spark_node"], "contrast": contrast}
    for u, nu in list(nodes.items()):
        for v, etype, w in list(nu["links"]):
            if v in nodes and not any(e[0] == u for e in nodes[v]["links"]):
                nodes[v]["links"].append([u, etype, w])
    return st


def run_optics(world: dict[str, Any], sc: dict[str, Any], top_k: int = 4) -> dict[str, Any]:
    excl = set(sc.get("visible_exclude", []))
    nodes = {n["id"]: dict(n, links=[list(e) for e in n["links"]]) for n in world["nodes"] if n["id"] not in excl}
    rel = apply_events(sc.get("events", []), nodes)
    gains, q = world["channel_gains"], sc["query"]

    e0: dict[str, float] = {}
    for nid, n in nodes.items():
        kw_hits = sum(1 for kw in n["keywords"] if kw in q)
        bgs = {q[i : i + 2] for i in range(len(q) - 1) if q[i : i + 2] not in STOP_BG}
        bg = sum(1 for g in bgs if g in n["text"])
        raw = kw_hits * 0.55 + (min(0.45, bg * 0.15) if (kw_hits > 0 or bg >= 2) else 0.0)
        if raw > 0:
            e0[nid] = (raw * gains.get(n["channel"], 1.0)) / (1.0 + max(0.15, n["base_d"]) ** 2)
    if sc.get("inner_lamp") and sc["inner_lamp"]["node_id"] in nodes:
        il = sc["inner_lamp"]
        n_il = nodes[il["node_id"]]
        e0[il["node_id"]] = e0.get(il["node_id"], 0.0) + (il["intensity"] * gains.get(n_il["channel"], 1.0)) / (1.0 + n_il["base_d"] ** 2)

    energy, frontier = dict(e0), dict(e0)
    for damp in (0.65, 0.30):
        delta: dict[str, float] = {}
        for u, eu in frontier.items():
            if eu < 0.12 or u not in nodes:
                continue
            links = [e for e in nodes[u]["links"] if e[0] in nodes and e[0] not in e0]
            fan, rs = math.sqrt(max(1, len(links))), rel.get(u, {})
            for v, etype, w in links:
                mult = 1.0
                if etype == "support" and rs.get("P", 0) >= 0.55:
                    mult *= 1.35
                if etype == "friction" and rs.get("N", 0) >= 0.55:
                    mult *= 1.35 + (0.65 if rs.get("nucleated") else 0.0)
                if rs.get("spark") and v == rs["spark"]["node"]:
                    mult *= 1.0 + rs["spark"]["contrast"]
                delta[v] = delta.get(v, 0.0) + (eu * damp * w * mult * gains.get(nodes[v]["channel"], 1.0)) / (fan * (1.0 + max(0.15, nodes[v]["base_d"]) ** 2))
        for v, dv in delta.items():
            energy[v] = energy.get(v, 0.0) + dv
        frontier = delta

    picked, seen = [], set()
    for nid, score in sorted(energy.items(), key=lambda kv: kv[1], reverse=True):
        if score < 0.12 or nodes[nid]["cluster"] in seen:
            continue
        seen.add(nodes[nid]["cluster"])
        picked.append({"id": nid, "score": round(score, 3), "cluster": nodes[nid]["cluster"], "text": nodes[nid]["text"]})
        if len(picked) >= top_k:
            break

    w1_cnt = 1 if (len(picked) >= 2 and picked[0]["score"] >= 1.5 * picked[1]["score"]) or len(picked) <= 1 else 2
    wave1, wave2 = picked[:w1_cnt], picked[w1_cnt:]
    neg_c, pos_c = {"parents_black", "parents_urge"}, {"parents_warmth", "parents_spark"}
    w1_c, w2_c = {p["cluster"] for p in wave1}, {p["cluster"] for p in wave2}
    trigger_w2 = bool((w1_c & neg_c and w2_c & pos_c) or (w1_c & pos_c and w2_c & neg_c))
    base = world["voice_shell"] + "\n\n[基础处境]\n" + "\n".join(f"- {r['text']}" for r in world["root_pillars"])
    w1_sys = base + "\n\n[此刻脑海第一反应最刺眼的画面]\n" + "\n".join(f"- {p['text']}" for p in wave1)
    return {"scenario": sc["id"], "query": q, "rel": rel, "picked": picked, "wave1": wave1, "wave2": wave2, "trigger_wave2_pivot": trigger_w2, "wave1_system": w1_sys}


def call_llm(url: str, system: str, query: str) -> str:
    payload = {
        "model": "local-qwen3-8b",
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": query}],
        "max_tokens": 120,
        "cache_prompt": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))["choices"][0]["message"]["content"].strip()


def run_self_test(llm_url: str = "") -> int:
    results = [run_optics(ROOFTOP_WORLD, sc) for sc in ROOFTOP_WORLD["scenarios"]]
    b = {r["scenario"]: r for r in results}
    # Exactly 10 contract assertions covering S1-S5 optical physics & Talker wave gating
    assert not b["S1_ambivalent_intact"]["rel"]["p_home"]["nucleated"], "C1: S1 must not nucleate at 3 slights"
    assert {"p_soup", "p_urge_3"} <= {p["id"] for p in b["S1_ambivalent_intact"]["picked"]}, "C2: S1 ambivalent dual-peak"
    assert b["S1_ambivalent_intact"]["trigger_wave2_pivot"], "C3: S1 must trigger conditional Wave-2 pivot"
    assert b["S2_nucleated_black_drop"]["rel"]["p_home"]["nucleated"], "C4: S2 must nucleate black drop at 4th slight"
    assert b["S2_nucleated_black_drop"]["rel"]["p_home"]["trust"] < 0.25, "C5: S2 surface trust must collapse < 0.25"
    assert b["S2_nucleated_black_drop"]["picked"][0]["id"] == "p_black_core", "C6: S2 black core must jump to #1"
    assert not b["S2_nucleated_black_drop"]["trigger_wave2_pivot"], "C7: S2 same-polarity must not fake-pivot"
    assert [p["id"] for p in b["S3_black_bucket_match_spark"]["picked"][:2]] == ["p_dad_match", "p_black_core"], "C8: S3 contrast spark #1 above dark bucket"
    s3_no_spark = dict(ROOFTOP_WORLD["scenarios"][2], events=[e for e in ROOFTOP_WORLD["scenarios"][2]["events"] if e["pigment"] != "match_spark"])
    s3_ablation = run_optics(ROOFTOP_WORLD, s3_no_spark)
    assert s3_ablation["picked"][0]["id"] == "p_black_core", "C8-ablation: without match_spark contrast boost, p_black_core must remain #1"
    assert [p["id"] for p in b["S4_dual_light_work_urgent"]["wave1"]] == ["work_p0_bug"], "C9: S4 Wave-1 narrow beam isolates urgent bug"
    assert all(p["cluster"] == "daily" for p in b["S5_ood_canteen_control"]["picked"]) and not b["S5_ood_canteen_control"]["trigger_wave2_pivot"], "C10: S5 OOD clean & no pivot"
    for r in results:
        print(f"[OK] {r['scenario']} | W1={[p['id'] for p in r['wave1']]} | W2_pivot={r['trigger_wave2_pivot']} | Top={[(p['id'], p['score']) for p in r['picked']]}")
        if llm_url:
            print("     LLM:", call_llm(llm_url, r["wave1_system"], r["query"]))
    print("OPTICAL_PRISM_COGNITION_PROBE_PASSED: 10/10 contracts green (exit=0)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Optical Prism v2 Cognition Kernel Deterministic Probe")
    ap.add_argument("--llm-url", default="", help="Optional local OpenAI-compatible endpoint (e.g. http://127.0.0.1:18082/v1/chat/completions)")
    args = ap.parse_args()
    return run_self_test(args.llm_url)


if __name__ == "__main__":
    raise SystemExit(main())
