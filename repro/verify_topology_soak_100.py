#!/usr/bin/env python3
"""
Zero-dependency reproducible verifier for N=100-turn bounded world-topology soak:
Compares naive star-hub + hard-cap rejection against bounded fan-out (<=4) +
dynamic child promotion + cold-node LRU eviction + exact-edge 1-Hop retrieval
(mirroring MarketTopologyStore.cs & MarketTopologyQueryHelper.cs invariants).
"""
from dataclasses import dataclass, field
import sys

MAX_BUCKET = 24
MAX_DIRECT_CHILDREN = 4
MAX_LINKS = 4
MAX_SUMMARIES_INJECT = 3


@dataclass
class Node:
    id: str
    bucket: str
    owner: str
    sub_cluster: str
    parent_id: str
    text: str
    turn: int
    locked: bool = False
    hit_count: int = 1
    last_hit: int = 1
    links_to: list = field(default_factory=list)
    origin_links: list = field(default_factory=list)


def trim_links(node: Node, cap: int) -> None:
    while len(node.links_to) > cap:
        node.links_to.pop(0)
    while len(node.origin_links) > cap:
        node.origin_links.pop(0)


def run_soak(bounded_mode: bool) -> dict:
    nodes = [
        Node("floor_world_stock", "ItemPlace", "stock_xhai", "", "", "星海算力公开基本盘", 1, locked=True),
        Node("floor_npc_gu_yan", "CharacterProfile", "gu_yan", "", "", "顾言公开档案", 1, locked=True),
        Node("floor_npc_shen_mo", "CharacterProfile", "shen_mo", "", "", "沈墨公开档案", 1, locked=True),
        Node("hub_0", "EventPlot", "gu_yan", "", "", "星海液冷主线异常核查线索", 1),
    ]
    summaries = []
    clusters = ["散热模组", "上游晶圆", "大宗减持", "机构调研", "机房验收"]

    late_attempts = late_accepted = 0
    max_children = max_links = max_prompt_chars = cross_cascade = promoted_hubs = 0

    for t in range(2, 101):
        cluster = clusters[t % len(clusters)]
        tag = f"E{t:03d}"
        text = f"{tag}:{cluster}分支供应链与回款核查偏移记录"
        if t >= 30:
            late_attempts += 1

        bucket_nodes = [n for n in nodes if n.bucket == "EventPlot" and not n.locked]
        if len(bucket_nodes) >= MAX_BUCKET:
            if not bounded_mode:
                continue
            victim = min(bucket_nodes, key=lambda n: (n.hit_count, n.last_hit, n.turn))
            nodes.remove(victim)
            for n in nodes:
                n.links_to = [x for x in n.links_to if x != victim.id]
                if n.parent_id == victim.id:
                    n.parent_id = ""

        inc = Node(
            id=f"topo_{t}",
            bucket="EventPlot",
            owner="gu_yan",
            sub_cluster=cluster,
            parent_id="hub_0",
            text=text,
            turn=t,
            hit_count=2 if t % 2 == 0 else 1,
            last_hit=t,
            links_to=["gu_yan", "hub_0"],
            origin_links=["hub_0"],
        )
        nodes.append(inc)
        if t >= 30:
            late_accepted += 1

        if bounded_mode:
            trim_links(inc, MAX_LINKS)
            # Route to existing independent secondary hub in the same SubCluster if space remains
            for hub in reversed(nodes):
                if hub is not inc and not hub.locked and not hub.parent_id and hub.bucket == inc.bucket and hub.sub_cluster == inc.sub_cluster:
                    if sum(1 for x in nodes if x.parent_id == hub.id) < MAX_DIRECT_CHILDREN:
                        inc.parent_id = hub.id
                        if hub.id not in inc.links_to:
                            inc.links_to.append(hub.id)
                        trim_links(inc, MAX_LINKS)
                        break

            # Dynamic child promotion when parent exceeds MAX_DIRECT_CHILDREN
            pid = inc.parent_id
            while pid and sum(1 for x in nodes if x.parent_id == pid) > MAX_DIRECT_CHILDREN:
                kids = [x for x in nodes if x.parent_id == pid]
                cand = max(kids, key=lambda x: (x.hit_count, x.last_hit, x.id != inc.id))
                if pid not in cand.origin_links:
                    cand.origin_links.append(pid)
                cand.parent_id = ""
                trim_links(cand, MAX_LINKS)
                parent_node = next((x for x in nodes if x.id == pid), None)
                if parent_node is not None:
                    if cand.id not in parent_node.links_to:
                        parent_node.links_to.append(cand.id)
                    trim_links(parent_node, MAX_LINKS)

        if t % 4 == 0:
            summaries.append(f"D{((t-1)//34)+1}T{t}:{cluster}更新({tag})")

        # Measure fan-out, links, secondary hubs, and 1-Hop retrieval locality
        child_map = {}
        cur_ind_hubs = 0
        for n in nodes:
            if n.parent_id:
                child_map[n.parent_id] = child_map.get(n.parent_id, 0) + 1
            elif not n.locked and n.bucket == "EventPlot" and n.id != "hub_0" and "hub_0" in n.origin_links:
                cur_ind_hubs += 1
            max_links = max(max_links, len(n.links_to))
        if child_map:
            max_children = max(max_children, max(child_map.values()))
        promoted_hubs = max(promoted_hubs, cur_ind_hubs)

        # 1-Hop retrieval for tag
        seeds = [n for n in nodes if tag in n.text][:1]
        seed_ids = {s.id for s in seeds}
        targets = set()
        for s in seeds:
            targets.update(s.links_to)
            targets.update(s.origin_links)
            if s.parent_id:
                targets.add(s.parent_id)
        if bounded_mode:
            cands = [n for n in nodes if n.id not in seed_ids and (n.id in targets or n.parent_id in seed_ids)]
            cands.sort(key=lambda n: (n.last_hit, n.hit_count), reverse=True)
        else:
            cands = [n for n in nodes if n.id not in seed_ids and (n.id in targets or n.owner in targets)]
        hits = seeds + cands[: max(0, 3 - len(seeds))]
        if any(h.id == "floor_npc_gu_yan" for h in hits):
            cross_cascade += 1

        prompt_chars = sum(len(h.text) for h in hits) + sum(len(s) for s in summaries[-MAX_SUMMARIES_INJECT:])
        max_prompt_chars = max(max_prompt_chars, prompt_chars)

    return {
        "late_accepted": late_accepted,
        "late_attempts": late_attempts,
        "late_recall_e100": any("E100" in n.text for n in nodes),
        "floor_intact": sum(1 for n in nodes if n.locked),
        "max_children": max_children,
        "max_links": max_links,
        "promoted_hubs": promoted_hubs,
        "cross_cascade": cross_cascade,
        "max_prompt_chars": max_prompt_chars,
    }


def main() -> int:
    before = run_soak(bounded_mode=False)
    after = run_soak(bounded_mode=True)
    print(f"NAIVE_BEFORE:   {before}")
    print(f"BOUNDED_AFTER:  {after}")

    # Controlled-Red sanity: naive mode MUST fail late ingest & fan-out cap
    assert before["late_accepted"] == 0, "Expected naive hard-cap to freeze after bucket fill"
    assert before["max_children"] > MAX_DIRECT_CHILDREN, "Expected naive star-hub fan-out overflow"

    # Controlled-Green invariants
    assert after["floor_intact"] == 3
    assert after["late_accepted"] == after["late_attempts"] == 71
    assert after["late_recall_e100"] is True
    assert after["max_children"] <= MAX_DIRECT_CHILDREN
    assert after["max_links"] <= MAX_LINKS
    assert after["promoted_hubs"] > 0
    assert after["cross_cascade"] == 0
    assert after["max_prompt_chars"] <= 600
    print("TOPOLOGY_SOAK_100_VERIFIER_PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
