"""python -m leadflow.cli samples/*.json [--model rules-v2|anthropic:<model>:extract_v2] [--db leadflow.db]"""
import argparse, json
from .actions import SimulatedChannel
from .config import Config
from .db import DB
from .llm import load_llm
from .pipeline import process_event

ap = argparse.ArgumentParser()
ap.add_argument("files", nargs="+"); ap.add_argument("--model", default="rules-v2"); ap.add_argument("--db", default=":memory:")
a = ap.parse_args()
db, llm, cfg, ch = DB(a.db), load_llm(a.model), Config(), SimulatedChannel()
for f in a.files:
    r = process_event(db, json.load(open(f, encoding="utf-8-sig")), llm, cfg, ch)
    print(f"{f}: {json.dumps({k: r.get(k) for k in ('outcome','score','confidence','route','route_code','status')})}")
for m in ch.sent:
    print(f"  -> [{m['via']}] {m['body']}")

