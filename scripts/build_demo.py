"""Builds docs/index.html from runs/results.json. No model calls."""
import html, json, pathlib, sys
root = pathlib.Path(__file__).parent.parent; sys.path.insert(0, str(root))
from ddpoc.checks import INFO
r = json.loads((root / "runs/results.json").read_text()); t = (root / "ddpoc/page.html").read_text(encoding="utf-8")
(root / "docs/index.html").write_text(t.replace("{{MODEL}}", html.escape(r["model"])).replace("{{DATES}}", ", ".join(r["dates"])).replace("{{DATA}}", json.dumps({"reviews": r["reviews"], "info": INFO}).replace("</", "<\\/")), encoding="utf-8")
