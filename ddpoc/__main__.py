"""python -m ddpoc samples/marble_quay.pdf --provider recorded --db reviews.db"""
import argparse, pathlib
from .checks import INFO
from .llm import make
from .pipeline import review, save
root = pathlib.Path(__file__).parent.parent
ap = argparse.ArgumentParser(prog="ddpoc"); ap.add_argument("pdf", nargs="+"); ap.add_argument("--provider", default="recorded", choices=["gemini", "local", "recorded"]); ap.add_argument("--model"); ap.add_argument("--db"); a = ap.parse_args()
llm = make(a.provider, a.model, root / "runs/llm_record.jsonl"); out = [review(llm, p) for p in a.pdf]
for v in out:
    print(f"\n{v['fields']['company_name']}: {v['route']}")
    for i, r in v["checks"].items():
        if r["result"] != "pass": print(f"  {i:4}{r['result']:13}{INFO[i][0]} ({r['detail']})")
print(f"\n{llm.live_calls} live and {llm.replayed} replayed calls")
if a.db: save(a.db, out, llm.model)
