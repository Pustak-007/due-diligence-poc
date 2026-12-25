"""PDF pack -> three extraction prompts -> grounding check -> deterministic checks -> routing -> SQLite."""
import json, pathlib, re, sqlite3
import pdfplumber
from .checks import INFO, route, run_checks
PROMPTS = pathlib.Path(__file__).parent.parent / "prompts"
FORM = "company_name registration_number incorporation_date application_date br_valid_until declared_revenue owners beneficial_owners directors_form related_party_declared".split()
FIGURES = "currency_unit year_end revenue cost_of_sales gross_profit operating_expenses finance_costs profit_before_tax tax net_profit non_current_assets cash current_assets total_assets current_liabilities non_current_liabilities total_liabilities equity opening_cash net_cash_change closing_cash opening_retained dividends closing_retained".split()
NOTES = "directors_accounts related_party_in_notes going_concern_doubt audit_opinion audit_date".split()
JUDGED = {"related_party_in_notes", "going_concern_doubt", "audit_opinion"}    # labels, checked through the quoted basis
FIELDS = FORM + FIGURES + NOTES
flat = lambda s: " ".join(str(s).lower().split())

def read_pack(path):
    """Text of the three sections. A page belongs to a section by its heading, so extra pages are fine."""
    out = {"form": "", "statements": "", "notes": ""}; cur = "form"
    with pdfplumber.open(path) as pdf:
        for p in pdf.pages:
            t = "\n".join(l for l in (p.extract_text() or "").splitlines() if not l.startswith("Fictional sample document"))
            if re.search(r"^Statement of (profit|financial)", t, re.M): cur = "statements"
            if re.search(r"^Notes and auditor", t, re.M): cur = "notes"
            out[cur] += t + "\n"
    return out

def on_page(value, text):
    """True if the value is printed on the page as a whole token (12 does not match 1,312)."""
    v = flat(value); return bool(v) and re.search(rf"(?<![\w,.]){re.escape(v)}(?![\w]|[,.]\d)", flat(text)) is not None

def ground(fields, basis, text):
    """Drops every extracted value that cannot be found in the document. Returns (kept, rejected)."""
    kept, bad = {}, []
    for k, v in fields.items():
        if v in (None, "", []): kept[k] = None; continue
        if k == "owners": ok = isinstance(v, list) and all(isinstance(o, dict) and on_page(o.get("name"), text) and on_page(str(o.get("percent")).rstrip("% ") , text.replace("%", " ")) for o in v)
        elif isinstance(v, list): ok = all(on_page(i, text) for i in v)
        elif k in JUDGED: ok = len(flat(basis.get(k, "")).split()) >= 3 and flat(basis[k]).strip(". ") in flat(text)
        else: ok = on_page(v, text)
        kept[k] = v if ok else None
        if not ok: bad.append(k)
    return kept, bad

def extract(llm, pack):
    out, rejected = {}, []
    for section, keys in (("form", FORM), ("statements", FIGURES), ("notes", NOTES)):
        p = (PROMPTS / f"{section}.txt").read_text(encoding="utf-8").format(text=pack[section])
        def once(q):
            raw = llm.ask_json(q) or {}; b = raw.get("basis"); return ground({k: raw.get(k) for k in keys}, b if isinstance(b, dict) else {}, pack[section])
        kept, bad = once(p)
        if bad:   # one retry that names the values which were not on the page
            again, _ = once(p + f"\n\nThese values were not found in the text: {', '.join(bad)}. Copy them exactly as printed or answer null.\n")
            for k in bad: kept[k] = again.get(k)
            rejected += [k for k in bad if kept[k] is None]
        out.update(kept)
    return out, rejected

def review(llm, path):
    pack = read_pack(path); x, rejected = extract(llm, pack); r = run_checks(x)
    return dict(pack=pathlib.Path(path).stem, fields=x, rejected=rejected, checks=r, route=route(r))

def save(db, reviews, model):
    """Audit trail: one row per run of a pack, per extracted field and per check."""
    con = sqlite3.connect(db); con.executescript("""
      CREATE TABLE IF NOT EXISTS review(id INTEGER PRIMARY KEY, pack TEXT, model TEXT, route TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP);
      CREATE TABLE IF NOT EXISTS field(review_id INTEGER REFERENCES review(id), name TEXT, value TEXT, grounded INTEGER);
      CREATE TABLE IF NOT EXISTS result(review_id INTEGER REFERENCES review(id), check_id TEXT, title TEXT, source TEXT, result TEXT, detail TEXT);""")
    for v in reviews:
        i = con.execute("INSERT INTO review(pack, model, route) VALUES (?,?,?)", (v["pack"], model, v["route"])).lastrowid
        con.executemany("INSERT INTO field VALUES (?,?,?,?)", [(i, k, json.dumps(x), int(k not in v["rejected"])) for k, x in v["fields"].items()])
        con.executemany("INSERT INTO result VALUES (?,?,?,?,?,?)", [(i, c, INFO[c][0], INFO[c][1], r["result"], r["detail"]) for c, r in v["checks"].items()])
    con.commit(); con.close()
