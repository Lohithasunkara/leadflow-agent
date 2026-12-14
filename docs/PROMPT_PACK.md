# Prompt pack

| File | Version | Purpose |
|---|---|---|
| `prompts/extract_v1.md` | v1 | Minimal extraction prompt (baseline) |
| `prompts/extract_v2.md` | v2 | Adds security rules, field definitions, INR conversion, Hinglish/regional notes, one few-shot example |
| `prompts/schemas/extraction.schema.json` | 1 | JSON Schema generated from `leadflow/schema.py` (Pydantic) |

Message templates (not LLM generated) live in `leadflow/actions.py`: `hot_booking`, `warm_followup`, `cold_nurture`, `clarify`.

## Design notes
- **One job per prompt.** The LLM extracts facts; it does not score, route, write replies or write the "reason". Fewer degrees of freedom = fewer failure modes and a smaller injection surface.
- **Untrusted-data framing.** Lead text is wrapped in `<lead_message>` tags, closing tags are stripped, and instruction-like spans are redacted by regex *before* the model sees them (defence in depth).
- **Schema first.** Output is validated with Pydantic. On failure the pipeline retries with the validation error appended (repair), up to 4 attempts including timeouts, then falls back to the rules extractor and forces human review.
- **Advisory score.** `llm_score` can only *lower* confidence or trigger human review (hot guard). It can never raise a score.
- **Constrained follow-ups.** Templates with whitelisted slots (first name, need phrase from a fixed dictionary, booking/portfolio URL from env) so the system cannot invent prices, commitments or availability. Every template carries an opt-out line.
- **Versioning.** The prompt file stem (`extract_v2`) and model name are written to every audit row.
