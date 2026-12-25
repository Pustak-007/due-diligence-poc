"""Fixed-label parser with no LLM. It knows one common set of labels, as a first in-house script would."""
import re
LABELS = {"revenue": "Revenue", "cost_of_sales": "Cost of sales", "gross_profit": "Gross profit", "operating_expenses": "Operating expenses", "finance_costs": "Finance costs", "profit_before_tax": "Profit before tax", "tax": "Income tax", "net_profit": "Profit for the year", "non_current_assets": "Total non-current assets", "cash": "Cash and cash equivalents", "current_assets": "Total current assets", "total_assets": "Total assets", "current_liabilities": "Total current liabilities", "non_current_liabilities": "Total non-current liabilities", "total_liabilities": "Total liabilities", "equity": "Total equity", "opening_cash": "Cash at beginning of year", "net_cash_change": "Net increase in cash", "closing_cash": "Cash at end of year", "opening_retained": "Retained earnings brought forward", "dividends": "Dividends paid", "closing_retained": "Retained earnings carried forward"}
def parse(pack):
    f, s, n = pack["form"], pack["statements"], pack["notes"]
    g = lambda pat, t: (m := re.search(pat, t, re.M)) and m[1].strip() or None
    x = {k: g(rf"^{re.escape(l)} (\(?[\d,.]+\)?)$", s) for k, l in LABELS.items()}
    li = lambda v: [i.strip() for i in v.split(";")] if v else None
    x.update(company_name=f.splitlines()[0].strip(), registration_number=g(r"^Company registration number: (F-\d+)", f), incorporation_date=g(r"incorporation: (\S+?),", f), application_date=g(r"^Application date: (\S+)", f), br_valid_until=g(r"valid until: (\S+)", f),
             declared_revenue=g(r"stated by applicant: (.+)$", f), owners=[{"name": a, "percent": b} for a, b in re.findall(r"^(.+?) (\d+(?:\.\d+)?)%$", f, re.M)] or None, beneficial_owners=li(g(r"^Beneficial owners declared by applicant: (.+)$", f)), directors_form=li(g(r"^Directors listed by applicant: (.+)$", f)),
             related_party_declared=g(r"related parties\? (Yes|No)", f), currency_unit=g(r"^Year ended \S+ (.+)$", s), year_end=g(r"^Year ended (\S+)", s), directors_accounts=(lambda v: re.split(r" and ", v) if v else None)(g(r"during the year were ([^.]+)\.", " ".join(n.split()))),
             related_party_in_notes="No" if "no transactions with related parties" in " ".join(n.split()) else "Yes", going_concern_doubt="Yes" if "material uncertainty" in " ".join(n.split()) else "No", audit_opinion="qualified" if "Qualified opinion" in n else "unmodified", audit_date=g(r"Report dated (\d{4}-\d{2}-\d{2})", n))
    return x
