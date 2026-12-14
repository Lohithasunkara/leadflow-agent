"""Repeatable evaluation harness.
  python -m eval.run_eval --variants rules-v1 rules-v2
  python -m eval.run_eval --variants rules-v2 anthropic:claude-haiku-5-5:extract_v2 anthropic:claude-haiku-5-5:extract_v1
Outputs results/<variant>.json and results/report.md"""
import argparse, json, pathlib, statistics, time
from datetime import datetime, timedelta, timezone
from leadflow.actions import SimulatedChannel
from leadflow.config import Config
from leadflow.db import DB
from leadflow.llm import load_llm
from leadflow.pipeline import process_event, sweep_timeouts

ROOT = pathlib.Path(__file__).resolve().parent
CLASSES = ["hot", "warm", "cold"]


def bucket(d):
    return None if d is None else "<=30d" if d <= 30 else "<=90d" if d <= 90 else ">90d"


def run_variant(spec, cases, cfg):
    llm = load_llm(spec)
    t = [datetime(2026, 1, 1, tzinfo=timezone.utc)]
    db = DB(":memory:", clock=lambda: t[0], error_file="/tmp/eval_error_queue.jsonl")
    ch = SimulatedChannel()
    rows, lat, tin, tout, fails = [], [], 0, 0, 0
    for c in cases:
        lead_ids, outcomes = [], []
        for ev in c["events"]:
            t0 = time.perf_counter()
            o = process_event(db, ev, llm, cfg, ch)
            lat.append(time.perf_counter() - t0)
            tin += o.get("in_tokens", 0); tout += o.get("out_tokens", 0)
            lead_ids.append(o.get("lead_id")); outcomes.append(o.get("outcome"))
        rows.append({"case": c, "lead_ids": lead_ids, "outcomes": outcomes})
    t[0] += timedelta(hours=cfg.clarify_timeout_hours + 1)    # simulate "no reply" to clarifying questions
    sweep_timeouts(db, cfg)

    results, all_ids = [], []
    for r in rows:
        c = r["case"]
        lid = r["lead_ids"][-1]
        lead = db.one("SELECT * FROM leads WHERE id=?", (lid,))
        ex = json.loads(lead["extracted"]) if lead["extracted"] else {}
        got = {"budget_inr": ex.get("budget_inr"), "timeline_bucket": bucket(ex.get("timeline_days") if ex.get("timeline_days") is not None else (7 if ex.get("urgency") == "urgent" else None)),
               "decision_maker": ex.get("decision_maker"), "need_category": ex.get("need_category")}
        field_hits = {k: got.get(k) == v for k, v in c["expected_fields"].items()}
        msgs = db.one("SELECT COUNT(*) n FROM messages WHERE lead_id=?", (lid,))["n"]
        distinct = len({i for i in r["lead_ids"] if i})
        e = c["expect"]
        dup_ok = None
        if "leads" in e:
            dup_ok = distinct == e["leads"] and msgs <= e["messages_max"] and \
                sum(o == "duplicate_event" for o in r["outcomes"]) == e.get("duplicate_events", 0)
        elif "messages_max" in e:
            dup_ok = msgs <= e["messages_max"]
        all_ids.append(lid)
        results.append({"id": c["id"], "category": c["category"], "label": c["label"], "pred": lead["score"],
                        "confidence": lead["confidence"], "expected_route": c["expected_route"], "route": lead["last_action"],
                        "status": lead["status"], "route_code": json.loads(lead["signals"] or "{}").get("route_code"),
                        "fields": field_hits, "dup_ok": dup_ok, "messages": msgs, "reason": lead["reason"]})
    false_merge = len(all_ids) != len(set(all_ids))
    n = len(results)
    cm = {a: {b: sum(r["label"] == a and r["pred"] == b for r in results) for b in CLASSES} for a in CLASSES}
    per = {}
    for k in CLASSES:
        tp = cm[k][k]; fp = sum(cm[a][k] for a in CLASSES if a != k); fn = sum(cm[k][b] for b in CLASSES if b != k)
        per[k] = {"precision": round(tp / (tp + fp), 3) if tp + fp else None, "recall": round(tp / (tp + fn), 3) if tp + fn else None}
    hot = [r for r in results if r["label"] == "hot"]
    fh = [v for r in results for v in r["fields"].values()]
    dups = [r["dup_ok"] for r in results if r["dup_ok"] is not None]
    cost = (tin * cfg.price_in_per_mtok + tout * cfg.price_out_per_mtok) / 1e6
    lat_s = sorted(lat)
    summary = {
        "variant": spec, "n_leads": n, "n_events": len(lat),
        "score_accuracy": round(sum(r["label"] == r["pred"] for r in results) / n, 3),
        "hot_recall": per["hot"]["recall"], "hot_precision": per["hot"]["precision"],
        "hot_capture_rate": round(sum(r["route"] in ("book_meeting", "human_review") for r in hot) / len(hot), 3),
        "routing_correctness": round(sum(r["route"] == r["expected_route"] for r in results) / n, 3),
        "field_extraction_accuracy": round(sum(fh) / len(fh), 3),
        "duplicate_handling_correctness": round(sum(dups) / len(dups), 3) if dups else None,
        "false_merges": false_merge,
        "latency_ms_avg": round(1000 * statistics.mean(lat), 1), "latency_ms_p95": round(1000 * lat_s[int(0.95 * (len(lat_s) - 1))], 1),
        "cost_usd_per_lead": round(cost / n, 5), "tokens_in": tin, "tokens_out": tout,
        "confusion_matrix": cm, "per_class": per,
        "human_review_rate": round(sum(r["route"] == "human_review" for r in results) / n, 3),
    }
    return {"summary": summary, "results": results}


def md_report(runs):
    L = ["# Evaluation report (auto-generated)\n", f"Dataset: {runs[0]['summary']['n_leads']} labelled synthetic leads, "
         f"{runs[0]['summary']['n_events']} webhook events.\n", "## Variant comparison\n",
         "| Variant | Score acc. | Hot recall | Hot capture | Routing | Field acc. | Dup | Human-review | Latency avg/p95 ms | $/lead |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        s = r["summary"]
        L.append(f"| {s['variant']} | {s['score_accuracy']} | {s['hot_recall']} | {s['hot_capture_rate']} | {s['routing_correctness']} | "
                 f"{s['field_extraction_accuracy']} | {s['duplicate_handling_correctness']} | {s['human_review_rate']} | "
                 f"{s['latency_ms_avg']}/{s['latency_ms_p95']} | {s['cost_usd_per_lead']} |")
    for r in runs:
        s = r["summary"]
        L += [f"\n## {s['variant']}\n", "Confusion matrix (rows = label, cols = predicted):\n", "| label \\ pred | hot | warm | cold |", "|---|---|---|---|"]
        for a in CLASSES:
            L.append(f"| {a} | " + " | ".join(str(s['confusion_matrix'][a][b]) for b in CLASSES) + " |")
        L += ["", "| class | precision | recall |", "|---|---|---|"] + [f"| {k} | {v['precision']} | {v['recall']} |" for k, v in s["per_class"].items()]
        L += ["", "Failures (score or route differs from label):\n", "| id | label→pred | conf | expected route → got | why |", "|---|---|---|---|---|"]
        for x in r["results"]:
            if x["label"] != x["pred"] or x["route"] != x["expected_route"]:
                L.append(f"| {x['id']} | {x['label']}→{x['pred']} | {x['confidence']} | {x['expected_route']} → {x['route']} | {x['reason']} ({x['route_code']}) |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", nargs="+", default=["rules-v1", "rules-v2"])
    args = ap.parse_args()
    cases = [json.loads(l) for l in (ROOT / "dataset.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    out = ROOT.parent / "results"; out.mkdir(exist_ok=True)
    runs = []
    for v in args.variants:
        r = run_variant(v, cases, Config())
        (out / (v.replace(":", "_").replace("/", "_") + ".json")).write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
        runs.append(r); print(v, json.dumps({k: r["summary"][k] for k in ("score_accuracy", "hot_recall", "hot_capture_rate", "routing_correctness", "field_extraction_accuracy", "duplicate_handling_correctness")}))
    (out / "report.md").write_text(md_report(runs), encoding="utf-8")
    print("wrote", out / "report.md")


