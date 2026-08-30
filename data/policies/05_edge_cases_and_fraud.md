# Edge Cases & Fraud Handling

_Guidance for ambiguous and high-risk return requests. Grounded in Flipkart's public Returns Policy, whose "No Questions Asked" scheme is explicitly stated to be "subject to product validations at the time of pick-up and fraud prevention mechanisms," and which routes product-undelivered, accessories-missing and wrong-product-delivered claims through a separate validation process._

## Open-box, wrong-item and missing-accessories claims
Per Flipkart's open-box delivery rule, if a customer receives a **different or damaged product** at delivery they are given an on-the-spot refund; once an open-box delivery is accepted, no return is processed except for manufacturing defects. A returned item whose IMEI/serial/brand/image does **not** match the ordered item (a wrong-item or mis-pick claim) is a legitimate, policy-recognized case — but because a mismatch can be either a genuine warehouse mis-pick or an attempted swap, it is **escalated** to a human for confirmation rather than auto-decided in either direction.

## Window edge (expired by a small margin)
When a return is expired by only 1 day and the account is long-standing with a clean history, do not auto-reject on the window alone — **escalate** so a human can exercise discretion. When the account is new or high-risk, an expired window supports rejection.

## Empty-box and item-missing claims
A claim that the box arrived empty or the item was missing, on an order where the **delivery scan is confirmed**, is a known fraud pattern. These claims must **not** be auto-approved. Escalate with the delivery-scan evidence attached to the case dossier.

## Wardrobing (buy-use-return)
High-value apparel or footwear purchased shortly before an event (`event_adjacent`) and returned within a few days as "doesn't fit," especially on an account's first return, matches the wardrobing pattern. Within window it cannot be auto-rejected on suspicion alone — **escalate** for review.

## Serial returners
An account with a return-to-order ratio above **0.40** across many low-value items is a serial-returner signal. This raises risk on the account, but a **legitimate current claim from a serial returner must still be honored** — do not auto-reject on history alone; weigh the current evidence and escalate if genuinely ambiguous.

## Contradictory and sarcastic reasons
A reason that contradicts the order facts (e.g., "arrived broken" when the delivery scan and condition indicate an intact item) or that is clearly sarcastic/evasive lowers trust in the stated reason. Treat the textual signal as unreliable and rely on behavioral and policy signals; escalate when the contradiction is material to the decision.

## Precedence of clauses
When multiple clauses apply, precedence is: **non-returnable category** > **expired window** > **condition failure** > **behavioral risk**. A verified defect/damage claim can move a non-returnable or out-of-condition case from auto-reject to escalate, never directly to auto-approve.
