
from fastapi import APIRouter, HTTPException, Query

from backend.schemas import (
    HazardCreate,
    AIBatchCreate,
    AIBatchResponse,
)
from backend.services.hazard_service import (
    create_hazard,
    list_hazards,
    create_ai_batch,
    get_ai_batch,
)

router = APIRouter(tags=["Hazards"])


@router.post("/hazards", status_code=201)
def add_hazard(payload: HazardCreate):
    try:
        result = create_hazard(payload)
        result["explanation"] = __import__("json").loads(
            result["explanation"] or "[]"
        )
        return result
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))


@router.post(
    "/hazards/batch",
    status_code=201,
    response_model=AIBatchResponse,
)
def add_hazard_batch(payload: AIBatchCreate):
    try:
        return create_ai_batch(payload)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))


@router.get("/hazards/batches/{batch_id}")
def retrieve_ai_batch(batch_id: int):
    if batch_id <= 0:
        raise HTTPException(
            status_code=400,
            detail="Invalid batch ID."
        )

    result = get_ai_batch(batch_id)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="AI processing batch not found."
        )

    return result


@router.get("/hazards")
def get_hazards(
    severity: str | None = Query(default=None),
    hazard_type: str | None = Query(default=None)
):
    if severity and severity.upper() not in ("LOW", "MEDIUM", "HIGH"):
        raise HTTPException(status_code=400, detail="Invalid severity filter.")

    hazards = list_hazards(severity, hazard_type)

    return {
        "count": len(hazards),
        "hazards": hazards
    }


@router.get("/potholes")
def get_potholes():
    potholes = list_hazards(hazard_type="pothole")
    return {"count": len(potholes), "potholes": potholes}
