# Demo walkthrough (about five minutes)

Open `docs/index.html` in a browser. It shows saved results, so it works offline. All companies are fictional.

**1. The problem.** "Every application pack says the same things in different words. Officers spend their time finding numbers before they can judge anything."

**2. A clean file.** Select *Lotus Grid Trading*. All 20 checks pass, and the route is "Ready for officer review". Point out that it does not say "approved".

**3. Numbers that do not add up.** Select *Marble Quay Logistics*. F6 fails: liabilities plus equity come to 95,600 but total assets are 94,100. V1 fails: the form says HK$152.0 million and the accounts say HK$131.5 million. "The model alone missed the balance sheet error. The Python check caught it."

**4. A hidden owner.** Select *Tern Bay Foods*. Dorian Fenwick holds 30% but is not declared (V3). Ivo Larkspur holds exactly 25%, which is not more than 25%, so he is not flagged. These accounts say "Turnover", not "Revenue", and the model still found the figure.

**5. A form that contradicts the notes.** Select *Juniper Vale Health*. The form says there are no related-party dealings. The notes describe a HK$12.5 million loan to a director's company (V10).

**6. Trust.** Scroll to "Extracted facts". Each value had to be present in the PDF text, or it was thrown out. Every fact and result also goes into SQLite.

**7. Limits.** "This was tested on eight files we made ourselves. Real files are messier. The next step is a shadow run on past files, as described in the playbook."

## Likely questions
- **Does it replace officers?** No. It never approves or declines.
- **How much time does it save?** Not measured. The solution guide has a worksheet for a pilot.
- **Can it read scans?** Not yet. It needs an OCR step.
