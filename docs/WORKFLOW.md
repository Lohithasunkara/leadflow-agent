# Workflow diagram
 
```mermaid
flowchart TD
  IG["Instagram DM / comment / lead form"] --> WH["Webhook / replay"]
  WEB["Website form"] --> WH
  WH --> N["Normalise to one schema"]
  N -->|"invalid"| EQ[("Error queue")]
  N --> IDEM{"Idempotency key seen?"}
  IDEM -->|"yes, done"| SKIP["Return duplicate_event - no write, no message"]
  IDEM -->|"no"| DD["De-dup by email / phone / IG handle"]
  DD --> CRM[("CRM: leads, identities, inbound, history, messages, audit")]
  CRM --> OPT{"Opt-out phrase?"}
  OPT -->|"yes"| OO["OPTED_OUT terminal - never contacted"]
  OPT -->|"no"| HO{"Already with a human?"}
  HO -->|"yes"| APP["Append to history"]
  HO -->|"no"| Q["Qualify: LLM extraction on redacted, delimited text"]
  Q -->|"timeout or malformed: retry and repair, up to 4 times"| Q
  Q -->|"exhausted"| FB["Rules fallback and error queue"]
  FB --> HUM["HANDED_OVER to human with summary"]
  Q --> S["Score in CODE: rubric points, tier, confidence"]
  S --> R{"Route in CODE"}
  R -->|"sensitive / injection / no contact / near-hot guard / low confidence"| CL{"Low confidence and not hot?"}
  CL -->|"yes, first time"| ASK["Ask 1-2 clarifying questions"]
  ASK --> AW["AWAITING_INFO"]
  AW -->|"24h no reply: downgrade one tier"| HUM
  CL -->|"no"| HUM
  R -->|"Hot"| BOOK["Booking message: Meet/Teams link"]
  R -->|"Warm"| WARM["Personalised template follow-up"]
  R -->|"Cold, purchase/exploring"| NUR["Low-touch nurture"]
  R -->|"Cold, student/spam/out of scope"| PARK["PARKED, no message"]
  BOOK --> CAP{"Cap / opt-out check"}
  WARM --> CAP
  NUR --> CAP
  CAP -->|"ok"| SEND["Send, retry x3"]
  CAP -->|"blocked"| HUM
  SEND -->|"fail"| EQ2[("Error queue")]
  EQ2 --> HUM
  SEND --> FS["FOLLOWUP_SENT"]
```
 
AI vs code: the LLM only turns messy text into validated fields. Scoring, routing, state transitions, caps, opt-out and
dedup are deterministic code, so a lead message cannot talk its way into a Hot score or an automated action.
