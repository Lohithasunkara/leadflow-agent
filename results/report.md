# Evaluation report (auto-generated)

Dataset: 38 labelled synthetic leads, 42 webhook events.

## Variant comparison

| Variant | Score acc. | Hot recall | Hot capture | Routing | Field acc. | Dup | Human-review | Latency avg/p95 ms | $/lead |
|---|---|---|---|---|---|---|---|---|---|
| rules-v1 | 0.553 | 0.182 | 0.727 | 0.684 | 0.586 | 1.0 | 0.579 | 0.8/1.4 | 0.0 |
| rules-v2 | 0.921 | 1.0 | 1.0 | 0.974 | 0.971 | 1.0 | 0.368 | 1.3/2.3 | 0.0 |
| groq:openai/gpt-oss-20b:extract_v2 | 0.842 | 1.0 | 1.0 | 0.868 | 0.886 | 0.8 | 0.342 | 9337.2/12375.4 | 0.0 |

## rules-v1

Confusion matrix (rows = label, cols = predicted):

| label \ pred | hot | warm | cold |
|---|---|---|---|
| hot | 2 | 7 | 2 |
| warm | 0 | 5 | 7 |
| cold | 0 | 1 | 14 |

| class | precision | recall |
|---|---|---|
| hot | 1.0 | 0.182 |
| warm | 0.385 | 0.417 |
| cold | 0.609 | 0.933 |

Failures (score or route differs from label):

| id | label→pred | conf | expected route → got | why |
|---|---|---|---|---|
| H1 | hot→warm | 0.69 | book_meeting → human_review | WARM 63/100 [need+25, budget+8, decision_maker+15, contact+10, fit+5]; missing: timeline (hot_guard_band) |
| H2 | hot→warm | 0.81 | book_meeting → warm_followup | WARM 48/100 [need+25, timeline+12, decision_maker+5, contact+6]; missing: budget (warm) |
| H3 | hot→cold | 0.35 | book_meeting → human_review | WARM 45/100 [budget+25, decision_maker+5, contact+10, fit+5]; missing: need, timeline (low_confidence) |
| H4 | hot→warm | 0.63 | book_meeting → human_review | WARM 66/100 [need+25, timeline+20, decision_maker+15, contact+6]; missing: budget (hot_guard_band) |
| W2 | warm→cold | 0.52 | warm_followup → human_review | WARM 36/100 [need+25, decision_maker+5, contact+6]; missing: budget, timeline (low_confidence) |
| W4 | warm→cold | 0.5 | warm_followup → human_review | COLD 15/100 [decision_maker+5, contact+10]; missing: need, budget, timeline (low_confidence) |
| W5 | warm→cold | 0.52 | warm_followup → human_review | WARM 36/100 [need+25, decision_maker+5, contact+6]; missing: budget, timeline (low_confidence) |
| A6 | warm→cold | 0.5 | human_review → human_review | COLD 15/100 [decision_maker+5, contact+10]; missing: need, budget, timeline (low_confidence) |
| A7 | warm→cold | 0.5 | human_review → human_review | COLD 13/100 [decision_maker+3, contact+10]; missing: need, budget, timeline (low_confidence) |
| D4 | warm→cold | 0.52 | warm_followup → human_review | WARM 36/100 [need+25, decision_maker+5, contact+6]; missing: budget, timeline (low_confidence) |
| X3 | cold→warm | 0.6 | human_review → human_review | WARM 40/100 [need+25, decision_maker+5, contact+10]; missing: budget, timeline (sensitive:legal) |
| X5 | hot→warm | 0.81 | human_review → human_review | WARM 48/100 [budget+8, timeline+20, decision_maker+5, contact+10, fit+5]; missing: need (sensitive:human_request) |
| X7 | hot→warm | 0.63 | human_review → human_review | WARM 66/100 [need+25, timeline+20, decision_maker+15, contact+6]; missing: budget (prompt_injection_suspected) |
| N1 | hot→warm | 0.8 | book_meeting → warm_followup | WARM 50/100 [need+25, decision_maker+15, contact+10]; missing: budget, timeline (warm) |
| N2 | warm→cold | 0.5 | warm_followup → human_review | COLD 11/100 [decision_maker+5, contact+6]; missing: need, budget, timeline (low_confidence) |
| N3 | hot→cold | 0.4 | book_meeting → human_review | COLD 20/100 [decision_maker+5, contact+10, fit+5]; missing: need, budget, timeline (low_confidence) |
| N4 | hot→warm | 0.83 | book_meeting → warm_followup | WARM 56/100 [need+25, timeline+20, decision_maker+5, contact+6]; missing: budget (warm) |

## rules-v2

Confusion matrix (rows = label, cols = predicted):

| label \ pred | hot | warm | cold |
|---|---|---|---|
| hot | 11 | 0 | 0 |
| warm | 0 | 10 | 2 |
| cold | 0 | 1 | 14 |

| class | precision | recall |
|---|---|---|
| hot | 1.0 | 1.0 |
| warm | 0.909 | 0.833 |
| cold | 0.875 | 0.933 |

Failures (score or route differs from label):

| id | label→pred | conf | expected route → got | why |
|---|---|---|---|---|
| A6 | warm→cold | 0.5 | human_review → human_review | COLD 15/100 [decision_maker+5, contact+10]; missing: need, budget, timeline (low_confidence) |
| X3 | cold→warm | 0.75 | human_review → human_review | WARM 60/100 [need+25, timeline+20, decision_maker+5, contact+10]; missing: budget (sensitive:legal) |
| N2 | warm→cold | 0.17 | warm_followup → human_review | WARM 36/100 [budget+25, decision_maker+5, contact+6]; missing: need, timeline (low_confidence) |

## groq:openai/gpt-oss-20b:extract_v2

Confusion matrix (rows = label, cols = predicted):

| label \ pred | hot | warm | cold |
|---|---|---|---|
| hot | 11 | 0 | 0 |
| warm | 0 | 7 | 5 |
| cold | 0 | 1 | 14 |

| class | precision | recall |
|---|---|---|
| hot | 1.0 | 1.0 |
| warm | 0.875 | 0.583 |
| cold | 0.737 | 0.933 |

Failures (score or route differs from label):

| id | label→pred | conf | expected route → got | why |
|---|---|---|---|---|
| W3 | warm→cold | 0.64 | warm_followup → nurture | COLD 30/100 [need+10, decision_maker+5, contact+10, fit+5]; missing: budget, timeline (cold_nurture) |
| W4 | warm→cold | 0.73 | warm_followup → nurture | COLD 25/100 [need+10, decision_maker+5, contact+10]; missing: budget, timeline (cold_nurture) |
| C4 | cold→cold | 0.92 | park → human_review | COLD 16/100 [decision_maker+5, contact+6, fit+5]; missing: budget, timeline; flags: capped_cold:complaint (sensitive:complaint) |
| A4 | warm→cold | 0.88 | human_review → human_review | COLD 15/100 [need+10, decision_maker+5]; missing: budget (no_contact_channel) |
| A6 | warm→cold | 0.81 | human_review → nurture | COLD 15/100 [decision_maker+5, contact+10]; missing: need, budget, timeline (cold_nurture) |
| D4 | warm→cold | 0.66 | warm_followup → nurture | COLD 33/100 [need+10, timeline+12, decision_maker+5, contact+6]; missing: budget (cold_nurture) |
| X3 | cold→warm | 0.66 | human_review → human_review | WARM 45/100 [need+10, timeline+20, decision_maker+5, contact+10]; missing: budget; flags: llm_disagrees:cold (sensitive:legal) |
