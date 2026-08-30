/* Regenerates docs/submission/FAILURE_ANALYSIS.docx. Run: node scripts/generate_failure_analysis.js */
const { Document, Packer, Paragraph, Table, TableRow, TableCell, TextRun, HeadingLevel, WidthType, ShadingType, AlignmentType } = require("docx");
const { writeFileSync } = require("fs");

const navy = "1F3864", pale = "F2F4F8";
const text = (value, bold = false, color) => new TextRun({ text: value, bold, color, size: 20 });
const p = (value, options = {}) => new Paragraph({ ...options, children: [text(value, options.bold, options.color)] });
const h = (value) => new Paragraph({ text: value, heading: HeadingLevel.HEADING_1, spacing: { before: 260, after: 100 } });
const cell = (value, header = false, stripe = false) => new TableCell({ shading: { fill: header ? navy : stripe ? pale : "FFFFFF", type: ShadingType.CLEAR }, children: [p(value, { bold: header, color: header ? "FFFFFF" : undefined, spacing: { after: 0 } })] });
const table = (headers, rows, widths) => new Table({ width: { size: 9360, type: WidthType.DXA }, rows: [new TableRow({ tableHeader: true, children: headers.map((x) => cell(x, true)) }), ...rows.map((row, i) => new TableRow({ children: row.map((x) => cell(x, false, i % 2 === 1)) }))] });

const metrics = [
  ["Fraud recall @ <=5% false-positive rate", "89.8% (at 3.8% FPR)", "Strong"],
  ["False-positive risk - normal traffic", "1.25% (1 of 80)", "Strong"],
  ["False-positive risk - adversarial stress", "42.9%", "Weak (see section 4)"],
  ["Explainability faithfulness (top score)", "150 / 200; 0 hallucinated", "Strong"],
  ["Automation rate", "76.2%", "Meets >70% target"],
  ["Escalation coverage", "47.3%", "Moderate"],
  ["Policy-citation adherence", "92.5%", "Good"],
  ["Orchestration reliability", "96.7%", "Good (LLM-dependent)"],
];
const failures = [
  ["Contradictory signals (trusted account, 'empty box' on a scanned delivery)", "Text agent flags the contradiction against the delivery scan; an explicit override escalates any empty-box claim on a confirmed delivery.", "Handled"],
  ["Sarcastic / evasive reasons", "LLM text agent detects tone and intent, raising fraud confidence. It degrades to neutral if the LLM is unavailable.", "Handled when LLM live"],
  ["One-day policy edge", "The deterministic gate passes a one-day late case through rather than hard-rejecting; fusion routes it to human review.", "Handled"],
  ["Deceptive images / item swaps", "Tiered: auto-detect gross colour or different-item mismatches and route them to review; subtle, ambiguous or image-dependent claims also escalate. An image contributes to rejection only when independent fraud signals stack.", "Escalate by design"],
  ["Serial returner making a legitimate current claim", "Intended to escalate rather than auto-reject; a large share are wrongly auto-rejected on history alone under adversarial stress.", "Weak"],
];

const doc = new Document({ sections: [{ properties: { page: { margin: { top: 900, right: 900, bottom: 900, left: 900 } } }, children: [
  p("FLIPKART GRiD 8.0 | DATA SCIENCE TRACK", { bold: true, color: navy, spacing: { after: 90 } }),
  new Paragraph({ text: "Failure Analysis - Autonomous Return-Triage System", heading: HeadingLevel.TITLE }),
  p("Technical note on failure modes, edge cases, and quantified false-positive risk", { color: "555555", spacing: { after: 220 } }),
  h("1. Purpose & Scope"),
  p("This note documents where the return-triage system fails or degrades, the edge cases that stress it, and a quantified assessment of false-positive risk. It deliberately foregrounds limitations rather than strengths. Findings are drawn from 200 held-out cases, a 60-case adversarial probe set, and a 36-case escalation-quality set."),
  h("2. Evaluation Context"), p("Headline performance on the locked held-out set, for reference:"), table(["Metric", "Result", "Read"], metrics),
  h("3. Failure Modes (adversarial probe set)"), p("Each hand-authored stress category, how the system handles it, and where it breaks:"), table(["Failure mode", "Handling", "Status"], failures),
  new Paragraph({ shading: { fill: pale, type: ShadingType.CLEAR }, spacing: { before: 160, after: 100 }, children: [text("Tiered image decision boundary. ", true, navy), text("The system auto-detects only gross, high-confidence colour and different-item mismatches, then escalates them to a human. Subtle cases (angle, lighting, staging, used-but-genuine items and counterfeits) also escalate. A mismatch alone never rejects: it may show that the warehouse sent the wrong product. Rejection is permitted only when that observation stacks with independent risk signals such as elevated risk, return ratio or prior flags.")] }),
  h("4. Quantified False-Positive Risk"),
  p("A false positive is a legitimate, policy-compliant return that is auto-rejected. On normal held-out traffic, 1.25% (1 of 80) legitimate returnable customers were wrongly auto-rejected. Under the adversarial serial-returner probe, 42.9% were auto-rejected: an explicit automation-versus-fairness trade-off."),
  h("5. Other Limitations"),
  p("LLM dependency. Sarcasm and contradiction detection rely on a live Gemini call; on failure the text agent degrades to neutral flags (96.7% reliability observed)."),
  p("Return timing and occasion behaviour. The system now escalates high-value occasion returns and near-deadline returns, but it does not learn a full event calendar or customer-level timing history without retraining."),
  p("Bracketing remains deliberately out of scope. Multiple sizes/SKUs ordered together, partial keeps and sibling-order returns need cart-level linkage and an order-graph feature layer, which this per-request model does not represent."),
  p("Synthetic data. Fraud patterns are generated to defined signatures; real-world fraud is noisier and adaptive, so live performance requires reviewer-labelled retraining."),
  h("6. Recommendations & Future Work"),
  p("Expand occasion and timing features with a calendar-aware, reviewer-validated model; retain tiered vision as a detect-and-escalate aid; add cart/sibling-order linkage for bracketing; restore stronger protection for legitimate serial returners; and feed human review outcomes into periodic retraining."),
  p("Prepared for Flipkart GRiD 8.0 - Data Science Track. Figures reflect the locked evaluation run (200 holdout / 60 adversarial / 36 escalation cases; 150/200 with live LLM).", { color: "555555", spacing: { before: 220 } }),
] }] });

Packer.toBuffer(doc).then((buffer) => writeFileSync("docs/submission/FAILURE_ANALYSIS.docx", buffer));
