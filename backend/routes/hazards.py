from fastapi import APIRouter, HTTPException, Query

from backend.schemas import HazardCreate
from backend.services.hazard_service import create_hazard, list_hazards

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


@router.get("/hazards")
def get_hazards(
    severity: str | None = Query(default=None),
    hazard_type: str | None = Query(default=None)
):
    if severity and severity.upper() not in ("LOW", "MEDIUM", "HIGH"):
        raise HTTPException(status_code=400, detail="Invalid severity filter.")

    return {
        "count": len(list_hazards(severity, hazard_type)),
        "hazards": list_hazards(severity, hazard_type)
    }


@router.get("/potholes")
def get_potholes():
    potholes = list_hazards(hazard_type="pothole")
    return {"count": len(potholes), "potholes": potholes}
