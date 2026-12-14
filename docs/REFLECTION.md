# Reflection

**Limitations.** Delivery and Instagram are simulated; no real Meet/Teams slot booking (a booking link is sent instead of negotiating times). The eval set is small and self-authored, and LLM variants still need to be run with a key, so quality numbers are not yet proof. Dedup is exact-match only (no fuzzy name matching); confidence is heuristic; the pipeline is synchronous (a queue/worker would be needed at volume); SQLite instead of Supabase (schema ports directly to Postgres).

**Cost and latency.** The rules variants run in ~1 ms with zero cost. With an LLM there is exactly one extraction call per inbound message (plus retries only on failure), so cost is roughly one small-model call per lead and latency is one model round-trip (measure with the harness). Everything else is local code.

**Next.** (1) Run and report the LLM variants; tune prompt v3 on failures. (2) Real WhatsApp/Telegram adapter and Google Calendar/Meet slot booking. (3) Feedback loop: store human handover outcomes and fit the confidence and rubric weights. (4) Langfuse traces and a simple dashboard. (5) Fuzzy dedup and merge tooling for humans. (6) Supabase + row-level security, and a worker queue.

**AI-assistance disclosure.** (Edit to match your real use.) Claude was used to draft the initial code, tests and docs; I reviewed, ran and can explain each design decision.
