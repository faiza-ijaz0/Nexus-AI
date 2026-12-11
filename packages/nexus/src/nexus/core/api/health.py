"""Health endpoints.

``GET /health/live`` reports that the process is up and serving; it checks no dependencies,
so a database outage never makes an orchestrator restart a healthy process. Readiness
(``/health/ready``, with a database check) is added with the database layer in M1.6.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel

__all__ = ["LiveStatus", "router"]

router = APIRouter(prefix="/health", tags=["health"])


class LiveStatus(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/live", summary="Process liveness", response_model=LiveStatus)
async def live(response: Response) -> LiveStatus:
    response.headers["Cache-Control"] = "no-store"
    return LiveStatus()
