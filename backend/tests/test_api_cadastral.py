from __future__ import annotations

from unittest.mock import patch

from app.services.cadastral import CadastralLookupError


def test_lookup_requires_auth(client):
    resp = client.get("/cadastral/lookup", params={"number": "77:01:0001001:1"})
    assert resp.status_code == 401


def test_lookup_success(client, auth_headers):
    headers = auth_headers()
    ring = [[37.60, 55.75], [37.61, 55.75], [37.61, 55.76], [37.60, 55.76]]
    with patch("app.api.routes.cadastral.fetch_parcel_boundary_wgs84", return_value=ring):
        resp = client.get("/cadastral/lookup", params={"number": "77:01:0001001:1"}, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["boundary"]["type"] == "Polygon"
    coords = body["boundary"]["coordinates"][0]
    assert coords[0] == coords[-1]  # closed ring
    assert len(coords) == 5
    assert body["cadastral_number"] == "77:01:0001001:1"


def test_lookup_not_found_returns_502_with_message(client, auth_headers):
    headers = auth_headers()
    with patch(
        "app.api.routes.cadastral.fetch_parcel_boundary_wgs84",
        side_effect=CadastralLookupError("Участок не найден на НСПД."),
    ):
        resp = client.get("/cadastral/lookup", params={"number": "77:01:0001001:1"}, headers=headers)
    assert resp.status_code == 502
    assert "не найден" in resp.json()["detail"]
