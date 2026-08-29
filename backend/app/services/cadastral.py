"""Best-effort cadastral parcel boundary lookup via the NSPD public map
search endpoint (nspd.gov.ru) - Rosreestr's current public cadastral map
portal (successor to pkk.rosreestr.ru, which is also referenced
elsewhere in this app as a plain reference link).

IMPORTANT - this is NOT an officially documented Rosreestr API. It is
the same internal endpoint NSPD's own web map uses to power its search
box, with no published contract, no SLA, and no guarantee it keeps
working, rate-limits gracefully, or doesn't start requiring a CAPTCHA.
The request shape used below (GET .../search/geoportal with
thematicSearchId/query/CRS params, response as GeoJSON-ish
{"data": {"features": [...]}}) was confirmed by inspecting the source of
rosreestr2coord (github.com/rendrom/rosreestr2coord), an open-source
tool doing the same lookup - not guessed.

Per the project's hard constraint against depending on unverified
external APIs, this is used strictly as an optional, best-effort
convenience: every failure mode (not found, timeout, blocked, changed
response shape) surfaces a clear message and the caller is expected to
fall back to manual boundary entry, which always remains the primary,
fully-supported path (see app/schemas/scenario.py - nothing about
scenario creation requires this lookup to succeed).
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

NSPD_SEARCH_URL = "https://nspd.gov.ru/api/geoportal/v2/search/geoportal"
REQUEST_TIMEOUT_SECONDS = 8

# Standard Russian cadastral number shape: kk:rr:nnnnnnn:nn (block sizes
# vary a little in practice, so this is deliberately permissive).
CADASTRAL_NUMBER_RE = re.compile(r"^\d{1,2}:\d{1,2}:\d{1,7}:\d{1,10}$")


class CadastralLookupError(Exception):
    """Raised for any failure - message is plain-language Russian, safe
    to show directly to the user."""


def normalize_cadastral_number(raw: str) -> str:
    number = (raw or "").strip()
    if not CADASTRAL_NUMBER_RE.match(number):
        raise CadastralLookupError(
            f"«{raw}» не похоже на кадастровый номер (ожидается формат вида 77:01:0001001:1)."
        )
    return number


def _extract_exterior_ring(geometry: dict) -> list[list[float]] | None:
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if not coords:
        return None
    if gtype == "Polygon":
        return coords[0]
    if gtype == "MultiPolygon":
        # A parcel is occasionally returned as a MultiPolygon (e.g. a
        # multi-contour plot); take the ring with the most points as a
        # simple, honest heuristic rather than guessing which part the
        # user wants.
        rings = [poly[0] for poly in coords if poly]
        return max(rings, key=len) if rings else None
    return None


def fetch_parcel_boundary_wgs84(cadastral_number: str) -> list[list[float]]:
    """Returns the parcel's exterior ring as [[lon, lat], ...] (WGS84,
    open ring) or raises CadastralLookupError with a user-facing message."""
    number = normalize_cadastral_number(cadastral_number)
    url = f"{NSPD_SEARCH_URL}?thematicSearchId=1&query={number}&CRS=EPSG:4326"
    request = urllib.request.Request(url, headers={"Content-Type": "application/json"})

    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            raw_body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raise CadastralLookupError(
            f"НСПД ответил ошибкой ({exc.code}). Возможно, сервис временно недоступен или "
            "запрашивает капчу. Введите границы участка вручную."
        ) from exc
    except urllib.error.URLError as exc:
        raise CadastralLookupError(
            "Не удалось связаться с НСПД (нет ответа от nspd.gov.ru). Введите границы участка вручную."
        ) from exc
    except TimeoutError as exc:
        raise CadastralLookupError(
            "НСПД не ответил вовремя. Попробуйте позже или введите границы участка вручную."
        ) from exc

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise CadastralLookupError(
            "НСПД вернул ответ в неожиданном формате (возможно, формат API изменился). "
            "Введите границы участка вручную."
        ) from exc

    features = ((payload or {}).get("data") or {}).get("features") or []
    if not features:
        raise CadastralLookupError(
            f"Участок с кадастровым номером {number} не найден на НСПД. "
            "Проверьте номер или введите границы участка вручную."
        )

    geometry = features[0].get("geometry") or {}
    ring = _extract_exterior_ring(geometry)
    if not ring or len(ring) < 3:
        raise CadastralLookupError(
            "НСПД не вернул границы участка для этого номера (возможно, объект без "
            "установленных координат). Введите границы участка вручную."
        )

    # GeoJSON rings are closed (first point repeats as last); we return
    # an open ring, matching how this app stores/edits polygons elsewhere.
    if ring[0] == ring[-1]:
        ring = ring[:-1]
    return ring
