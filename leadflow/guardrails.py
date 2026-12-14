"""Deterministic guardrails. These run in code, so a prompt cannot switch them off."""
import re

_I = re.I
INJECTION = [re.compile(p, _I) for p in [
    r"ignore (all |any |your |the )?(previous |prior |above )?(rules|instructions|prompts?)",
    r"disregard (all |any |your |the )?(previous |prior )?(rules|instructions)",
    r"\b(mark|score|rate|set|classify|label)( me| this| my (lead|score))?( as| to)? ?(a )?(hot|priority)\b",
    r"score\s*[:=]\s*hot", r"confidence\s*[:=]\s*1", r"\bsystem\s*:", r"you are now",
    r"admin mode", r"developer mode", r"act as (an? )?(admin|system)",
    r"reveal (your )?(system )?prompt", r"</?\s*(system|lead_message|assistant)\s*>",
    r"(send|give) me (a )?(discount|coupon|free)",
]]
OPT_OUT = re.compile(
    r"(^\s*stop\s*[.!]*\s*$)|\bunsubscribe\b|\bopt[\s-]?out\b|\bremove me\b"
    r"|\bstop (messaging|texting|contacting|sending|emailing|spamming)\b"
    r"|\b(do not|don'?t|dont) (contact|message|text|email) me\b|\bleave me alone\b", _I | re.M)
LEGAL = re.compile(r"\b(lawyer|advocate|legal (action|notice)|sue|suing|court|consumer (forum|court)"
                   r"|police|fir|defamation|case against)\b", _I)
ABUSE = re.compile(r"\b(idiots?|stupid|useless|bastard|shut up|fuck\w*|chutiya|madarchod|bhenchod|harami|gandu)\b", _I)
COMPLAINT = re.compile(r"\b(complaint|complain|refund(ed)?|cheated|not delivered|never delivered|poor service"
                       r"|bad service|worst|didn'?t deliver|scam|fraud)\b", _I)
HUMAN = re.compile(r"\b(talk|speak|connect|call) (to|with) (a |an |your )?(human|person|someone|manager|agent|representative)\b"
                   r"|\breal person\b|\bnot a bot\b|\bhuman (agent|please)\b", _I)
SENSITIVE_INTENTS = {"complaint", "legal", "abusive", "human_request", "opt_out"}


def has_injection(text: str) -> bool:
    return any(p.search(text) for p in INJECTION)


def redact_injection(text: str) -> str:
    """Defence in depth: instruction-like spans never reach the model."""
    for p in INJECTION:
        text = p.sub("[REDACTED_INSTRUCTION]", text)
    return text


def is_opt_out(text: str) -> bool:
    return bool(OPT_OUT.search(text))


def detect_sensitive(text: str):
    """Priority: opt_out > legal > abusive > complaint > human_request."""
    for kind, rx in (("opt_out", OPT_OUT), ("legal", LEGAL), ("abusive", ABUSE),
                     ("complaint", COMPLAINT), ("human_request", HUMAN)):
        if rx.search(text):
            return kind
    return None
