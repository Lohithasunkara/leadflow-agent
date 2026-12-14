"""Lead status flow. Valid transitions are enforced here, never in a prompt."""
STATES = ["NEW", "QUALIFYING", "AWAITING_INFO", "SCORED", "FOLLOWUP_SENT",
          "HANDED_OVER", "PARKED", "CLOSED", "OPTED_OUT"]
TRANSITIONS = {
    "NEW":           {"QUALIFYING", "HANDED_OVER", "OPTED_OUT"},
    "QUALIFYING":    {"AWAITING_INFO", "SCORED", "HANDED_OVER", "OPTED_OUT"},
    "AWAITING_INFO": {"QUALIFYING", "HANDED_OVER", "CLOSED", "OPTED_OUT"},
    "SCORED":        {"FOLLOWUP_SENT", "HANDED_OVER", "PARKED", "OPTED_OUT"},
    "FOLLOWUP_SENT": {"QUALIFYING", "HANDED_OVER", "CLOSED", "OPTED_OUT"},
    "HANDED_OVER":   {"CLOSED", "OPTED_OUT"},
    "PARKED":        {"QUALIFYING", "CLOSED", "OPTED_OUT"},
    "CLOSED":        {"QUALIFYING", "OPTED_OUT"},
    "OPTED_OUT":     set(),   # terminal: nothing may ever contact this lead again
}


class InvalidTransition(Exception):
    pass


def transition(db, lead_id: str, new: str, reason: str = "") -> None:
    row = db.one("SELECT status FROM leads WHERE id=?", (lead_id,))
    cur = row["status"]
    if cur == new:
        return
    if new not in TRANSITIONS[cur]:
        raise InvalidTransition(f"{cur} -> {new} is not allowed")
    db.write("UPDATE leads SET status=?, status_at=?, updated_at=? WHERE id=?",
             (new, db.now(), db.now(), lead_id))
    db.hist(lead_id, "status", {"from": cur, "to": new, "reason": reason})
