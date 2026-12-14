# Mini PRD — Lead Automation Agent

**Users.** (1) Sales/owner at a small tech-services firm who today reads every DM and form; (2) the prospect, who wants a fast, honest reply; (3) the human reviewer who receives handovers.

**Problem.** Manual triage is slow and inconsistent; hot leads go cold while waiting. **Goal:** reply to every enquiry within a minute, book hot leads, and give humans only the leads that need judgement.

**Automated:** capture from Instagram/website, normalisation, de-dup, extraction, scoring, templated follow-ups, booking link for hot leads, nurture, parking spam/students, audit log.
**Handed to humans (immediately, with a summary):** complaints, legal threats, abuse, "talk to a person", suspected prompt injection, low confidence, near-hot leads, leads with no contact channel, failed deliveries, no reply to clarification.

**Success metrics (targets are proposals to validate in a pilot).**
| Metric | Target |
|---|---|
| Speed-to-lead (first response) | < 1 min p95 for hot/warm |
| Hot-lead capture rate (booked or human-handled) | >= 98% (proxy in the eval harness: hot capture) |
| Handover acceptance rate (human agrees it needed review) | >= 70%; if lower, widen automation |
| Meeting-booked rate for hot leads | baseline + 20% |
| Human minutes saved per 100 leads | > 60% |
| Opt-out violations / messages to opted-out leads | 0 |
| Duplicate messages per lead | 0 |

**Risks and mitigations.** Wrong Hot/Cold -> asymmetric hot guard + human review + weekly outcome review. Prompt injection -> code-enforced scoring/routing, redaction, delimiters. Hallucinated promises -> templates only. Privacy -> PII masked in logs/audit, minimal fields, STOP honoured permanently, synthetic data only. Instagram/WhatsApp policy limits (24h messaging window, business approval) -> simulated channel adapter now, real adapters later. Over-merging two people sharing a phone -> merge only on exact email/phone/handle; surfaced in history.
