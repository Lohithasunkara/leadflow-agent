"""Orchestration: capture -> dedupe/idempotency -> qualify -> store -> score -> route -> act / hand over."""
import json, sqlite3, uuid
from datetime import timedelta, datetime
from . import actions
from .guardrails import SENSITIVE_INTENTS, detect_sensitive, has_injection, is_opt_out, redact_injection
from .normalize import identity_keys, idem_key, normalize
from .qualify import qualify
from .score import compute_score, decide_route
from .statemachine import transition

ROUTE_TEMPLATE = {"book_meeting": "hot_booking", "warm_followup": "warm_followup", "nurture": "cold_nurture"}
DOWNGRADE = {"hot": "warm", "warm": "cold", "cold": "cold"}
RANK = {"park": 0, "nurture": 1, "warm_followup": 2, "book_meeting": 3}   # only escalations may trigger a new message


def _resolve_lead(db, ln):
    keys = identity_keys(ln)
    lead_id = None
    for kind, val in keys:
        r = db.one("SELECT lead_id FROM identities WHERE kind=? AND value=?", (kind, val))
        if r:
            lead_id = r["lead_id"]
            break
    if lead_id:
        db.write("UPDATE leads SET name=COALESCE(name,?), email=COALESCE(email,?), phone=COALESCE(phone,?),"
                 " ig_handle=COALESCE(ig_handle,?), company=COALESCE(company,?), updated_at=? WHERE id=?",
                 (ln["name"], ln["email"] or (ln["text_emails"] or [None])[0], ln["phone"] or (ln["text_phones"] or [None])[0],
                  ln["ig_handle"], ln["company"], db.now(), lead_id))
    else:
        lead_id = uuid.uuid4().hex[:12]
        db.write("INSERT INTO leads(id,source,name,email,phone,ig_handle,company,status,status_at,owner,created_at,updated_at)"
                 " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                 (lead_id, ln["source"], ln["name"], ln["email"] or (ln["text_emails"] or [None])[0],
                  ln["phone"] or (ln["text_phones"] or [None])[0], ln["ig_handle"], ln["company"], "NEW", db.now(),
                  "agent", db.now(), db.now()))
        db.hist(lead_id, "created", {"source": ln["source"]})
    for kind, val in keys:
        db.write("INSERT OR IGNORE INTO identities VALUES(?,?,?)", (kind, val, lead_id))
    return lead_id


def process_event(db, payload, llm, cfg, channel):
    """Entry point for one webhook delivery. Safe to call repeatedly with the same payload."""
    try:
        ln = normalize(payload)
    except Exception as e:  # invalid payloads never crash the worker
        db.enqueue_error("normalize", payload, e)
        return {"outcome": "rejected_invalid_payload"}
    key = idem_key(ln)
    try:
        with db.tx():
            ev = db.one("SELECT lead_id, state FROM events WHERE idem_key=?", (key,))
            if ev and ev["state"] == "done":
                return {"outcome": "duplicate_event", "lead_id": ev["lead_id"]}
            if ev:  # earlier attempt crashed mid-way: resume instead of duplicating
                lead_id = ev["lead_id"]
            else:
                lead_id = _resolve_lead(db, ln)
                db.write("INSERT INTO events VALUES(?,?,?,?)", (key, lead_id, "processing", db.now()))
                db.write("INSERT INTO inbound(lead_id,ts,source,text) VALUES(?,?,?,?)",
                         (lead_id, db.now(), ln["source"], ln["message"]))
                db.hist(lead_id, "inbound", {"source": ln["source"], "type": ln["source_type"]})
        out = _run_workflow(db, lead_id, ln, llm, cfg, channel)
        db.write("UPDATE events SET state='done' WHERE idem_key=?", (key,))
        return out
    except sqlite3.Error as e:
        db.enqueue_error("crm_write", payload, e)
        return {"outcome": "error_queued"}


def _contact_kind(lead):
    return "email_or_phone" if (lead["email"] or lead["phone"]) else "ig_only" if lead["ig_handle"] else "none"


def _run_workflow(db, lead_id, ln, llm, cfg, channel):
    lead = db.one("SELECT * FROM leads WHERE id=?", (lead_id,))
    prev_status, prev_action = lead["status"], lead["last_action"]
    out = {"lead_id": lead_id, "in_tokens": 0, "out_tokens": 0, "llm_attempts": 0}
    if prev_status == "OPTED_OUT":
        db.hist(lead_id, "inbound_ignored", "lead is opted out")
        return {**out, "outcome": "suppressed_opted_out", "route": "suppressed"}
    if is_opt_out(ln["message"]):  # keyword path: no model call at all for opt-outs
        transition(db, lead_id, "OPTED_OUT", "opt-out phrase")
        db.write("UPDATE leads SET score='cold', confidence=1.0, reason='Opted out', last_action='suppressed' WHERE id=?", (lead_id,))
        db.audit(lead_id, ln["message"], "", {"route": "suppressed"}, "opted_out", "n/a", "n/a")
        return {**out, "outcome": "opted_out", "route": "suppressed", "score": "cold"}
    if prev_status == "HANDED_OVER":
        db.hist(lead_id, "inbound_while_handed_over", {"text": ln["message"][:200]})
        return {**out, "outcome": "appended_to_handover", "route": "human_review"}

    transition(db, lead_id, "QUALIFYING", "inbound received")
    texts = [r["text"] for r in db.q("SELECT text FROM inbound WHERE lead_id=? ORDER BY id", (lead_id,))]
    text_all = "\n---\n".join(texts)[-3000:]
    injected = has_injection(text_all)
    ex, meta = qualify(llm, redact_injection(text_all), cfg, db, lead_id)   # model sees redacted, delimited text
    out.update(in_tokens=meta["in_tokens"], out_tokens=meta["out_tokens"], llm_attempts=meta["attempts"])

    lead = db.one("SELECT * FROM leads WHERE id=?", (lead_id,))
    sens = detect_sensitive(text_all) or (ex.intent if ex.intent in SENSITIVE_INTENTS else None)
    res = compute_score(ex, _contact_kind(lead), bool(lead["company"]), cfg)
    route, rcode = decide_route(res, ex, sens, injected, meta["failed"], _contact_kind(lead) != "none", cfg)
    db.write("UPDATE leads SET extracted=?, score=?, reason=?, confidence=?, signals=?, updated_at=? WHERE id=?",
             (ex.model_dump_json(), res.tier, res.reason, res.confidence, json.dumps({"points": res.points, "route_code": rcode}),
              db.now(), lead_id))
    out.update(score=res.tier, confidence=res.confidence, reason=res.reason)

    def finish(action, status_note=""):
        db.audit(lead_id, text_all, meta["raw"], {"score": res.tier, "confidence": res.confidence, "route": route, "code": rcode},
                 action, llm.name, llm.prompt_version)
        row = db.one("SELECT status FROM leads WHERE id=?", (lead_id,))
        out.update(route=route, route_code=rcode, status=row["status"], outcome=action)
        return out

    if sens == "opt_out":  # model-detected opt-out
        transition(db, lead_id, "OPTED_OUT", "model-detected opt-out")
        db.write("UPDATE leads SET last_action='suppressed' WHERE id=?", (lead_id,))
        route = "suppressed"
        return finish("opted_out")

    # Clarify (1-2 questions) only for non-hot leads that are low-confidence; hot-ish leads never wait.
    if rcode == "low_confidence" and res.tier != "hot" and not lead["clarified"]:
        st = actions.send_message(db, lead_id, "clarify", ex, cfg, channel, res.missing)
        if st == "sent":
            transition(db, lead_id, "AWAITING_INFO", "clarifying question sent")
            db.write("UPDATE leads SET clarified=1, last_action='clarify_pending' WHERE id=?", (lead_id,))
            route = "clarify_pending"
            return finish("clarification_sent")

    transition(db, lead_id, "SCORED", f"{res.tier} ({res.confidence})")
    summary = {"score": res.tier, "confidence": res.confidence, "reason": res.reason, "extracted": ex.model_dump(exclude_none=True)}
    if route == "park":
        transition(db, lead_id, "PARKED", "cold/low value")
        db.write("UPDATE leads SET last_action='park' WHERE id=?", (lead_id,))
        return finish("parked")
    if route == "human_review":
        actions.handover(db, lead_id, rcode, summary)
        return finish("handed_over")
    if prev_action in RANK and RANK[route] <= RANK[prev_action] and prev_status in ("FOLLOWUP_SENT", "PARKED"):   # same decision as before: don't re-send
        transition(db, lead_id, prev_status, "duplicate action suppressed")
        db.hist(lead_id, "duplicate_action_suppressed", {"route": route})
        return finish("duplicate_action_suppressed")
    st = actions.send_message(db, lead_id, ROUTE_TEMPLATE[route], ex, cfg, channel)
    if st != "sent":
        route, rcode = "human_review", f"message_{st}"
        actions.handover(db, lead_id, rcode, summary)
        return finish("handed_over")
    transition(db, lead_id, "FOLLOWUP_SENT", route)
    db.write("UPDATE leads SET last_action=? WHERE id=?", (route, lead_id))
    return finish("follow_up_sent")


def sweep_timeouts(db, cfg):
    """Leads that never answered the clarifying question: score conservatively (one tier down) and hand over."""
    cutoff = db.clock() - timedelta(hours=cfg.clarify_timeout_hours)
    n = 0
    for r in db.q("SELECT id, score FROM leads WHERE status='AWAITING_INFO'"):
        st = db.one("SELECT status_at FROM leads WHERE id=?", (r["id"],))["status_at"]
        if datetime.fromisoformat(st) <= cutoff:
            new = DOWNGRADE.get(r["score"], "cold")
            db.write("UPDATE leads SET score=? WHERE id=?", (new, r["id"]))
            actions.handover(db, r["id"], "no_reply_after_clarification", {"score": new, "note": "downgraded one tier (no reply)"})
            db.audit(r["id"], "", "", {"score": new}, "timeout_handover", "n/a", "n/a")
            n += 1
    return n
