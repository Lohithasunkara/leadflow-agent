"""Act: approved templates with whitelisted slots only (no free-form generation => no invented prices/claims)."""
import re
from .statemachine import transition

OPT = " Reply STOP anytime to opt out."
NEED_PHRASE = {"web_dev": "your website project", "mobile_app": "your mobile app", "ai_automation": "your automation/AI project",
               "design_branding": "your branding and design needs", "marketing": "your marketing goals",
               "consulting": "your consulting requirement", "other": "your project", "unknown": "your enquiry",
               "out_of_scope": "your enquiry"}
TEMPLATES = {
    "hot_booking": "Hi {name}, thanks for reaching out to Prewise about {need}. We'd love to set up a short consultation "
                   "call on Google Meet or Teams. You can pick a slot here: {booking_url}" + OPT,
    "warm_followup": "Hi {name}, thanks for your interest in {need}. To point you to the right next step, it helps to know "
                     "your rough timeline and budget range. Reply here, or book a no-obligation chat: {booking_url}" + OPT,
    "cold_nurture": "Hi {name}, thanks for getting in touch with Prewise. Whenever you're ready to explore {need}, "
                    "our work is here: {portfolio_url}" + OPT,
    "clarify": "Hi {name}, thanks for contacting Prewise! {questions}" + OPT,
}
QUESTIONS = {"need": "What would you like us to build or help with?", "timeline": "When would you like to get started?",
             "budget": "Do you have a rough budget range in mind?"}


def first_name(name):
    m = re.match(r"[A-Za-z]{2,20}", (name or "").strip())
    return m.group().title() if m else "there"


def render(template, lead, ex, cfg, missing=()):
    qs = [QUESTIONS[k] for k in ("need", "timeline", "budget") if k in missing][:2] or [QUESTIONS["need"]]
    return TEMPLATES[template].format(name=first_name(lead["name"]), need=NEED_PHRASE[ex.need_category],
                                      booking_url=cfg.booking_url, portfolio_url=cfg.portfolio_url,
                                      questions=" ".join(qs))


class SimulatedChannel:
    """Logs instead of sending (WhatsApp/email sandboxes need business approval). Swap for a real adapter."""
    def __init__(self, fail_first=0):
        self.sent, self.fail = [], fail_first

    def send(self, lead_id, via, body):
        if self.fail > 0:
            self.fail -= 1
            raise ConnectionError("simulated delivery failure")
        self.sent.append({"lead_id": lead_id, "via": via, "body": body})


def send_message(db, lead_id, template, ex, cfg, channel, missing=()):
    """Returns 'sent' | 'blocked_opted_out' | 'blocked_cap' | 'failed'. Enforces opt-out and per-lead cap."""
    import time
    lead = db.one("SELECT * FROM leads WHERE id=?", (lead_id,))
    if lead["status"] == "OPTED_OUT":
        return "blocked_opted_out"
    if lead["msg_count"] >= cfg.max_auto_messages:
        return "blocked_cap"
    via = "email" if lead["email"] else "whatsapp_sandbox" if lead["phone"] else "instagram_dm"
    body = render(template, lead, ex, cfg, missing)
    for i in range(cfg.delivery_retries):
        try:
            channel.send(lead_id, via, body)
            break
        except (ConnectionError, TimeoutError, OSError) as e:
            if i == cfg.delivery_retries - 1:
                db.enqueue_error("delivery", {"lead_id": lead_id, "template": template}, e)
                return "failed"
            time.sleep(cfg.backoff_s * 2 ** i)
    db.write("INSERT INTO messages(lead_id,ts,channel,template,body) VALUES(?,?,?,?,?)",
             (lead_id, db.now(), via, template, body))
    db.write("UPDATE leads SET msg_count=msg_count+1 WHERE id=?", (lead_id,))
    db.hist(lead_id, "message_sent", {"template": template, "via": via})
    return "sent"


def handover(db, lead_id, reason, summary):
    transition(db, lead_id, "HANDED_OVER", reason)
    db.write("UPDATE leads SET owner='human:unassigned', handover_reason=?, last_action='human_review' WHERE id=?",
             (reason, lead_id))
    db.hist(lead_id, "handover", {"reason": reason, **summary})
