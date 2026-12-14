"""Capture: turn Instagram-style and website-style payloads into one schema."""
import hashlib, re
from datetime import datetime, timezone

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?([6-9]\d{9})(?!\d)")


def norm_phone(s):
    d = re.sub(r"\D", "", s or "")
    return d[-10:] if len(d) >= 10 else None


def norm_email(s):
    s = (s or "").strip().lower()
    return s if EMAIL_RE.fullmatch(s) else None


def norm_handle(s):
    s = (s or "").strip().lstrip("@").lower()
    return s or None


def normalize(p: dict) -> dict:
    src = p.get("source")
    if src == "instagram":
        sender = p.get("sender") or {}
        if p.get("type") == "lead_form":
            f = p.get("fields") or {}
            msg, name, email, phone = f.get("message"), f.get("full_name"), f.get("email"), f.get("phone_number")
            company = f.get("company")
        else:  # dm or comment
            msg, name, email, phone, company = p.get("text"), sender.get("name"), None, None, None
        ln = {"source": "instagram", "source_type": p.get("type", "dm"), "external_id": p.get("event_id"),
              "name": name, "email": norm_email(email), "phone": norm_phone(phone),
              "ig_handle": norm_handle(sender.get("username")), "company": company, "message": msg}
    elif src == "website":
        ln = {"source": "website", "source_type": "form", "external_id": p.get("submission_id"),
              "name": p.get("name"), "email": norm_email(p.get("email")), "phone": norm_phone(p.get("phone")),
              "ig_handle": norm_handle(p.get("instagram")), "company": p.get("company"), "message": p.get("message")}
    else:
        raise ValueError(f"unknown source: {src!r}")
    msg = (ln["message"] or "").strip()
    if not msg:
        raise ValueError("empty message")
    ln["message"] = msg[:2000]
    # contacts mentioned inside the text also act as identity keys (cross-channel dedup)
    ln["text_emails"] = [e.lower() for e in EMAIL_RE.findall(msg)]
    ln["text_phones"] = [m for m in PHONE_RE.findall(msg)]
    ln["received_at"] = p.get("timestamp") or datetime.now(timezone.utc).isoformat(timespec="seconds")
    return ln


def identity_keys(ln: dict):
    keys = []
    for e in ([ln["email"]] if ln["email"] else []) + ln["text_emails"]:
        keys.append(("email", e))
    for ph in ([ln["phone"]] if ln["phone"] else []) + ln["text_phones"]:
        keys.append(("phone", ph))
    if ln["ig_handle"]:
        keys.append(("ig", ln["ig_handle"]))
    return list(dict.fromkeys(keys))


def idem_key(ln: dict) -> str:
    base = f"{ln['source']}|{ln['external_id']}" if ln["external_id"] else \
        f"{ln['source']}|{ln['email'] or ln['phone'] or ln['ig_handle']}|{ln['message']}"
    return hashlib.sha256(base.encode()).hexdigest()
