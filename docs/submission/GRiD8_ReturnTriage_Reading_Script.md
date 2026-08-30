# Return Triage — Reading Script

**Flipkart GRiD 8.0 · Data Science Track** · 23 slides

How to use this: read the plain lines aloud. Each **[ENTER]** is one click — press it, the next piece fades in, then say the line under it. The reveals in the deck are built in exactly this order, so never read ahead of your click. Target ~9–11 minutes; keep each slide to 30–40 seconds.

---

## Slide 1 — Title *(all on screen, no clicks)*

Hello judges. We are Team Return Triage. Our system decides e-commerce return requests in seconds — quickly, fairly, and with a defensible reason for every decision. We don't just say yes or no; we explain why.

---

## Slide 2 — The Problem *(5 clicks)*

Returns are a normal part of e-commerce — but a minority of customers abuse them.

**[ENTER]** — *Wardrobing card* — The first pattern is wardrobing: buy an item, wear it for an event, then return it.

**[ENTER]** — *Empty-box card* — The second is empty-box or item-missing claims — saying the package was empty or short.

**[ENTER]** — *Serial-returner card* — The third is serial returners, who game the policy and send back over 40% of their orders.

**[ENTER]** — *Cost line* — The cost is real: refund leakage, re-stocking loss, and manual-review overhead.

**[ENTER]** — *Dilemma box* — And here's the core dilemma. Rules that are too strict reject good customers and cause churn. Too lenient, and fraud gets through. Manual review is accurate — but it doesn't scale.

---

## Slide 3 — Objective & Success Criteria *(6 clicks)*

**[ENTER]** — *Objective box* — So we set out to decide each return like a senior reviewer would, at the speed of an API call — with three verdicts: Auto-Approve, Auto-Reject, or Escalate-to-Human, each with a grounded, auditable justification.

**[ENTER]** — We measured ourselves against the brief's five criteria. One — fraud recall at a controlled false-positive rate.

**[ENTER]** — Two — escalation calibration, meaning over 70% automation.

**[ENTER]** — Three — explainability faithfulness.

**[ENTER]** — Four — RAG policy adherence.

**[ENTER]** — Five — orchestration reliability. This is the bar; later slides show we cleared it.

---

## Slide 4 — Our Solution *(5 clicks)*

**[ENTER]** — *Return-request node* — Every return request enters one system.

**[ENTER]** — *Auto-Approve* — Clean, in-window, near-zero-risk cases are auto-approved.

**[ENTER]** — *Escalate* — Genuinely ambiguous cases are escalated to a human.

**[ENTER]** — *Auto-Reject* — And clear abuse is auto-rejected.

**[ENTER]** — *Audit-trail box* — The one line to remember: automate the easy calls, escalate the hard ones, and explain all of them — every verdict ships a full audit trail.

---

## Slide 5 — System Architecture *(4 clicks — the hero slide)*

This is the heart of the project — specialised agents orchestrated as a graph, not one giant prompt.

**[ENTER]** — *Stage 1* — First, a deterministic policy gate does the hard checks: is the item returnable, is it inside the window? Cheap, fast, and it catches the obvious cases.

**[ENTER]** — *Stage 2* — Then five specialist agents — Data, Risk, Text, Policy-RAG and Image — run concurrently as a LangGraph fan-out.

**[ENTER]** — *Stage 3* — Fusion combines those signals into one calibrated confidence and applies documented safety overrides.

**[ENTER]** — *Stage 4* — Finally we output the verdict — Approve, Reject, or Escalate — each with a grounded reason trail.

---

## Slide 6 — Architecture at a Glance *(5 clicks — the single-shot pipeline)*

Now the whole pipeline in one view — watch it flow left to right.

**[ENTER]** — *Return request* — A return request comes in.

**[ENTER]** — *Policy Gate* — It hits the deterministic policy gate — returnable, in-window.

**[ENTER]** — *Five agents (in one shot)* — If it passes, all five specialist agents fire in parallel — Data, Risk, Text, Policy-RAG and Image — a LangGraph fan-out.

**[ENTER]** — *Fusion* — Their signals fuse into one calibrated confidence, with safety overrides on top.

**[ENTER]** — *Three verdicts* — And out comes one of three verdicts — Auto-Approve, Escalate, or Auto-Reject — each fully explained. One request in, one grounded verdict out.

---

## Slide 7 — The Five Agents *(6 clicks)*

Each agent has exactly one job, so each is independently testable and explainable.

**[ENTER]** — *Policy Gate* — The Policy Gate is deterministic: return window and returnable status.

**[ENTER]** — *Data Agent* — The Data Agent pulls behavioural features from SQLite — return ratio, account age, order value, prior flags.

**[ENTER]** — *Risk Agent* — The Risk Agent gives a calibrated XGBoost fraud score.

**[ENTER]** — *Text Agent* — The Text Agent uses Gemini to read the written reason for implausible, contradictory, or sarcastic intent.

**[ENTER]** — *Policy-RAG Agent* — The Policy-RAG Agent retrieves the governing clause and has an LLM judge compliance.

**[ENTER]** — *Image Agent* — And the Image Agent flags gross mismatches to escalate — it never auto-rejects on an image alone.

---

## Slide 8 — Data & Methodology *(5 clicks)*

There's no public return-fraud dataset, so we built our own.

**[ENTER]** — *6,000 stat* — We generated 6,000 labelled synthetic returns across three classes — legitimate, fraud, and borderline.

**[ENTER]** — *Archetypes* — Each fraud archetype was built to a real signature: wardrobing, empty-box, and serial returners.

**[ENTER]** — *Tones* — The free-text reasons were authored in four tones: normal, evasive, sarcastic, and contradictory.

**[ENTER]** — *Rule-based box* — Crucially it's rule-based, not live-LLM generated: reproducible with a fixed seed, no label leakage, and no circularity — the LLM that judges reasons never wrote them.

**[ENTER]** — *Eval splits* — We evaluate on a 20% stratified holdout of 200 scored cases, a 60-case adversarial probe, and a 36-case escalation set.

---

## Slide 9 — The Machine-Learning Core *(3 clicks)*

**[ENTER]** — *Trained-on line* — The XGBoost model is trained on clear cases only — fraud versus legitimate. Borderline cases are scored at inference, land mid-range, and get routed to a human.

**[ENTER]** — *Feature importance* — Its strongest signal is the return window in days — timing relative to policy — then return ratio, category, order value and account age. All human-interpretable.

**[ENTER]** — *Class separation* — Legitimate cases sit near zero, fraud near one, borderline in the middle — which is exactly why that middle band escalates. False positives stay low: 1.56% on normal traffic, 0% under adversarial stress.

---

## Slide 10 — RAG for Policy *(5 clicks)*

**[ENTER]** — *Step 1* — We start from policy documents modelled on Flipkart's public returns policy — electronics 7-day, apparel and footwear 10-day, beauty 7-day conditional.

**[ENTER]** — *Step 2* — Those are chunked and embedded with sentence-transformers into a Chroma vector store.

**[ENTER]** — *Step 3* — For each case we retrieve the governing clause, with a checkable clause ID.

**[ENTER]** — *Step 4* — Then an LLM reasons about compliance — genuine retrieval-augmented generation.

**[ENTER]** — *Key insight* — The key insight: a return can be policy-compliant but still fraud — the risk model catches that. Both axes matter, so we run policy and behaviour separately.

---

## Slide 11 — Decision Fusion & Explainability *(3 clicks)*

**[ENTER]** — *Thresholds* — Fusion turns five signals into one calibrated confidence: approve below 0.30, reject above 0.70, escalate in between.

**[ENTER]** — *Overrides* — On top of that, documented safety overrides always escalate — empty-box-on-scan, electronics service-centre routing, last-day timing, image mismatch, and serial-returner protection.

**[ENTER]** — *Justification box* — And every decision ships a justification built from real feature values — no invented numbers. Zero hallucinated numbers across all 200 scored cases.

---

## Slide 12 — Evaluation Methodology *(5 clicks)*

**[ENTER]** — *200 set* — We scored on three held-out sets — a 200-case stratified holdout,

**[ENTER]** — *60 set* — a 60-case hand-authored adversarial probe,

**[ENTER]** — *36 set* — and a 36-case escalation-quality set.

**[ENTER]** — *Policy-aware box* — Our ground truth is policy-aware: correctly declining a non-returnable item is a correct decision, not a false positive — the scorer encodes that.

**[ENTER]** — *Graded criteria* — And each of the five criteria is measured concretely — recall at FPR from the ROC, automation and coverage, a faithfulness rubric, policy cite-and-apply, and reliability within SLA.

---

## Slide 13 — Results *(7 clicks — key slide)*

Here's how we did.

**[ENTER]** — *90.0%* — Fraud recall of 90.0%, at only a 4.7% false-positive rate.

**[ENTER]** — *78.6%* — Automation of 78.6%, above the 70% target.

**[ENTER]** — *200/200* — Explainability: a perfect 200 out of 200, with zero hallucinations.

**[ENTER]** — *92.5%* — Policy adherence of 92.5%.

**[ENTER]** — *99.3%* — Orchestration reliability of 99.3%, comfortably within the 12-second SLA.

**[ENTER]** — *Standout box* — The standout: every decision is policy-cited and fully grounded, with zero invented numbers.

**[ENTER]** — *Footer line* — And on the detail — auto-reject precision and recall of 92 and 72.6%, escalation coverage 72.7%, and just 1.56% false positives on normal traffic.

---

## Slide 14 — Evaluation Scoreboard *(reference table — no clicks)*

This slide is a table — no reveals. Say: Here's every number in one view. Fraud recall 90% at under 5% false positives; automation 78.6%; escalation coverage 72.7%; explainability a perfect 200 out of 200; policy adherence 92.5%; reliability 99.3%; auto-reject precision 92%; and false-positive risk just 1.56% on normal traffic, 0% under adversarial stress. And it's reproducible — identical accuracy across three independent 200-case runs.

---

## Slide 15 — Business Impact & Live Demo *(7 clicks)*

**[ENTER]** — *Risk dial* — We didn't just automate the decision — we gave the business a risk-appetite dial. Drag it toward customer-friendly or fraud-strict and fraud-caught, false-positives, automation, and net rupee value all move live — about ₹211,000 net on the holdout.

**[ENTER]** — *Demo title* — Here are the five cases we'll click through live — one for each capability.

**[ENTER]** — *R000000 · Auto-Reject* — First, a wardrobing case: the XGBoost risk model catches the high value plus event-adjacency and auto-rejects.

**[ENTER]** — *R000006 · Escalate* — Second, an empty-box claim on a scanned delivery. Even at 97% suspicion it won't auto-reject — it could be theft or a mis-pick, so it escalates. Safety over speed.

**[ENTER]** — *DEMO-FEST-01 · Escalate* — Third, a ₹32,000 Diwali outfit — the system spots the festival-wardrobing pattern and routes it to a human, without punishing a genuine festival shopper.

**[ENTER]** — *DEMO-WRONG-01 · Escalate (the vision agent)* — Fourth, the image case: the customer ordered a red kurta but the return photo is a blue shirt. The vision agent flags the mismatch and escalates — it never auto-rejects an honest customer on the image alone.

**[ENTER]** — *DEMO-LATE-02 · Flips* — And the moment to watch: change the day from 2 to 7, and one number flips the verdict from Auto-Approve to Escalate on last-day timing.

> Note the "Reserved for Q&A" tag on the left: the serial-returner fairness case and the risk-dial deep-dive are held back for questions.

---

## Slide 16 — Being Honest: Failure Analysis *(5 clicks)*
> This is our **Failure Analysis deliverable** — edge cases and false-positive risk, quantified.

We stress-tested this hard, and we're honest about the limits.

**[ENTER]** — *Images* — Images are tiered by design: we auto-detect only gross mismatches to escalate — the image never auto-rejects alone. That covers the deceptive-photo edge case.

**[ENTER]** — *LLM dependency* — There's an LLM dependency for sarcasm and contradiction — the sarcastic-reason edge case — but it degrades gracefully to behaviour and policy if the LLM is down.

**[ENTER]** — *Serial-returner resolved* — Our old serial-returner test had a 42.9% adversarial false-positive rate. We fixed it — it's now 0%.

**[ENTER]** — *Synthetic caveat* — And the honest caveat: real fraud is noisier and adapts, so live use would need retraining on real outcomes.

**[ENTER]** — *Quote bar* — In short — we stress-tested it hard, and we fixed what we found.

---

## Slide 17 — Challenges During Development *(5 clicks)*

These were the genuinely hard parts of building it.

**[ENTER]** — First, no ground-truth data — so we designed a leak-free, non-circular synthetic generator; the LLM that judges reasons never authored them.

**[ENTER]** — Second, automation versus fairness — hitting over 70% automation without over-rejecting loyal, high-return customers.

**[ENTER]** — Third, grounding to real policy — we actually had Flipkart's 7- and 10-day windows inverted at first, and fixed it against the real policy.

**[ENTER]** — Fourth, LLM reliability at evaluation scale — rate limits and transient errors, solved with caching, retries, and a free-to-paid fill loop.

**[ENTER]** — And fifth, explainability without hallucination — templating real feature values into the trail so the model never invents numbers.

---

## Slide 18 — Scale Validation *(5 clicks)*

**[ENTER]** — *Line 1* — The brief's three datasets — IEEE-CIS, PaySim, Home Credit — are payment and credit fraud, not return fraud, so they can't train a return adjudicator.

**[ENTER]** — *Line 2* — But we benchmarked our same XGBoost backbone on them to prove it scales.

**[ENTER]** — *IEEE-CIS card* — On IEEE-CIS — 590,000 rows — we hit a ROC-AUC of 0.956.

**[ENTER]** — *PaySim card* — On PaySim — 6.3 million rows — 0.9998.

**[ENTER]** — *Takeaway* — So: purpose-built return features in the product, and the ML backbone proven on real large-scale fraud.

---

## Slide 19 — Future Work *(5 clicks)*

With more time, here's where we'd take it.

**[ENTER]** — First, model occasion behaviour — a festival and wedding calendar, and a days-remaining signal as first-class features.

**[ENTER]** — Second, assistive vision — surface an observation to the human reviewer, still never auto-rejecting on the image.

**[ENTER]** — Third, stronger fairness — a dedicated carve-out for loyal high-returners.

**[ENTER]** — Fourth, human-in-the-loop retraining — feed reviewer decisions back into the model.

**[ENTER]** — And fifth, real integration — live policy sync and real return history instead of synthetic data.

---

## Slide 20 — Deliverables *(5 clicks)*

We shipped all four required deliverables — and the system is live.

**[ENTER]** — *Working Pipeline* — One: the working pipeline — a FastAPI and LangGraph service that processes a batch of mock returns into structured decisions, deployed on Google Cloud Run.

**[ENTER]** — *Justification Log* — Two: the justification log — a per-case reasoning chain showing each agent's signal and the safety logic before the verdict, with zero hallucinated numbers.

**[ENTER]** — *Performance Evaluation* — Three: the performance evaluation — precision and recall against a labelled fraud-versus-legitimate holdout: recall 90.0% at a 4.7% false-positive rate.

**[ENTER]** — *Failure Analysis* — Four: the failure analysis — a technical note on edge cases like sarcastic reasons and deceptive photos, and the false-positive risk: 1.56% on normal traffic, 0% adversarial.

**[ENTER]** — *Live URL bar* — And all of it is live on Google Cloud Run at the address shown.

---

## Slide 21 — Tech Stack & Conclusion *(2 clicks)*

**[ENTER]** — *Stack grid* — We built one working system using all of the brief's suggested stack — Python, LangGraph, XGBoost, Gemini, Chroma with sentence-transformers, FastAPI, Streamlit, SQLite, and pytest.

**[ENTER]** — *Conclusion box* — To conclude: an agentic system that decides return requests in seconds, explains itself, and lets the business tune its own risk appetite — built and evaluated with real data-science rigour. Now let's see it run live.

---

## Slide 22 — Live Demo & Q&A *(4 clicks)*

Let me open the live system.

**[ENTER]** — *Batch* — First, I'll run a batch — mock returns in, structured verdicts and a full justification log out.

**[ENTER]** — *Risk dial* — Then the risk-appetite dial — I'll drag it and you'll see the rupee value move live.

**[ENTER]** — *Watch it flip* — And the flip — change the day from 2 to 7 and the verdict flips from Auto-Approve to Escalate.

**[ENTER]** — *Questions* — And with that, we're happy to take your questions.

---

## Slide 23 — Thank You *(no clicks)*

Thank you very much for your time.

---

### Numbers cheat-sheet (do not misquote)
- Fraud recall **90.0%** at **4.7%** FPR
- Automation **78.6%** (target >70%) · Escalation coverage **72.7%**
- Explainability **200/200**, **0** hallucinated
- Policy adherence **92.5%** · Orchestration reliability **99.3%** (p95 within 12 s SLA)
- Auto-Reject precision / recall **92.0% / 72.6%**
- False positives — normal **1.56%** · adversarial **0.0%**
- Scale: IEEE-CIS ROC-AUC **0.956** (590,540 rows) · PaySim **0.9998** (6,362,620 rows)
- Dataset: **6,000** synthetic returns · 3 classes · 200 holdout + 60 adversarial + 36 escalation
- Live: **return-triage-772989855507.asia-south1.run.app**

### Deliverables map (for judges)
- **Working Pipeline** → Slides 5–6 (architecture) + live Cloud Run app
- **Justification Log** → Slide 11 (Fusion & Explainability)
- **Performance Evaluation** → Slides 12–13 (Evaluation + Results)
- **Failure Analysis** → Slide 15 (Being Honest) — edge cases + false-positive risk
- **Summary of all four** → Slide 19 (Deliverables)
