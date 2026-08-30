"""HTTP entrypoint for the return-triage adjudication pipeline."""

from __future__ import annotations

import os
import logging

# Import this before the orchestrator so its Windows aiohttp/WMI workaround is
# applied before the Gemini client can be imported transitively by an agent.
from common import llm_client as _llm_client  # noqa: F401
from common.observability import get_logger, log_event, log_exception

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from common.schemas import AdjudicationOutput, ReturnRequest
from orchestrator.graph import adjudicate
from run_batch import load_request

app = FastAPI(title="Return Triage API")
LOGGER = get_logger(__name__)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _adjudicate_or_500(request: ReturnRequest) -> AdjudicationOutput:
    """Convert unexpected pipeline failures into a safe HTTP error payload."""
    try:
        log_event("api_adjudication_started", logger=LOGGER, return_id=request.return_id)
        output = adjudicate(request)
        log_event(
            "api_adjudication_completed",
            logger=LOGGER,
            return_id=request.return_id,
            verdict=output.verdict.value,
            risk_score=round(output.risk_score, 4),
            latency_ms=output.latency_ms,
        )
        return output
    except Exception as error:
        log_exception("api_adjudication_failed", logger=LOGGER, error=error)
        raise HTTPException(
            status_code=500,
            detail=f"{type(error).__name__}: {error}",
        ) from error


@app.get("/health")
def health() -> dict[str, str]:
    """Simple liveness endpoint for Cloud Run and other deployers."""
    return {"status": "ok"}


@app.post("/adjudicate", response_model=AdjudicationOutput)
def adjudicate_request(request: ReturnRequest) -> AdjudicationOutput:
    """Adjudicate a caller-supplied, schema-validated return request."""
    return _adjudicate_or_500(request)


@app.get("/adjudicate/{return_id}", response_model=AdjudicationOutput)
def adjudicate_saved_request(return_id: str) -> AdjudicationOutput:
    """Load a demo return from SQLite, then run the standard adjudication flow."""
    try:
        request = load_request(return_id)
    except Exception as error:
        log_exception("api_saved_request_load_failed", logger=LOGGER, error=error, return_id=return_id)
        raise HTTPException(
            status_code=500,
            detail=f"{type(error).__name__}: {error}",
        ) from error
    if request is None:
        raise HTTPException(status_code=404, detail=f"Return '{return_id}' not found")
    return _adjudicate_or_500(request)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
