from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from app.ai.providers import provider_status
from app.api.dependencies import AppSettings, DbSession

router = APIRouter(tags=["platform"])

DISCLAIMER = (
    "FlowSaathi provides general health education and cycle tracking. It is not a medical "
    "service and cannot diagnose or treat any condition. If you are worried about your health, "
    "please talk to a doctor or nurse. In an emergency, call your local emergency number."
)


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(session: DbSession) -> dict[str, str]:
    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(503, "Database is not reachable.") from exc
    return {"status": "ready"}


@router.get("/api/v1/system/status")
async def system_status(settings: AppSettings) -> dict:
    """Lets the UI be honest when the AI isn't configured. Never exposes keys or env values."""
    configured, reason = provider_status(settings)
    return {
        "assistant": {
            "configured": configured,
            "provider": settings.llm_provider if configured else None,
            **({} if settings.is_production or configured else {"setup_hint": reason}),
        },
        "encryption_at_rest": bool(settings.field_encryption_key),
        "emergency_number": settings.emergency_number,
        "crisis_helpline": settings.crisis_helpline,
        "disclaimer": DISCLAIMER,
    }
