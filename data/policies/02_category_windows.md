# Category Return Windows

_Return windows below are modeled on Flipkart's public Returns Policy (Part 1 – Category, Return Window and Actions). Each clause is authoritative for its category and is referenced by its clause ID._

## [RET-ELEC] Electronics & mobiles — 7-day replacement window
Mobiles, tablets, laptops, small home appliances and most consumer electronics are returnable within **7 days of delivery**. To apply this clause: if `days_since_delivery <= 7`, the return is within window. If `days_since_delivery > 7`, the request is outside window — reject, or escalate if only 1 day over and the account is otherwise trusted. Within window, a defective/damaged-on-arrival or wrong item is eligible for **replacement**; if no defect is confirmed, the customer is directed to the brand service centre. Only one replacement is provided per order unit.

## [RET-LIFE] Lifestyle: Apparel & Footwear — 10-day return window
Apparel, footwear and lifestyle items (watches, sarees, dresses, ethnic wear, bags, winterwear, etc.) are returnable within **10 days of delivery** for **refund, replacement or exchange**, provided tags are attached and the item is unworn and unwashed. To apply this clause: if `days_since_delivery <= 10`, the return is within window. "Doesn't fit" and "not as described" are valid reasons within window. Note that high-value apparel purchased immediately before an event and returned shortly after (wardrobing pattern) should be flagged for review even when technically within window.

## Applying a window clause
A window clause is satisfied only when BOTH conditions hold: (1) the item's category matches the clause, and (2) `days_since_delivery` is within the stated limit. A decision that cites the correct clause but ignores an expired window is incorrect.
