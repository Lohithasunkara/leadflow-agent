"""Scoring and routing are CODE. The LLM only supplies extracted facts (plus an advisory cross-check)."""
from dataclasses import dataclass, field


@dataclass
class ScoreResult:
    points: dict
    total: int
    tier: str
    confidence: float
    reason: str
    missing: list = field(default_factory=list)
    flags: list = field(default_factory=list)


def compute_score(ex, contact_kind, has_company, cfg) -> ScoreResult:
    p = {}
    need = {"specific": 25, "vague": 10, "none": 0}[ex.need_specificity]
    if ex.need_category == "out_of_scope":
        need = 0
    elif ex.need_category == "unknown":
        need = min(need, 10)
    p["need"] = need
    p["budget"] = 0 if ex.budget_inr is None else (25 if ex.budget_inr >= cfg.min_budget_inr else 8)
    d = ex.timeline_days
    p["timeline"] = 4 if (d is None and ex.urgency == "flexible") else 0 if d is None else \
        20 if d <= 30 else 12 if d <= 90 else 6
    p["decision_maker"] = {"yes": 15, "unknown": 5, "no": 3}[ex.decision_maker]
    p["contact"] = {"email_or_phone": 10, "ig_only": 6, "none": 0}[contact_kind]
    p["fit"] = 5 if (ex.company or ex.location or has_company) else 0
    total = sum(p.values())
    tier = "hot" if total >= cfg.hot_threshold else "warm" if total >= cfg.warm_threshold else "cold"
    flags, decisive = [], False
    if ex.intent in ("student_or_job", "spam") or ex.need_category == "out_of_scope":
        tier, decisive = "cold", True
        flags.append(f"capped_cold:{ex.intent if ex.intent != 'purchase' else ex.need_category}")
    elif ex.intent == "exploring" and tier == "hot":
        tier = "warm"
        flags.append("capped_warm:exploring")
    nearest = min(abs(total - cfg.hot_threshold), abs(total - cfg.warm_threshold))
    conf = 0.6 + min(nearest, 20) / 50
    missing = [n for n, miss in (("need", ex.need_specificity == "none"), ("budget", ex.budget_inr is None),
                                 ("timeline", d is None and ex.urgency in ("none", "flexible"))) if miss]
    conf -= 0.05 * len(missing)
    if ex.intent == "unclear":
        conf -= 0.35
    if decisive:
        conf = max(conf, 0.85)
    if ex.llm_score is not None:
        conf += 0.05 if ex.llm_score == tier else -0.2
        if ex.llm_score != tier:
            flags.append(f"llm_disagrees:{ex.llm_score}")
    if ex.llm_confidence is not None:
        conf = 0.7 * conf + 0.3 * ex.llm_confidence
    conf = round(max(0.05, min(0.99, conf)), 2)
    parts = [f"{k}+{v}" for k, v in p.items() if v]
    reason = f"{tier.upper()} {total}/100 [{', '.join(parts) or 'no signals'}]"
    if missing:
        reason += f"; missing: {', '.join(missing)}"
    if flags:
        reason += f"; flags: {', '.join(flags)}"
    return ScoreResult(p, total, tier, conf, reason, missing, flags)


def decide_route(res, ex, sens, injected, llm_failed, contactable, cfg):
    """Returns (route, reason_code). Order matters: safety first, then hot-recall protection, then score."""
    if sens and sens != "opt_out":
        return "human_review", f"sensitive:{sens}"
    if injected or ex.injection_suspected:
        return "human_review", "prompt_injection_suspected"
    if llm_failed:
        return "human_review", "extraction_failed"
    if not contactable:
        return "human_review", "no_contact_channel"
    if res.tier == "warm" and res.total >= cfg.guard_band:
        return "human_review", "hot_guard_band"            # near-hot: never let automation under-serve it
    if res.tier != "hot" and ex.llm_score == "hot":
        return "human_review", "hot_guard_llm_disagreement"
    if res.confidence < cfg.low_confidence:
        return "human_review", "low_confidence"
    if res.tier == "hot":
        return "book_meeting", "hot"
    if res.tier == "warm":
        return "warm_followup", "warm"
    return ("nurture", "cold_nurture") if ex.intent in ("purchase", "exploring") else ("park", "cold_park")
