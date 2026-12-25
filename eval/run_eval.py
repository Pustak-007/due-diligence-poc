"""Compares three ways to vet the sample packs. `python eval/run_eval.py` replays the committed real run; add --provider gemini for a live one."""
import argparse, json, pathlib, sys, time
root = pathlib.Path(__file__).parent.parent; sys.path.insert(0, str(root))
from ddpoc import baseline
from ddpoc.checks import INFO, number, run_checks
from ddpoc.llm import make
from ddpoc.pipeline import FIELDS, FIGURES, PROMPTS, read_pack, review, save
DEV = ["lotus_grid", "marble_quay", "tern_bay"]

def same(k, a, b):
    """Field match: numbers by value, dates and text by normalised text, lists without order."""
    if not a or not b: return not a and not b
    if k == "owners": return {(o["name"].lower(), number(o["percent"])) for o in a} == {(o["name"].lower(), number(o["percent"])) for o in b}
    if isinstance(b, list): return {str(i).lower().strip() for i in a} == {str(i).lower().strip() for i in b}
    if k in FIGURES[2:]: return number(a) == number(b)
    return " ".join(str(a).lower().split()) == " ".join(str(b).lower().split())

def tally(results, key):
    """Flagged = fail. A check that could not run is counted apart and is not a detection."""
    t = dict(tp=0, fp=0, fn=0, tn=0, cannot_check=0, packs_exact=0)
    for p, r in results.items():
        d = set(key[p]["defects"]); flagged = {i for i in INFO if r.get(i) == "fail"}; t["cannot_check"] += sum(r.get(i) not in ("pass", "fail") for i in INFO)
        t["tp"] += len(flagged & d); t["fp"] += len(flagged - d); t["fn"] += len(d - flagged); t["tn"] += len(set(INFO) - flagged - d); t["packs_exact"] += flagged == d and all(r.get(i) in ("pass", "fail") for i in INFO)
    t["precision"] = t["tp"] / (t["tp"] + t["fp"]) if t["tp"] + t["fp"] else None; t["recall"] = t["tp"] / (t["tp"] + t["fn"]) if t["tp"] + t["fn"] else None
    return t

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--provider", default="recorded"); ap.add_argument("--model"); ap.add_argument("--packs", choices=["dev", "all"], default="all"); ap.add_argument("--out", default=str(root / "runs/results.json")); a = ap.parse_args()
    key = json.loads((root / "eval/answer_key.json").read_text()); ids = DEV if a.packs == "dev" else list(key)
    llm = make(a.provider, a.model, root / "runs/llm_record.jsonl"); reviews, chk, fld = {}, {"fixed-label parser": {}, "LLM only": {}, "LLM + Python checks": {}}, {"fixed-label parser": {}, "LLM + Python checks": {}}
    lines = "\n".join(f"{i}: {v[0]}" for i, v in INFO.items()); t0 = time.time()
    for p in ids:
        path = root / f"samples/{p}.pdf"; pack = read_pack(path); b = baseline.parse(pack); v = reviews[p] = review(llm, path)
        chk["fixed-label parser"][p] = {i: r["result"] for i, r in run_checks(b).items()}; chk["LLM + Python checks"][p] = {i: r["result"] for i, r in v["checks"].items()}
        got = (llm.ask_json((PROMPTS / "llm_only.txt").read_text(encoding="utf-8").format(checks=lines, text="\n".join(pack.values()))) or {}).get("results") or {}
        chk["LLM only"][p] = {i: str(got.get(i, "")).lower() for i in INFO}
        for n, x in (("fixed-label parser", b), ("LLM + Python checks", v["fields"])): fld[n][p] = {k: same(k, x.get(k), key[p]["fields"].get(k)) for k in FIELDS}
    out = {"model": llm.model, "served_by": sorted({r["served_by"] for r in llm.cache.values()}), "dates": sorted({r["date"] for r in llm.cache.values()}), "recorded_calls": len(llm.cache), "splits": {}, "checks": chk, "reviews": reviews}
    for s, g in {"dev": [p for p in ids if p in DEV], "test": [p for p in ids if p not in DEV]}.items():
        if not g: continue
        out["splits"][s] = {n: {**tally({p: c[p] for p in g}, key), **({"fields_right": sum(sum(fld[n][p].values()) for p in g), "fields": len(g) * len(FIELDS)} if n in fld else {})} for n, c in chk.items()}
        print(f"\n{s}: {len(g)} packs, {len(g)*len(INFO)} checks, {sum(len(key[p]['defects']) for p in g)} seeded defects, model {llm.model}")
        for n, t in out["splits"][s].items(): print(f"  {n:20} caught {t['tp']}/{t['tp']+t['fn']}, false alarms {t['fp']}, could not check {t['cannot_check']}, packs exact {t['packs_exact']}/{len(g)}" + (f", fields right {t['fields_right']}/{t['fields']}" if "fields" in t else ""))
    out["wrong_fields"] = {p: [k for k, ok in f.items() if not ok] for p, f in fld["LLM + Python checks"].items()}
    pathlib.Path(a.out).write_text(json.dumps(out, indent=1)); print(f"\nlive calls {llm.live_calls}, replayed {llm.replayed}, {time.time()-t0:.0f}s")
    db = root / "runs/reviews.db"; db.unlink(missing_ok=True); save(db, reviews.values(), llm.model)
if __name__ == "__main__": main()
