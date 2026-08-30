# Realistic-Scenario Plan (for live demo)

Flipkart GRiD 8.0 · Data Science Track · Return-Triage System

**Goal.** Replace "random" test cases in the live demo with *realistic* return-fraud
scenarios a judge will recognise from real Indian e-commerce: festival/wedding wardrobing,
last-day-of-window returns, and obvious item-swaps. The headline demo moment is
**"change one field, watch the verdict flip"** using the Advanced-JSON paste box we already have.

This is a **hand-off spec for Codex** — it says *what* to build and *where*, not final code.

---

## Decisions at a glance

| # | Scenario | Decision | Why |
|---|----------|----------|-----|
| 1 | **Occasion / event wardrobing** (wedding, Diwali, Christmas, Independence-Day sale) | **BUILD** — we author our own occasions | Easy to model, very recognisable, strong demo |
| 2 | **Last-day / near-deadline returns** (used the item, returned on day 9 of 10) | **BUILD** | Most realistic abuse pattern; clean numeric signal; flips live |
| 3 | **Bracketing** (order 3 sizes, keep 1, return 2) | **DOCUMENT ONLY** | Needs cart/sibling-order linkage we don't model; showing we *considered* it demonstrates thought process |
| 4 | **Item swap / deceptive image** | **BUILD — lightweight image agent** | Catch the *obvious* mismatches (wrong colour, completely different item) with AI; **escalate the subtle ones** and document the limits |

---

## Guardrails (do not break these)

1. **The locked scoreboard must not move.** Current headline numbers: recall 93.3% @ 4.7% FPR,
   automation 78.0%, faithfulness 200/200 · 0 hallucinated, policy adherence 93.0%, reliability 99.3%.
   Achieve this by keeping the **200-case eval set unchanged** — no images on eval cases, and
   new fusion rules must be **inert** on the existing cases (they only fire on the new scenario fields).
2. **No forced re-eval / no Gemini quota burn.** New behaviour is demoed through the Advanced-JSON
   paste box and a handful of new demo IDs — not by re-running the full 200-case harness.
   Retraining the risk model is **optional** (see §1); if done, re-run eval separately and keep the
   old scoreboard as the reported one unless the new run is clearly as good.
3. **`.env` stays untracked.** No API keys in code. Image agent reads `GEMINI_API_KEY` like the text agent.

---

## Scenario 1 — Occasion / event wardrobing

**Idea.** Today the order carries a generic `event_adjacent: bool`. Add the *occasion type* so the
system (and the justification trail) can say *"ethnic wear bought before a wedding, returned right
after"* — the classic wardrobing story, made concrete.

**Data model**
- Add `occasion_type` to the order schema (`common/schemas.py`): enum-ish string —
  `none | wedding | festival_diwali | christmas | independence_day_sale | general_sale`.
- Keep `event_adjacent` (derived: `occasion_type != none`) so nothing downstream breaks.

**Synthetic data (`data/generate_synthetic.py` + `data/reason_bank.json`)**
- New archetype **"occasion wardrober"**: high-value apparel/footwear/ethnic, `occasion_type` set,
  bought a few days *before* the occasion, returned 1–4 days *after* it, reason is plausible-but-thin.
- Add occasion-flavoured reasons to the bank: *"didn't need it after the function"*,
  *"the wedding got postponed"*, *"bought for Diwali, changed my mind"*, etc.
- Keep the class balance and the existing 8% label noise so it stays non-trivial.

**Decision logic (`orchestrator/fusion.py`)**
- Add an **inert-by-default nudge**: if `occasion_type != none` AND high value AND returned within a
  short window after delivery AND plausible reason → nudge confidence toward **Escalate/Reject**
  (same pattern as the existing window-edge / serial-returner overrides). Fires only when
  `occasion_type` is present, so it's a no-op on the 200-case eval set.
- Add a grounded justification line, e.g. *"occasion_type = wedding; high-value apparel returned 2 days
  after the event — wardrobing pattern."*

**Risk model (OPTIONAL)**
- If we want the model to *learn* it (not just a rule): add `occasion_type` one-hots as features,
  retrain (`agents/risk_agent.py --train`), re-run eval separately. Optional because the fusion nudge
  already demos it and retraining risks the locked numbers.

**Demo case (new ID, e.g. `R-OCC-01` or Advanced-JSON):** ₹28k lehenga, `occasion_type: wedding`,
delivered 3 days before the wedding, returned 2 days after → **Auto-Reject / Escalate** with the
wardrobing reason. Contrast: same item returned in 2 days with `occasion_type: none` and a genuine
reason → cleaner verdict.

---

## Scenario 2 — Last-day / near-deadline returns

**Idea.** Genuine returns cluster early (day 1–4). Someone who *used* the item returns it near the
deadline (day 9 of a 10-day window). Today the model can't tell day-9 from day-2. Give it the signal.

**Data model**
- Derive `days_remaining_in_window = policy_window_days − days_since_delivery` at scoring time
  (windows already exist in fusion: RET-10D=10, RET-7D=7, RET-COND=7). No new stored column needed.

**Decision logic (`orchestrator/fusion.py`) — primary, demo-stable**
- Add an **inert-by-default rule**: if `days_remaining_in_window <= 1` (returned on the last day or two)
  AND (high value OR occasion/event-adjacent) AND the reason is otherwise plausible →
  nudge toward **Escalate** (or Reject if risk is already elevated).
- Grounded justification line: *"returned with 1 day left in the return window on a high-value
  event-adjacent order — late-return / wardrobing risk."*
- This is deterministic → the live "day 2 vs day 9 flips the verdict" demo is reproducible, and it's
  inert on eval cases that aren't near the window edge.

**Synthetic data (reinforcement, optional but nice)**
- New archetype **"late-return wardrober"**: plausible reason, returned on day 8–9 of a 10-day window,
  high value. Lets the charts/data story show the pattern exists; only needed if we retrain.

**Demo case:** one Advanced-JSON where flipping `days_since_delivery` from `2` → `9` on a ₹40k
event-adjacent order flips **Auto-Approve → Escalate**. This is the signature demo moment.

---

## Scenario 3 — Bracketing (DOCUMENT ONLY)

- **Do not build.** Add a short paragraph to [`FAILURE_ANALYSIS.docx`](../submission/FAILURE_ANALYSIS.docx) §5/§6 (already partly there):
  bracketing needs **cart-level / sibling-order linkage** (multiple SKUs/sizes in one order, partial
  keep) which our per-request model doesn't represent. Modelling it would need an order-graph feature
  layer — noted as future work.
- Purpose: shows the judges we identified it and made a *deliberate scoping call*, not an oversight.

---

## Scenario 4 — Lightweight image agent (obvious mismatches only)

**Reframe from pure "escalate-by-design" to a tiered stance:**
> *We auto-**detect** the gross, unambiguous image mismatches (wrong colour, a completely different
> product) because a model can call those reliably — but detection routes to a **human**, it does not
> auto-reject. Subtle cases (angle, lighting, staging, used-but-genuine, good counterfeits) also
> escalate. We automate the **observation**; a human makes the **call**.*

> **Why the image never auto-rejects on its own.** An image mismatch does NOT reliably mean fraud.
> If the warehouse shipped the wrong item (ordered a red kurta, received a blue shirt), a photo of the
> blue shirt is *exactly* what a **legitimate** "you sent me the wrong thing" return looks like.
> Auto-rejecting on the image alone would punish the most clear-cut legit return there is. So the image
> agent **detects and escalates**; it only contributes to an Auto-Reject when the mismatch **stacks with
> other fraud signals** (e.g. risky account + high return ratio + mismatch).

**Agent design (`agents/image_agent.py`)**
- Extend from "records whether an image is present" to an optional **multimodal check**.
- Add optional `image_path` / `image_url` to `ReturnRequest` (default `None` → agent no-ops, exactly
  like today, so the 200-case eval is unaffected).
- When an image is present: call Gemini vision (gemini-2.0-flash, same key/SDK as the text agent) with
  a **constrained prompt** comparing the ordered product (category + expected colour/description) to
  the returned-item photo. Return **structured** output:
  `{ mismatch: none | colour | different_item | unclear, confidence: 0-1, note: str }`.
- **How results feed the verdict:**
  - `different_item` or `colour` with high confidence → **Escalate** with the observation attached
    (NOT an auto-reject). It only pushes to **Auto-Reject** when it **stacks with other fraud signals**
    (elevated risk score / high return ratio / prior flags).
  - `unclear` (or low confidence) → **Escalate to human** — the design boundary holds.
- Never let the image *auto-approve* (clean image is necessary, not sufficient) and never let it
  *auto-reject on its own* (a mismatch may be a legit "wrong item shipped" return — see rationale above).

**Fusion**
- Read the image agent's structured result. A high-confidence `different_item`/`colour` sets an
  **escalation** override with a grounded justification line (*"image check: returned item colour does
  not match ordered item (confidence 0.9) — routing to human review"*). Combine with existing risk
  signals so it becomes an Auto-Reject only when other fraud indicators are also present.

**Limitations to document (in FA + when demoing)**
- Reliable: gross category mismatch, obvious colour swap.
- **Not** reliable (→ escalate): damage claims (angle/lighting), used-but-same item, staged photos,
  high-quality counterfeits. State this plainly — it's a strength, not a weakness.

**Demo case:** order = "red kurta"; Advanced-JSON with an `image_path` pointing to a photo of a blue
shirt → image agent returns `different_item` → **Escalate** with the image observation attached
("returned item does not match ordered item — routing to human"). Then a genuine matching photo →
falls back to the normal behaviour-based verdict. (Auto-Reject only appears if the same mismatch is
paired with a risky account.)

**Assets needed:** 2–3 sample images checked into a `demo_assets/` folder (an ordered item + a mismatch
photo). Keep them tiny.

---

## Doc updates that follow from this build

- [`FAILURE_ANALYSIS.docx`](../submission/FAILURE_ANALYSIS.docx) — change §3 image row and the "we do not auto-decide on images" callout to
  the **tiered** stance (auto-flag gross mismatches, escalate subtle). Add the bracketing paragraph (§3/§5).
  Keep all locked metrics.
- [`GRiD8_ReturnTriage_Deck.pptx`](../submission/GRiD8_ReturnTriage_Deck.pptx) — update the image-treatment and future-work slides.
  Add the occasion + last-day demo beats to slide 13 (Live Demo Flow).
- **README.md** — add the new demo IDs and Advanced-JSON strings (occasion wardrober, last-day flip,
  image mismatch) alongside the existing DEMO-001/002/003.

---

## Suggested Codex build order (phases)

1. **Schema + fusion rules (no ML, no images).** Add `occasion_type`, `days_remaining_in_window`
   logic, and the two inert-by-default nudges. Verify the 200-case eval is byte-identical (rules inert).
2. **Data archetypes + reason bank.** Add occasion-wardrober and late-return archetypes so the dataset
   and charts show the patterns. (Retrain optional — decide after seeing step 1's demo.)
3. **Image agent.** Add optional image input + Gemini-vision structured check + fusion hook + sample assets.
4. **Docs.** Update FA, SLIDES, README per above.

**Acceptance criteria**
- Existing `python -m eval.harness --sample 200` scoreboard is unchanged (rules inert on eval set).
- Advanced-JSON demos work: occasion wardrober rejects; day-2→day-9 flips; image mismatch rejects.
- `.env` untracked; no hardcoded keys; image input defaults to `None` and no-ops when absent.
