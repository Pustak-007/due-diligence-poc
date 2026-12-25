"""Deterministic checks. No model output is trusted here: numbers arrive as printed strings and Python does the arithmetic.
Each check returns pass, fail or cannot_check (a needed field was not extracted)."""
import re
from datetime import date

def number(s):
    """'1,234' -> 1234.0, '(1,234)' -> -1234.0"""
    if s is None: return None
    m = re.search(r"\(?-?[\d,]*\.?\d+\)?", str(s))
    if not m or not re.search(r"\d", m[0]): return None
    v = float(re.sub(r"[(),\-]", "", m[0])); return -v if m[0].startswith(("(", "-")) else v

def scale(unit):
    u = (unit or "").lower()
    if "million" in u or re.search(r"\bm\b|\bmn\b", u): return 1e6
    if "000" in u or "thousand" in u: return 1e3
    return 1.0 if u else None

def to_date(s):
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", str(s or ""))
    try: return date(int(m[1]), int(m[2]), int(m[3])) if m else None
    except ValueError: return None

def names(v): return {" ".join(str(x).lower().split()) for x in v} if isinstance(v, list) and v else None

AML = "HKMA AML/CFT Guideline for AIs (May 2023)"
INFO = {  # id: (title, source, severity)
 "F1": ("Gross profit = revenue - cost of sales", "arithmetic", "query"), "F2": ("Profit before tax = gross profit - operating expenses - finance costs", "arithmetic", "query"),
 "F3": ("Net profit = profit before tax - tax", "arithmetic", "query"), "F4": ("Total assets = non-current + current assets", "arithmetic", "query"),
 "F5": ("Total liabilities = current + non-current liabilities", "arithmetic", "query"), "F6": ("Assets = liabilities + equity", "arithmetic", "escalate"),
 "F7": ("Opening cash + movement = closing cash", "arithmetic", "query"), "F8": ("Closing cash agrees with the balance sheet", "arithmetic", "query"),
 "F9": ("Retained earnings roll forward", "arithmetic", "query"),
 "V1": ("Revenue on the form agrees with the accounts (within 2%)", "house rule", "escalate"), "V2": ("Shareholdings add up to 100%", "house rule", "query"),
 "V3": ("Every holder of more than 25% is declared as a beneficial owner", f"{AML} para 4.4.6 and 4.4.9", "escalate"), "V4": ("Directors on the form match the accounts", "house rule", "query"),
 "V5": ("Registration number, date and name are given", f"{AML} para 4.3.6", "query"), "V6": ("Audit opinion is unmodified", "house rule", "escalate"),
 "V7": ("No going concern uncertainty", "house rule", "escalate"), "V8": ("Accounts are no more than 18 months old", "house rule", "query"),
 "V9": ("Business registration is valid on the application date", "house rule", "query"), "V10": ("Related-party answer agrees with the notes", "house rule", "escalate"),
 "V11": ("Current ratio is at least 1.0", "house rule", "query")}

def run_checks(x):
    """x: extracted fields. Returns {check id: {"result", "detail"}}"""
    n = {k: number(x.get(k)) for k in ("revenue cost_of_sales gross_profit operating_expenses finance_costs profit_before_tax tax net_profit non_current_assets cash current_assets total_assets current_liabilities non_current_liabilities total_liabilities equity opening_cash net_cash_change closing_cash opening_retained dividends closing_retained").split()}
    out = {}
    printed = [str(x.get(k)) for k in n if x.get(k)]; tol = 0.15 if any(re.search(r"\.\d", s) for s in printed) else 1.5   # rounding in the printed figures
    def put(i, ok, detail): out[i] = dict(result="cannot_check" if ok is None else "pass" if ok else "fail", detail=detail)
    def calc(i, need, fn, target):
        if any(n[k] is None for k in need + [target]): return put(i, None, "missing: " + ", ".join(k for k in need + [target] if n[k] is None))
        want = fn(*[n[k] for k in need]); put(i, abs(want - n[target]) <= tol, f"calculated {want:,.1f}, stated {n[target]:,.1f}")
    calc("F1", ["revenue", "cost_of_sales"], lambda a, b: a - abs(b), "gross_profit")
    calc("F2", ["gross_profit", "operating_expenses", "finance_costs"], lambda a, b, c: a - abs(b) - abs(c), "profit_before_tax")
    calc("F3", ["profit_before_tax", "tax"], lambda a, b: a - b, "net_profit"); calc("F4", ["non_current_assets", "current_assets"], lambda a, b: a + b, "total_assets")
    calc("F5", ["current_liabilities", "non_current_liabilities"], lambda a, b: a + b, "total_liabilities"); calc("F6", ["total_liabilities", "equity"], lambda a, b: a + b, "total_assets")
    calc("F7", ["opening_cash", "net_cash_change"], lambda a, b: a + b, "closing_cash"); calc("F8", ["cash"], lambda a: a, "closing_cash")
    calc("F9", ["opening_retained", "net_profit", "dividends"], lambda a, b, c: a + b - abs(c), "closing_retained")
    form, u, dr = number(x.get("declared_revenue")), scale(x.get("currency_unit")), str(x.get("declared_revenue") or "")
    if None in (form, u, n["revenue"]): put("V1", None, "missing revenue or unit")
    else:
        form *= scale(dr.replace(",", "")) if "million" in dr.lower() else 1; acc = n["revenue"] * u
        put("V1", abs(form - acc) <= 0.02 * abs(acc), f"form HK${form:,.0f}, accounts HK${acc:,.0f}")
    ow = [(o.get("name"), number(o.get("percent"))) for o in x.get("owners") or [] if isinstance(o, dict)]; ok_ow = ow and all(a and b is not None for a, b in ow)
    put("V2", None if not ok_ow else abs(sum(b for _, b in ow) - 100) <= 0.5, f"total {sum(b or 0 for _, b in ow):g}%")
    bo = names(x.get("beneficial_owners")); big = [a for a, b in ow if b is not None and b > 25]
    miss = [a for a in big if bo is not None and " ".join(a.lower().split()) not in bo] if ok_ow else []
    put("V3", None if not ok_ow or bo is None else not miss, "not declared: " + ", ".join(miss) if miss else f"{len(big)} holder(s) above 25%")
    a, b = names(x.get("directors_form")), names(x.get("directors_accounts")); put("V4", None if a is None or b is None else a == b, "differ on: " + ", ".join(sorted(a ^ b)) if a and b and a != b else "same names")
    gaps = [k for k in ("company_name", "registration_number", "incorporation_date") if not x.get(k)]; put("V5", not gaps, "missing: " + ", ".join(gaps) if gaps else "all given")
    op, gc = x.get("audit_opinion"), x.get("going_concern_doubt"); put("V6", None if not op else op == "unmodified", str(op)); put("V7", None if gc not in ("Yes", "No") else gc == "No", f"doubt stated: {gc}")
    app, ye, br = (to_date(x.get(k)) for k in ("application_date", "year_end", "br_valid_until"))
    months = (app.year - ye.year) * 12 + app.month - ye.month if app and ye else None
    put("V8", None if months is None else months <= 18, f"{months} months"); put("V9", None if not (app and br) else br >= app, f"valid until {br}")
    f, m = x.get("related_party_declared"), x.get("related_party_in_notes"); put("V10", None if f not in ("Yes", "No") or m not in ("Yes", "No") else f == m, f"form {f}, notes {m}")
    ca, cl = n["current_assets"], n["current_liabilities"]; put("V11", None if ca is None or not cl else ca / cl >= 1, f"ratio {ca/cl:.2f}" if ca is not None and cl else "missing")
    return out

def route(results):
    """Routing for a human officer. The tool never approves or declines."""
    bad = [i for i, r in results.items() if r["result"] == "fail"]; blank = [i for i, r in results.items() if r["result"] == "cannot_check"]
    if any(INFO[i][2] == "escalate" for i in bad): return "Escalate to senior reviewer"
    if bad: return "Query applicant"
    return "Manual completion needed" if blank else "Ready for officer review"
