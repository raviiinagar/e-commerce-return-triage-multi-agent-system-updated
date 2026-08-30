# Submission Checklist — Return Triage (Flipkart GRiD 8.0)

Live system: **https://return-triage-772989855507.asia-south1.run.app**

Suggested Google Drive folder layout and what goes in each. ✅ = ready now · ⚙️ = needs one action from you.

| # | Required deliverable | File to upload | Status |
|---|----------------------|----------------|--------|
| 1 | **Working Pipeline** — backend/script that processes a batch of mock returns → structured decisions | `return-triage-cloud-run-v2.zip` (in `outputs/`) **or** your GitHub link, **plus** the live Cloud Run URL above | ✅ / choose zip or GitHub |
| 2 | **Justification Log** — reasoning chain per case before the verdict | `GRiD8_ReturnTriage_Justification_Log.docx` (+ zip of `outputs/`) | ✅ built from 50 real batch runs |
| 3 | **Performance Evaluation** — Precision/Recall vs labelled Fraud/Legitimate | `PERFORMANCE_REPORT.docx` | ✅ current |
| 4 | **Failure Analysis** — edge cases + quantified false-positive risk | `FAILURE_ANALYSIS.docx` | ✅ current |
| 5 | **Design Document** | `GRiD8_ReturnTriage_Design_Doc.docx` | ✅ new |
| 6 | **Presentation + Demo recording** | `GRiD8_ReturnTriage_Deck.pptx` + your screen recording of the 5 scenarios | ⚙️ you record the demo |

### Supporting material (optional but strong to include)
- `GRiD8_ReturnTriage_Reading_Script.md` — the click-by-click narration for the deck.
- [`DEMO_PLAN.md`](../demo/DEMO_PLAN.md) — the 5-case demo run order with paste-ready payloads.
- `GRiD8_ReturnTriage_Judge_QA_Prep.docx` — 73 anticipated judge questions with answers.

---

## Deliverable 2 (Justification Log) — done
The doc is now generated from a **live batch run of all 50 mock returns** (paid Gemini key): 16 Auto-Approve, 13 Auto-Reject, 21 Escalate — each with its full reasoning chain, real risk scores, policy assessment, and escalation dossier. Also **zip the `outputs/` folder** (the 50 raw JSONs) and include it alongside the doc.

Optional polish: the doc ends with four **showcase demo cases** (FEST / WRONG / LATE / SERIAL) that are pasted into the app during the demo rather than coming from the batch. If you want them verbatim, run each on the live app while recording and paste its JSON into the slot — otherwise the summarised reasoning is fine.

---

## Recommended Drive structure
```
GRiD8 – Return Triage (Team submission)/
├── 1_Working_Pipeline/         → code zip or GitHub link.txt + Cloud Run URL.txt
├── 2_Justification_Log/        → GRiD8_ReturnTriage_Justification_Log.docx (+ outputs.zip)
├── 3_Performance_Evaluation/   → PERFORMANCE_REPORT.docx
├── 4_Failure_Analysis/         → FAILURE_ANALYSIS.docx
├── 5_Design_Document/          → GRiD8_ReturnTriage_Design_Doc.docx
├── 6_Presentation_and_Demo/    → GRiD8_ReturnTriage_Deck.pptx + demo_recording.mp4
└── Extras/                     → Reading_Script.md, DEMO_PLAN.md, Judge_QA_Prep.docx
```
