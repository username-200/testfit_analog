from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user
from app.models.user import User
from app.services import geometry as geo
from app.services.cadastral import CadastralLookupError, fetch_parcel_boundary_wgs84

router = APIRouter(prefix="/cadastral", tags=["cadastral"])


@router.get("/lookup")
def lookup_parcel_boundary(
    number: str = Query(..., min_length=1, max_length=64),
    user: User = Depends(get_current_user),
) -> dict:
    """Best-effort parcel boundary lookup via NSPD (see
    app.services.cadastral for the "unofficial API" caveat). Requires
    login only to keep this endpoint from being an open proxy for
    anonymous callers - it isn't scoped to a specific project.
    """
    try:
        ring_wgs84 = fetch_parcel_boundary_wgs84(number)
    except CadastralLookupError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc

    local_ring, (lon0, lat0) = geo.lonlat_ring_to_local_meters(ring_wgs84)
    closed_ring = local_ring + [local_ring[0]]

    return {
        "boundary": {"type": "Polygon", "coordinates": [closed_ring]},
        "reference_point_lonlat": [lon0, lat0],
        "source": "nspd.gov.ru (неофициальный эндпоинт карты, без гарантий и SLA)",
        "cadastral_number": number.strip(),
    }
