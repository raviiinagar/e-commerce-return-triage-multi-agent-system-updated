"""Optional Gemini vision check for obvious returned-item mismatches."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from common.llm_client import LLMClient
from common.schemas import SharedState


class ImageAnalysis(BaseModel):
    mismatch: Literal["none", "colour", "different_item", "unclear"]
    confidence: float = Field(ge=0, le=1)
    note: str = Field(min_length=1, max_length=500)


def _prompt(state: SharedState) -> str:
    order = state.request.order
    expected = order.expected_item_description or order.sku
    return f"""You are an e-commerce image consistency checker. Compare the returned-item photo only against these ordered-item facts.

Category: {order.category}
Expected description or SKU: {expected}

Classify mismatch as exactly one of: none (visually consistent), colour (same apparent item but clearly wrong colour), different_item (clearly a different product/category), or unclear (insufficient evidence, lighting/angle ambiguity, or no reliable comparison).
Do not infer fraud, wear, damage, authenticity, or shipment fault. Be conservative: use unclear unless a colour or product mismatch is obvious. Give a concise visual observation."""


def run_image_agent(state: SharedState) -> SharedState:
    """Analyse an attached local image; absent images are a strict no-op."""
    image_path = state.request.image_path
    if not image_path:
        state.image_check = {"mismatch": "none", "confidence": 0.0, "note": "No image supplied; image check skipped."}
        state.run_log.append("image_agent: no image; skipped Gemini vision")
        return state

    path = Path(image_path)
    if not path.is_file():
        state.image_check = {"mismatch": "unclear", "confidence": 0.0, "note": "Image path could not be read; no image-based verdict change."}
        state.run_log.append("image_agent: image path unavailable")
        return state

    try:
        analysis = LLMClient().structured_json_with_image(_prompt(state), str(path), ImageAnalysis)
        state.image_check = analysis.model_dump()
        state.run_log.append("image_agent: Gemini vision structured analysis completed")
    except Exception as error:
        state.image_check = {"mismatch": "unclear", "confidence": 0.0, "note": f"Image analysis unavailable ({type(error).__name__}); no image-based verdict change."}
        state.run_log.append("image_agent: Gemini unavailable; neutral fallback applied")
    return state


run = run_image_agent
