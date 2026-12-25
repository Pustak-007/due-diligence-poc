# Onboarding playbook

A four-step pilot for a new team. Each step has an exit test. Do not move on until it passes.

## 1. Scope (compliance lead, business owner)
- [ ] Pick one document type and one team.
- [ ] Agree which of the 20 checks apply, and set the house-rule thresholds in `ddpoc/checks.py`.
- [ ] Decide which failures escalate.
- [ ] Get data protection approval for the model provider. Free API tiers may use prompts to improve the provider's products, so never send customer files to one.

**Exit test:** a signed list of checks, thresholds and routes.

## 2. Set up (engineer)
- [ ] Install, then run `python -m pytest`.
- [ ] Set the model provider and key as an environment variable. Never put a key in a file that is committed.
- [ ] Run `python -m ddpoc samples/marble_quay.pdf` and confirm that F6 and V1 fail.

**Exit test:** tests pass and the sample routes to "Escalate to senior reviewer".

## 3. Shadow run (two officers, engineer)
- [ ] Take past files that are approved for use and already decided. Hide the outcome.
- [ ] Two officers write the expected facts and failures before seeing the tool's output.
- [ ] Run the tool and compare field by field, then check by check.
- [ ] Sort each miss: text not read, wrong field, wrong rule, or officer error.
- [ ] Fix, then test on files that were not used for fixing.

**Exit test:** the team's own limits for missed defects and false alarms, agreed in step 1, are met on unseen files.

## 4. Live with a person in charge (operations)
- [ ] Officers see the tool's result next to the PDF and confirm every failed check.
- [ ] Sample passed files each week and check them by hand.
- [ ] Log overrides with a reason and review them each month.
- [ ] Rerun the evaluation whenever the model, a prompt or a check changes.

**Stop rule:** pause if a serious defect passes unnoticed, and go back to step 3.

## Common problems
| Sign | Likely cause | What to do |
|---|---|---|
| Many facts blank | Scanned PDF | Add OCR, or key in by hand |
| One label always blank | New wording | Add an example to the prompt, rerun the evaluation |
| F checks fail by a tiny amount | Rounding in the accounts | Review the tolerance in `run_checks` |
| V1 fails by 1,000 times | Unit misread | Check `currency_unit` in the extracted facts |
