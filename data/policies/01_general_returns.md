# Returns & Refunds — General Policy

_Mock policy document authored for the GRiD 8.0 return-triage RAG corpus. Not official Flipkart text._

## Overview
Customers may request a return for an eligible item within the return window applicable to that item's category. Eligibility depends on three factors: the category-specific return window, the product's returnability class, and the condition of the item at the time of return.

## Return window basics
The return window begins on the **date of delivery** (as recorded by the delivery scan). A request is **within window** if the number of days since delivery is less than or equal to the category's stated window. A request submitted after the window has expired is **not eligible for auto-approval** and must be rejected or escalated per the applicable clause.

## Decision outcomes
Every return request resolves to one of three outcomes:
- **Auto-Approve** — item is within window, in a returnable category, and no fraud signals are present.
- **Auto-Reject** — item is outside window, in a non-returnable category, or presents clear fraud indicators.
- **Escalate to Human** — signals are ambiguous, contradictory, or sit exactly at a policy boundary.

## Proof of delivery
Where a **delivery scan is confirmed**, the carrier has recorded successful delivery of the parcel. Claims that directly contradict a confirmed delivery scan (for example, "empty box" or "package never arrived") are treated as high-risk and must be escalated for human review rather than auto-approved.
