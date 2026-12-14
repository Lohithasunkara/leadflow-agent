"""Rebuild results/report.md from ALL results/*.json (so separate runs end up in one comparison table).
   python -m eval.make_report"""
import json, pathlib
from eval.run_eval import md_report

out = pathlib.Path(__file__).resolve().parent.parent / "results"
order = lambda p: (0 if p.name.startswith("rules") else 1, p.name)
runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out.glob("*.json"), key=order)]
(out / "report.md").write_text(md_report(runs), encoding="utf-8")
print("report built from:", [r["summary"]["variant"] for r in runs])
