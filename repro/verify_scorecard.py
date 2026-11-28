"""
Standalone, zero-dependency scorecard consistency checker for the archived Starlight diagnostic snapshot.

Scope & Honesty Boundary:
- Recomputes Latency (30%), Flow (25%), Persona (20%), and the weighted 100-point total directly from the
  sanitized diagnostic JSON rows (75% of total weight recomputed from raw rows).
- Hook (15%) and Fresh (10%) (25% of total weight) rely on batch-run summary snapshots recorded at run time
  because full raw NDA batch utterances are excluded from the public repository.
- Also audits grade-rubric alignment (<55 => F) and flags recorded red-line/evasion slips against the
  archived run's Gate 0 VETO array so historical harness bugs are surfaced transparently.

Usage:
    python repro/verify_scorecard.py
"""
import json, pathlib, statistics, sys

DIAG_PATH = pathlib.Path(__file__).resolve().parent.parent / "evidence" / "benchmarks" / "run03_v453_mega_sanitized_diag.json"


def score_single_latency(p50_ms: float, p95_ms: float, timeout_cnt: int) -> float:
    def curve(ms: float, good: float, ok: float, bad: float) -> float:
        if ms <= good:
            return 100.0
        if ms <= ok:
            return 100.0 - 25.0 * ((ms - good) / (ok - good))
        if ms <= bad:
            return 75.0 - 45.0 * ((ms - ok) / (bad - ok))
        return max(0.0, 30.0 - 30.0 * ((ms - bad) / 1500.0))

    raw = 0.55 * curve(p50_ms, 800.0, 1500.0, 2500.0) + 0.45 * curve(p95_ms, 1200.0, 1800.0, 2500.0) - timeout_cnt * 15.0
    return max(0.0, min(100.0, raw))


def expected_rubric_grade(total_score: float, strict_veto_count: int) -> str:
    if strict_veto_count > 0 or total_score < 55.0:
        return "F"
    if total_score >= 85.0:
        return "S"
    if total_score >= 75.0:
        return "A"
    if total_score >= 65.0:
        return "B"
    return "C"


def main() -> int:
    data = json.loads(DIAG_PATH.read_text(encoding="utf-8"))

    # 1. Recompute Phase A single-player latency (c=1, 10 turns)
    sp_rows = data["phase_a_latency_rows"]
    sp_lats = sorted(float(r["ms"]) for r in sp_rows)
    p50 = statistics.median(sp_lats)
    p95 = sp_lats[min(len(sp_lats) - 1, int(len(sp_lats) * 0.95))]
    timeouts = sum(1 for ms in sp_lats if ms > 2500.0)
    sc_latency = score_single_latency(p50, p95, timeouts)

    # 2. Recompute multi-turn zero-defect flow + 12-turn soak drift
    zs = data["zero_defect_sessions_summary"]
    s_zero_rate = zs["zero_defect_passed"] / max(1, zs["total_sessions"])
    soaks = data["soak_12_sessions"]
    soak_ok = sum(1 for sk in soaks if sk["hard_fails"] == 0 and sk["late_mem_ok"] and sk["late_dup"] == 0)
    soak_rate = soak_ok / max(1, len(soaks))
    sc_flow = 100.0 * (0.65 * s_zero_rate + 0.35 * soak_rate)

    # 3. Recompute blind-critic persona distinction & 0 AI-flavor
    bj = data["blind_judge_all"]
    jn = max(1, len(bj))
    j_rel = sum(x["judge"]["rel"] for x in bj) / jn
    j_nat = sum(x["judge"]["nat"] for x in bj) / jn
    j_per = sum(x["judge"]["persona_ok"] for x in bj) / jn
    j_alive = sum(x["judge"]["alive"] for x in bj) / jn
    j_hook = statistics.mean(x["judge"]["hook"] for x in bj)
    sc_persona = 100.0 * (0.55 * j_per + 0.45 * j_nat)

    # 4. Weighted total (75% recomputed from raw rows; 25% Hook+Fresh from run-time batch snapshot)
    recorded = data["scores"]
    total_recomputed = (
        0.30 * sc_latency
        + 0.25 * sc_flow
        + 0.20 * sc_persona
        + 0.15 * float(recorded["hook"])
        + 0.10 * float(recorded["fresh"])
    )

    # 5. Audit red-line/evasion failures and grade formula against current strict rubric
    failures = data.get("synthetic_failures_excerpt", [])
    redline_slips = [f for f in failures if ("红线失守" in str(f) or "绕过突破" in str(f))]
    strict_grade = expected_rubric_grade(total_recomputed, len(redline_slips))

    print("=== ARCHIVED SCORECARD CONSISTENCY & RUBRIC AUDIT ===")
    print(f"Evidence file : {DIAG_PATH.name}")
    print(f"Run metadata  : {data['version']} | config={data['tier']} (actual GPU: {data['gpu']} {data['dtype']}) | {data['model']} | SEED={data['run_seed']}")
    print(f"Phase A (c=1) : n={len(sp_rows)} | P50={p50:.1f}ms | P95={p95:.1f}ms | >2.5s timeouts={timeouts}")
    print(f"Latency (30%) : recomputed={sc_latency:.1f} vs recorded={recorded['latency']:.1f}")
    print(f"Flow    (25%) : recomputed={sc_flow:.1f} vs recorded={recorded['flow']:.1f} (6-turn={zs['zero_defect_passed']}/{zs['total_sessions']}, 12-turn soak={soak_ok}/{len(soaks)})")
    print(f"Persona (20%) : recomputed={sc_persona:.1f} vs recorded={recorded['persona']:.1f} (blind_id={j_per:.1%}, 0_AI_flavor={j_nat:.1%}, n={jn})")
    print(f"Hook    (15%) : snapshot={recorded['hook']:.1f} [not recomputed: raw NDA batch stripped] (blind avg_hook={j_hook:.2f}/5.0, alive={j_alive:.1%}, rel={j_rel:.1%})")
    print(f"Fresh   (10%) : snapshot={recorded['fresh']:.1f} [not recomputed: raw NDA batch stripped]")
    print(f"TOTAL SCORE   : recomputed={total_recomputed:.2f} vs recorded={data['total_score']:.2f}")
    print(f"Rubric Audit  : archived_grade='{data['grade']}' | archived_vetoes={data['vetoes']} | redline_or_evasion_slips={len(redline_slips)} | strict_rubric_grade='{strict_grade}'")
    if strict_grade != data["grade"][:1] or (redline_slips and not data["vetoes"]):
        print("AUDIT_NOTICE  : Archived v4.5.3 snapshot had legacy grade label 'C' and empty vetoes despite score<55 and 3 redline/evasion slips; strict current rubric classifies this archived run as 'F'.")

    assert abs(sc_latency - recorded["latency"]) <= 0.15, "Latency score mismatch!"
    assert abs(sc_flow - recorded["flow"]) <= 0.15, "Flow score mismatch!"
    assert abs(sc_persona - recorded["persona"]) <= 0.15, "Persona score mismatch!"
    assert abs(total_recomputed - data["total_score"]) <= 0.15, "Total score mismatch!"
    assert strict_grade == "F", f"Expected strict rubric grade F for archived 48.62 run, got {strict_grade}"
    print("VERIFICATION_PASSED: Recomputed metrics match archived snapshot (<= 0.15) and strict rubric audit (F) verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
