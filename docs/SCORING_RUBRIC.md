# Scoring rubric (v1) — Hot / Warm / Cold

Points are computed in code from the extracted fields (`leadflow/score.py`). Total 100.

| Signal | Points | Rule |
|---|---|---|
| Need clarity | 25 / 10 / 0 | specific deliverable / category only / none (0 if out of scope) |
| Budget | 25 / 8 / 0 | stated and >= ₹50,000 minimum / stated but below / unstated |
| Timeline | 20 / 12 / 6 / 4 / 0 | <=30 days / <=90 / longer / "flexible" / none |
| Decision-maker | 15 / 5 / 3 | self-identified owner/lead / unknown / must ask someone else |
| Contactability | 10 / 6 / 0 | email or phone / Instagram handle only / none |
| Fit | 5 | company or location known |

**Hot >= 70** (needs at least need+budget+timeline, or authority+need+budget+contact). **Warm 35-69.** **Cold < 35.**
Hard caps: student/job-seeker, spam, out-of-scope -> Cold; "just browsing" can never be Hot.

**Confidence** = 0.6 + distance to nearest threshold (max +0.4), -0.05 per missing critical field, -0.35 if intent is unclear,
-0.2 if the LLM's advisory score disagrees; decisive caps (spam/student) get at least 0.85.

**Why it fits a services business:** revenue depends on a *funded, scoped, soon* project with someone who can sign. Budget,
need and timeline carry 70 of 100 points; authority matters because a quote that needs a second approver stalls. Contact
points are low-weight but non-zero: an unreachable lead cannot be followed up regardless of quality. The ₹50k floor is an
assumption (the smallest project the firm accepts) and is a single config value.

**Hot-lead recall protection** (missing a hot lead costs far more than a wasted human review):
1. Warm leads scoring 60-69 ("near-hot") go to a human, never to automated warm follow-up.
2. If the LLM advisory score is Hot but the code says otherwise, a human reviews.
3. Low confidence, injection, sensitive wording, or no contact channel route to a human instead of being parked.
4. Hot leads are never made to wait for clarification.
5. Cold leads are only parked when a hard cap is decisive (student/spam/out of scope); everything else with doubt gets a human or nurture.
