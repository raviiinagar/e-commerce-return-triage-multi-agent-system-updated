"""Central constants; fusion thresholds are intentionally untuned placeholders."""

CUSTOMER_LTV = 5_000
REVIEW_COST = 50
LATENCY_BUDGET_SECONDS = 12  # SLA for a pipeline making two LLM reasoning calls (Text + Policy-RAG) per case; median is ~1.3s, this covers the p95 tail

# Tune these against the evaluation harness in Phase 4.
FUSION_AUTO_APPROVE_THRESHOLD = 0.30
FUSION_AUTO_REJECT_THRESHOLD = 0.70
SERIAL_RETURNER_RATIO_THRESHOLD = 0.50  # only force-escalate clearly-serial (legit ratios reach 0.45)
TRUST_ACCOUNT_AGE_DAYS = 90
