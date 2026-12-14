"""Qualify: schema-validated extraction with retry (transient errors) and repair (malformed output)."""
import json, re, time
from .schema import Extraction
from .rules_llm import RulesLLM


def extract_json(raw: str) -> str:
    raw = re.sub(r"```(?:json)?", "", raw)
    a, b = raw.find("{"), raw.rfind("}")
    if a == -1 or b == -1:
        raise ValueError("no JSON object found")
    return raw[a:b + 1]


def qualify(llm, text: str, cfg, db, lead_id: str):
    meta = {"raw": "", "in_tokens": 0, "out_tokens": 0, "attempts": 0, "failed": False}
    hint, last_err = None, None
    for attempt in range(cfg.llm_max_attempts):
        meta["attempts"] = attempt + 1
        try:
            raw, tin, tout = llm.extract(text, repair_hint=hint)
        except (TimeoutError, ConnectionError, OSError) as e:      # transient: back off and retry
            last_err = e
            time.sleep(cfg.backoff_s * 2 ** attempt)
            continue
        meta["raw"] = raw
        meta["in_tokens"] += tin
        meta["out_tokens"] += tout
        try:
            return Extraction.model_validate(json.loads(extract_json(raw))), meta
        except ValueError as e:                                      # malformed/invalid: ask model to repair
            last_err = e
            hint = f"Your previous output was invalid ({str(e)[:200]}). Return ONLY one JSON object that matches the schema."
    # Exhausted: record, fall back to the deterministic extractor, force human review downstream.
    db.enqueue_error("llm_extract", {"lead_id": lead_id}, last_err)
    raw, _, _ = RulesLLM("v2").extract(text)
    meta.update(failed=True, raw=f"[FALLBACK rules-v2] {raw}")
    return Extraction.model_validate(json.loads(raw)), meta
