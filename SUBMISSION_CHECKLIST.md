# Your steps before submitting (≈1-2 hours)
1. `cd leadflow-agent && pip install -r requirements.txt && python -m pytest -q` (all green).
2. With your key: `python -m eval.run_eval --variants rules-v2 anthropic:<model>:extract_v1 anthropic:<model>:extract_v2`; paste the new rows into `docs/EVALUATION_REPORT.md` and fix any claims that no longer match; look at the failures and note what you changed. Model strings: check Anthropic docs for the current names.
3. Read the code until you can explain every decision (walkthrough is 30 minutes). Edit the AI-disclosure line in README and docs/REFLECTION.md to be truthful.
4. `git init`, commit in small meaningful steps, create a PUBLIC GitHub repo, push. Confirm `.env`/keys are not in history.
5. Record a 3-5 min demo (screen + voice): run `python -m leadflow.cli samples/*.json` for hot, warm and the adversarial lead; show a cold one (`eval/dataset.jsonl` C1 or C3) via a payload file; show `GET /leads`, the audit table, and `results/report.md`.
6. Upload video (unlisted YouTube / Drive link with public view) and fill the form: repo link, video link, name, email, phone. The four confirmations are yours to tick only once they are true for you (README setup/assumptions: yes; builds: tests pass; tested; work is yours with AI use disclosed).
Optional bonus (+10 max): Langfuse tracing, tiny dashboard, real Telegram adapter.
