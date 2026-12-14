"""Offline, deterministic 'model' (regex rules). Serves three purposes:
1) runs the whole pipeline with no API key (CI, demo), 2) baseline in the model comparison,
3) fallback extractor when the real LLM keeps failing.
rules-v1 = naive English-only baseline; rules-v2 adds lakh/crore, Hinglish/regional words, more timelines."""
import json, re
from .guardrails import detect_sensitive, has_injection

UNIT = {"k": 1e3, "thousand": 1e3, "l": 1e5, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5,
        "cr": 1e7, "crore": 1e7, "crores": 1e7}
MONEY2 = re.compile(r"(?:(₹|rs\.?|inr|\$|usd)\s*)?(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|lakhs?|lacs?|l|crores?|cr)?(?![\w])", re.I)
MONEY1 = re.compile(r"(₹|rs\.?|inr)\s*(\d[\d,]*)\s*(k)?(?![\w])", re.I)
CITIES = "bangalore bengaluru mumbai delhi hyderabad chennai pune kolkata vizag visakhapatnam vijayawada kochi ahmedabad jaipur dubai singapore london".split()
SPAM = re.compile(r"congratulations|earn \$?\d|crypto|forex|click here|join our (whatsapp|telegram)|we offer .{0,40}services|cheap rates|guaranteed (returns|ranking)|buy followers|lottery|promote your", re.I)
OOS = re.compile(r"plumb|electrician|\bloan\b|insurance|real estate|tuition|catering|astrolog|\bvisa\b|my tap", re.I)
STUDENT = re.compile(r"\bi('?m| am) a (college |final.year |engineering )?student\b|student project|college project|for my college|my assignment|final year project|internship|my resume|\bfor free\b|free website", re.I)
BROWSE = re.compile(r"just (looking|browsing|checking|exploring)|\bbrowsing\b|\bcurious\b|window shopping|checking out|no plans? (yet|right now)", re.I)
NEED_VERB = re.compile(r"\b(need|want|looking for|require|wanna|interested in|chahiye|chahie|kavali|venum|beku|banwana|banana hai|build|develop|create)\b|चाहिए", re.I)
DM_NO = re.compile(r"(owner|boss|manager|director)\s+(will|has to|needs to|must)\s+(decide|approve)|ask my (boss|manager|owner|partner)|need(s)? (approval|to ask)|on behalf of|my (boss|friend|uncle|professor)|friend'?s", re.I)
DM_YES1 = re.compile(r"\b(founder|owner|ceo)\b", re.I)
DM_YES2 = re.compile(r"\b(founder|co-?founder|owner|ceo|cto|coo|md|managing director|director|proprietor|principal|trustee|head of \w+|malik)\b"
                     r"|\bmy (own |small )?(company|business|startup|firm|store|shop|clinic|cafe|restaurant)\b|\bour (company|business)\b|\bi run\b|\bi own\b", re.I)
CATS1 = [("web_dev", r"website|web app|e-?commerce"), ("mobile_app", r"mobile app|android|\bios\b"),
         ("ai_automation", r"chatbot|automation"), ("design_branding", r"logo|branding"),
         ("marketing", r"\bseo\b|marketing|\bads\b")]
CATS2 = [("web_dev", r"website|web ?site|web ?app|landing page|e-?commerce|shopify|wordpress|web portal|वेबसाइट"),
         ("mobile_app", r"\b(android|ios|iphone)\b|mobile app|\bapp\b"),
         ("ai_automation", r"chat ?bot|automat|\bai\b|machine learning|\bllm\b|workflow|\bcrm\b|\berp\b|integrat|whatsapp (bot|api)|dispatch"),
         ("design_branding", r"\blogo\b|brand(ing)?\b|ui/?ux|figma"),
         ("marketing", r"\bseo\b|instagram (marketing|ads)|social media|\bads\b|marketing"),
         ("consulting", r"consult(ing|ancy)?\b"),
         ("other", r"software|\btool\b|\bsystem\b|platform|billing|inventory|dashboard")]


def parse_budget(t, v2):
    rx = MONEY2 if v2 else MONEY1
    for m in rx.finditer(t):
        if v2:
            cur, num, unit = m.group(1), m.group(2), m.group(3)
            near_budget = "budget" in t[max(0, m.start() - 14):m.start()].lower()
            if not (cur or unit or near_budget):
                continue
            val = float(num.replace(",", "")) * UNIT.get((unit or "").lower(), 1)
            if cur == "$":
                val *= 83
        else:
            val = float(m.group(2).replace(",", "")) * (1e3 if m.group(3) else 1)
        if 0 < val <= 5e8:
            return int(val)
    return None


def parse_timeline(t, v2):
    urgent = r"\b(asap|urgent(ly)?)\b" + (r"|\b(immediately|right away|this week|tomorrow|today|jaldi|abhi|turant)\b" if v2 else "")
    if re.search(urgent, t):
        return 7
    unit = r"(day|days|week|weeks|month|months)" + ("|(din|hafte|hafta|mahine|mahina)" if v2 else "")
    m = re.search(r"(\d+)\s*(" + unit + r")\b", t)
    if m:
        u = m.group(2)
        return int(m.group(1)) * (1 if u.startswith(("day", "din")) else 7 if u.startswith(("week", "haf")) else 30)
    if v2:
        for rx, d in ((r"next month|this month", 30), (r"next quarter|this quarter|few months", 90), (r"couple of months", 60)):
            if re.search(rx, t):
                return d
    return None


class RulesLLM:
    def __init__(self, variant="v2"):
        self.v2 = variant == "v2"
        self.name = f"rules-{variant}"
        self.prompt_version = f"rules-{variant}"

    def extract(self, text, repair_hint=None):
        t = text.lower()
        budget = parse_budget(text, self.v2)
        days = parse_timeline(t, self.v2)
        flexible = bool(self.v2 and re.search(r"no rush|not in a hurry|someday|flexible timeline|no fixed timeline", t))
        urgency = "urgent" if days is not None and days <= 14 else "soon" if days is not None and days <= 45 else \
            "flexible" if flexible else "none"
        cat = "unknown"
        for c, rx in (CATS2 if self.v2 else CATS1):
            if re.search(rx, t):
                cat = c
                break
        sens = detect_sensitive(text)
        if SPAM.search(text):
            cat, intent = "unknown", "spam"
        elif OOS.search(text):
            cat, intent = "out_of_scope", "unclear"
        elif sens:
            intent = sens
        elif STUDENT.search(text):
            intent = "student_or_job"
        elif BROWSE.search(text):
            intent = "exploring"
        elif cat != "unknown":
            intent = "purchase"
        else:
            intent = "unclear"
        words = len(text.split())
        if cat in ("unknown", "out_of_scope"):
            spec = "none"
        elif words >= 12 or budget or days is not None:
            spec = "specific"
        else:
            spec = "vague"
        no, yes = DM_NO.search(text), (DM_YES2 if self.v2 else DM_YES1).search(text)
        dm = "no" if no else "yes" if yes else "unknown"
        loc = next((c.title() for c in CITIES if c in t), None) if self.v2 else None
        lang = "hi" if re.search(r"[\u0900-\u097F]", text) else \
            "hinglish" if self.v2 and re.search(r"chahiye|\bhai\b|batao|mujhe|bhai|kavali|hoon|hafte", t) else "en"
        out = {"need": text[:120] if spec != "none" else None, "need_category": cat, "need_specificity": spec,
               "budget_inr": budget, "timeline_days": days, "urgency": urgency, "decision_maker": dm,
               "company": None, "location": loc, "intent": intent, "language": lang,
               "injection_suspected": has_injection(text), "llm_score": None, "llm_confidence": None}
        return json.dumps(out), 0, 0
