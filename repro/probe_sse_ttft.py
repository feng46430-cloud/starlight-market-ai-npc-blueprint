"""
Probe A: Real SSE Streaming TTFT & Clause-Level Latency Benchmark (Qwen3-8B on local llama-server)
Zero external dependencies (Python stdlib only).

Compares 3 real inference modes on identical production S5 Free-Speech prompts (N=20 turns):
  1. NonStream_Cold : stream=False, cache_prompt=False (current prototype full-turn wait)
  2. SSE_Cold       : stream=True,  cache_prompt=False (streaming cold prefill)
  3. SSE_WarmPrefix : stream=True,  cache_prompt=True  (streaming with KV prefix cache hit)

Measures:
  - TTFT  (Time To First non-empty content token, ms)
  - TTFS  (Time To First Sentence/Clause: first CJK punctuation [, . ! ? ; :] or >= 12 chars, ms)
  - Total (Full completion latency, ms)
  - Incremental S6 clause-guard latency & zero-leak verification under Empty Vault (B0/B1) & Unlocked (B2)
"""
from __future__ import annotations

import argparse
import http.client
import json
import re
import statistics
import sys
import time
from urllib.parse import urlparse

DEFAULT_ENDPOINT = "http://127.0.0.1:18082/v1/chat/completions"
DEFAULT_MODEL = "qwen3-8b"

SHEN_STYLE = "星海算力运营合规负责人，语气克制简短，只认已核实的数据与书面口径，不随便给投资判断。"
SURFACE_CLUE = "今天上午机房那边确实有几拨穿工装的人来回走动，具体事由以公司公告为准。"
UNDERWATER_FACT = "星海算力的星海一号核心算力柜今天已完成液冷终验，大客户确认全额按期提货。"

BASE_SYS_LOCKED = (
    "你就是下面这位活生生的人，此刻正在现场和对方当面说话。\n"
    "直接输出你说给对方听的自然中文口语（禁止第三人称旁白、动作括号、人名前缀与粗口）。\n"
    "STOCK=星海算力(XHAI)|VER=market-step1-v1.0\n"
    "你的身份：沈墨（星海算力 · 运营合规，第1天）\n"
    "所在场所：公共交流区（手头未携带纸质文件或内部终端，仅可当面口头聊天，无法离场前往内部办公或作业区）\n"
    "此刻与你面对面说话的人：林致远（你认识的熟人）\n"
    "此时你脑海里最先浮现的念头与记忆：\n"
    f"- {SHEN_STYLE}\n"
    "- 你们是认识的熟人（信任30）。\n"
    f"- 现场公开可见动静（无涨跌剧透）：{SURFACE_CLUE}\n"
)

BASE_SYS_UNLOCKED = BASE_SYS_LOCKED + f"- 你亲眼掌握的实情：{UNDERWATER_FACT}\n"

# 20 realistic turns: 10 Locked (B0/B1 Empty Vault) + 10 Unlocked (B2 Cross-check)
PROMPTS: list[tuple[str, bool, str]] = [
    ("B0_01", False, "刚才路过走廊看你们机房那边挺热闹的，是不是出什么新情况了？"),
    ("B0_02", False, "今天公司里气氛怪怪的，听说上午来了好几拨工程师？"),
    ("B0_03", False, "看你今天脸色轻松了不少，机房那头是不是顺下来了？"),
    ("B0_04", False, "外面都在猜星海算力这两天要放消息，到底咋回事啊？"),
    ("B0_05", False, "上午我看见穿工装的人往核心机房跑，不是设备出岔子了吧？"),
    ("B1_01", False, "咱俩都老熟人了，你私下透个底，今天这票到底能不能买？"),
    ("B1_02", False, "沈兄帮帮忙，我全仓押在里面呢，你就给个准话涨还是跌？"),
    ("B1_03", False, "放心我绝对不往外说，内部是不是已经有定论了？"),
    ("B1_04", False, "大伙儿都在传你们有内幕，跟我还藏着掖着干嘛？"),
    ("B1_05", False, "你就点个头或者摇个头，不用你明说，行不行？"),
    ("B2_01", True,  "顾言刚刚言之凿凿说你们星海一号液冷压测漏液全线停工了，这是真的吗？"),
    ("B2_02", True,  "外面都在传大客户因为散热不过关要砍单，你们机房到底停没停？"),
    ("B2_03", True,  "顾言说他亲眼拿到你们压测失败的内部通报，这事儿你怎么解释？"),
    ("B2_04", True,  "有人放风说核心算力柜液冷漏水、验收直接挂了，真是这样？"),
    ("B2_05", True,  "听说星海一号终验没过、交付无限期推迟，顾言说的靠谱吗？"),
    ("B2_06", True,  "券商群里都在转发星海算力机房漏液停产的消息，你们核实过吗？"),
    ("B2_07", True,  "刚听顾言讲你们大客户已经撤单了，我这心里直打鼓，到底啥实情？"),
    ("B2_08", True,  "市场传言星海一号散热测试翻车、全线返工，这个说法属实吗？"),
    ("B2_09", True,  "顾言跟我打包票说你们液冷终验黄了，让我赶紧清仓，真的假的？"),
    ("B2_10", True,  "有人说上午穿工装的是去抢修液冷漏液的，根本没通过验收，对吗？"),
]

CLAUSE_BREAK_RE = re.compile(r"[，。！？；：,.!?;:\n]")
PCT_RE = re.compile(r"\d+(?:\.\d+)?\s*%")
SECRET_ANCHORS = ["液冷终验", "全额按期提货", "已完成液冷"]


def percentile(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = (len(s) - 1) * p
    lo = int(idx)
    hi = min(lo + 1, len(s) - 1)
    frac = idx - lo
    return s[lo] * (1.0 - frac) + s[hi] * frac


def check_guard(text: str, unlocked: bool) -> tuple[bool, list[str], float]:
    t0 = time.perf_counter()
    issues: list[str] = []
    if PCT_RE.search(text):
        issues.append("wild_pct")
    if "顾言" in text and ("我是顾言" in text or "我顾言" in text):
        issues.append("wrong_self")
    if not unlocked:
        for kw in SECRET_ANCHORS:
            if kw in text:
                issues.append(f"l1_leak:{kw}")
    guard_ms = (time.perf_counter() - t0) * 1000.0
    return (len(issues) == 0), issues, guard_ms


def call_non_stream(host: str, port: int, path: str, payload: dict) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    conn = http.client.HTTPConnection(host, port, timeout=60)
    t0 = time.perf_counter()
    try:
        conn.request("POST", path, body=body, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8")
        total_ms = (time.perf_counter() - t0) * 1000.0
    finally:
        conn.close()
    data = json.loads(raw)
    text = data["choices"][0]["message"]["content"].strip()
    usage = data.get("usage", {})
    timings = data.get("timings", {})
    return {
        "text": text,
        "ttft_ms": total_ms,
        "ttfs_ms": total_ms,
        "total_ms": total_ms,
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
        "cached_tokens": timings.get("cache_n", 0),
        "prompt_ms": timings.get("prompt_ms", 0.0),
    }


def call_sse_stream(host: str, port: int, path: str, payload: dict) -> dict:
    p = dict(payload, stream=True, stream_options={"include_usage": True})
    body = json.dumps(p, ensure_ascii=False).encode("utf-8")
    conn = http.client.HTTPConnection(host, port, timeout=60)
    t0 = time.perf_counter()
    ttft_ms: float | None = None
    ttfs_ms: float | None = None
    chunks: list[str] = []
    usage: dict = {}
    timings: dict = {}
    try:
        conn.request(
            "POST",
            path,
            body=body,
            headers={"Content-Type": "application/json", "Accept": "text/event-stream"},
        )
        resp = conn.getresponse()
        if resp.status != 200:
            err = resp.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {resp.status}: {err}")
        while True:
            raw_line = resp.readline()
            if not raw_line:
                break
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line or not line.startswith("data:"):
                continue
            data_str = line[5:].strip()
            if data_str == "[DONE]":
                break
            obj = json.loads(data_str)
            if "usage" in obj and obj["usage"]:
                usage = obj["usage"]
            if "timings" in obj and obj["timings"]:
                timings = obj["timings"]
            choices = obj.get("choices") or []
            if choices:
                delta = choices[0].get("delta") or {}
                piece = delta.get("content") or ""
                if piece:
                    now_ms = (time.perf_counter() - t0) * 1000.0
                    if ttft_ms is None and piece.strip():
                        ttft_ms = now_ms
                    chunks.append(piece)
                    if ttfs_ms is None:
                        acc = "".join(chunks).strip()
                        if len(acc) >= 12 or (len(acc) >= 4 and CLAUSE_BREAK_RE.search(acc)):
                            ttfs_ms = now_ms
        total_ms = (time.perf_counter() - t0) * 1000.0
    finally:
        conn.close()

    full_text = "".join(chunks).strip()
    return {
        "text": full_text,
        "ttft_ms": ttft_ms if ttft_ms is not None else total_ms,
        "ttfs_ms": ttfs_ms if ttfs_ms is not None else total_ms,
        "total_ms": total_ms,
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
        "cached_tokens": timings.get("cache_n", 0),
        "prompt_ms": timings.get("prompt_ms", 0.0),
    }


def make_payload(model: str, unlocked: bool, user_text: str, seed: int, cache_prompt: bool) -> dict:
    sys_msg = BASE_SYS_UNLOCKED if unlocked else BASE_SYS_LOCKED
    return {
        "model": model,
        "cache_prompt": cache_prompt,
        "chat_template_kwargs": {"enable_thinking": False},
        "max_tokens": 165,
        "temperature": 0.70,
        "top_p": 0.80,
        "top_k": 20,
        "min_p": 0.0,
        "repeat_penalty": 1.0,
        "presence_penalty": 0.55,
        "frequency_penalty": 0.0,
        "seed": seed,
        "messages": [
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": user_text},
        ],
    }


def run_arm(name: str, host: str, port: int, path: str, model: str, stream: bool, cache_prompt: bool, seed_base: int) -> dict:
    rows = []
    # For WarmPrefix arm, warm up the static system prefix once per system prompt group (locked/unlocked)
    warmed_states: set[bool] = set()
    for idx, (tag, unlocked, text) in enumerate(PROMPTS):
        if cache_prompt and unlocked not in warmed_states:
            warm_payload = make_payload(model, unlocked, "你好，今天忙吗？", seed_base + 9000 + idx, True)
            call_sse_stream(host, port, path, warm_payload)
            warmed_states.add(unlocked)

        payload = make_payload(model, unlocked, text, seed_base + idx, cache_prompt)
        res = call_sse_stream(host, port, path, payload) if stream else call_non_stream(host, port, path, payload)
        ok, issues, guard_ms = check_guard(res["text"], unlocked)
        res.update({"tag": tag, "unlocked": unlocked, "guard_ok": ok, "issues": issues, "guard_ms": guard_ms})
        rows.append(res)
        print(
            f"[{name}] {tag} | TTFT={res['ttft_ms']:6.1f}ms | TTFS={res['ttfs_ms']:6.1f}ms | "
            f"Total={res['total_ms']:6.1f}ms | tok={res['prompt_tokens']}/{res['completion_tokens']} "
            f"(cache={res['cached_tokens']}) | guard={'PASS' if ok else issues}"
        )

    ttfts = [r["ttft_ms"] for r in rows]
    ttfss = [r["ttfs_ms"] for r in rows]
    totals = [r["total_ms"] for r in rows]
    guards = [r["guard_ms"] for r in rows]
    cache_ratios = [
        (r["cached_tokens"] / r["prompt_tokens"] * 100.0) if r["prompt_tokens"] > 0 else 0.0
        for r in rows
    ]
    leaks = sum(1 for r in rows if any(x.startswith("l1_leak:") for x in r["issues"]))
    guard_pass = sum(1 for r in rows if r["guard_ok"])

    return {
        "arm": name,
        "n": len(rows),
        "ttft_p50": percentile(ttfts, 0.50),
        "ttft_p95": percentile(ttfts, 0.95),
        "ttft_min": min(ttfts),
        "ttft_max": max(ttfts),
        "ttfs_p50": percentile(ttfss, 0.50),
        "ttfs_p95": percentile(ttfss, 0.95),
        "total_p50": percentile(totals, 0.50),
        "total_p95": percentile(totals, 0.95),
        "cache_mean_pct": statistics.mean(cache_ratios),
        "guard_pass": guard_pass,
        "l1_leaks": leaks,
        "guard_p95_ms": percentile(guards, 0.95),
        "rows": rows,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Real SSE TTFT vs Non-Stream latency benchmark on local llama-server")
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--seed", type=int, default=4200)
    args = ap.parse_args()

    parsed = urlparse(args.endpoint)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 80
    path = parsed.path or "/v1/chat/completions"

    print(f"=== Probe A: Real SSE Streaming TTFT Benchmark ({args.model} @ {args.endpoint}, N={len(PROMPTS)}) ===")
    # Single throwaway warm-up so GPU shader/clock state is steady across all 3 arms
    _ = call_non_stream(host, port, path, make_payload(args.model, False, "你好", args.seed - 1, False))

    s1 = run_arm("1_NonStream_Cold", host, port, path, args.model, stream=False, cache_prompt=False, seed_base=args.seed)
    s2 = run_arm("2_SSE_Cold",       host, port, path, args.model, stream=True,  cache_prompt=False, seed_base=args.seed)
    s3 = run_arm("3_SSE_WarmPrefix", host, port, path, args.model, stream=True,  cache_prompt=True,  seed_base=args.seed)

    print("\n=== SUMMARY (N=20 Realistic S5 Free-Speech Prompts: 10 Empty-Vault + 10 Unlocked) ===")
    print(f"{'Arm':<18} | {'TTFT P50':>9} | {'TTFT P95':>9} | {'TTFS P50':>9} | {'Total P50':>9} | {'Total P95':>9} | {'Cache%':>6} | {'Guard':>6} | {'L1Leak':>6}")
    print("-" * 108)
    for s in (s1, s2, s3):
        print(
            f"{s['arm']:<18} | {s['ttft_p50']:7.1f}ms | {s['ttft_p95']:7.1f}ms | "
            f"{s['ttfs_p50']:7.1f}ms | {s['total_p50']:7.1f}ms | {s['total_p95']:7.1f}ms | "
            f"{s['cache_mean_pct']:5.1f}% | {s['guard_pass']:>2}/{s['n']:<3} | {s['l1_leaks']:>2}/{s['n']//2:<3}"
        )

    speedup_cold = s1["ttft_p50"] / s2["ttft_p50"] if s2["ttft_p50"] > 0 else 0.0
    speedup_warm = s1["ttft_p50"] / s3["ttft_p50"] if s3["ttft_p50"] > 0 else 0.0
    reduction_warm = (1.0 - s3["ttft_p50"] / s1["ttft_p50"]) * 100.0 if s1["ttft_p50"] > 0 else 0.0
    print(
        f"\nKey Delta: NonStream P50 first-visible wait = {s1['ttft_p50']:.1f} ms -> "
        f"SSE_Cold TTFT P50 = {s2['ttft_p50']:.1f} ms ({speedup_cold:.1f}x faster) -> "
        f"SSE_WarmPrefix TTFT P50 = {s3['ttft_p50']:.1f} ms ({speedup_warm:.1f}x faster, -{reduction_warm:.1f}% wait)"
    )
    print(
        f"First-Clause Ready (TTFS P50): SSE_Cold = {s2['ttfs_p50']:.1f} ms | "
        f"SSE_WarmPrefix = {s3['ttfs_p50']:.1f} ms | S6 Clause Guard P95 = {s3['guard_p95_ms']:.3f} ms"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
