# Due diligence proof of concept

Reads a business application pack (PDF), pulls out the facts with a language model, checks them with plain Python, and routes the file to a person. All companies, people and numbers in this repo are fictional.

![Demo page showing a file that failed two checks](docs/demo.png)

**The idea:** the model only copies facts. Every value must be found in the PDF text or it is dropped. Python does all arithmetic, dates and thresholds. The tool never approves or declines.

```
PDF -> form / statements / notes -> 3 extraction prompts -> is it on the page? -> 20 checks -> route -> SQLite
```

## Results
Real run of `gemini-3.1-flash-lite` (Google Gemini API, free tier) on 25 December 2026, 33 saved calls. Prompts and checks were fixed on three packs, then tested once on five others.

Held-out test: 5 packs, 100 checks, 12 seeded defects.

| Method | Defects caught | False alarms | Checks it could not run | Packs fully right |
|---|---|---|---|---|
| Fixed-label parser + Python checks | 10 of 12 | 0 | 33 | 2 of 5 |
| Model decides every check itself | 10 of 12 | 4 | 0 | 1 of 5 |
| **Model extracts, Python checks** | **12 of 12** | **0** | **0** | **5 of 5** |

Extraction got 195 of 195 fields right on the held-out packs. The fixed-label parser got 129, because three packs use other words, such as "Turnover" for "Revenue". The model on its own made mistakes on retained earnings, a 25% ownership limit, the age of the accounts and a current ratio.

**Read these numbers with care.** The packs are short, clean and made by the same author as the code. A perfect score here shows that the design works, not that it would be perfect on real files.

## Try it
```bash
pip install -r requirements.txt
python -m pytest                                  # 29 tests
python -m ddpoc samples/marble_quay.pdf           # replays the saved real run, no key needed
python eval/run_eval.py                           # rebuilds the results table from saved responses
```
Open `docs/index.html` for the demo page.

For new files, use a live model:
```bash
export GEMINI_API_KEY=...                         # never commit a key
python -m ddpoc my_pack.pdf --provider gemini --db reviews.db
LOCAL_GGUF=model.gguf python -m ddpoc my_pack.pdf --provider local     # needs llama-cpp-python; not evaluated here
```
Do not send real customer files to a free API tier. The provider may use them.

## What is inside
| Path | What it is |
|---|---|
| `ddpoc/pipeline.py` | Reading, extraction, the on-the-page check, SQLite audit trail |
| `ddpoc/checks.py` | The 20 checks and the routing rule |
| `ddpoc/llm.py` | Gemini, local and recorded providers |
| `prompts/` | Prompt templates |
| `scripts/make_samples.py` | Makes the eight packs and their answer key |
| `docs/SOLUTION_GUIDE.md` | What it does, for compliance, audit and commercial readers |
| `docs/ONBOARDING_PLAYBOOK.md` | Four-step pilot plan with exit tests |
| `docs/DEMO_WALKTHROUGH.md` | Five-minute demo script |

## Limits
- Text PDFs only, with sections under known headings. There is no OCR.
- Direct shareholdings only. No registry, sanctions or identity checks.
- The on-the-page check proves that a value is printed, not that it was matched to the right field.
- "House rule" thresholds are examples. Two checks cite the HKMA AML/CFT Guideline. This is not legal advice.
- No time or cost saving was measured.

Built by Pustak Poudel with AI tools (Claude Code), which wrote much of the code, samples and documents. MIT licence.
