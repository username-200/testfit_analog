from __future__ import annotations

import json
import urllib.error
from unittest.mock import MagicMock, patch

import pytest

from app.services import cadastral
from app.services import geometry as geo


def test_normalize_cadastral_number_ok():
    assert cadastral.normalize_cadastral_number(" 77:01:0001001:1 ") == "77:01:0001001:1"


def test_normalize_cadastral_number_rejects_garbage():
    with pytest.raises(cadastral.CadastralLookupError):
        cadastral.normalize_cadastral_number("not-a-number")


def _mock_response(body: dict, status: int = 200):
    mock = MagicMock()
    mock.read.return_value = json.dumps(body).encode("utf-8")
    mock.__enter__.return_value = mock
    mock.__exit__.return_value = False
    return mock


def test_fetch_parcel_boundary_success_polygon():
    body = {
        "data": {
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [[37.60, 55.75], [37.61, 55.75], [37.61, 55.76], [37.60, 55.76], [37.60, 55.75]]
                        ],
                    },
                    "properties": {},
                }
            ]
        }
    }
    with patch("urllib.request.urlopen", return_value=_mock_response(body)):
        ring = cadastral.fetch_parcel_boundary_wgs84("77:01:0001001:1")
    assert len(ring) == 4  # open ring - closing point dropped
    assert ring[0] == [37.60, 55.75]


def test_fetch_parcel_boundary_success_multipolygon_picks_largest_ring():
    body = {
        "data": {
            "features": [
                {
                    "geometry": {
                        "type": "MultiPolygon",
                        "coordinates": [
                            [[[0, 0], [1, 0], [1, 1], [0, 0]]],
                            [[[0, 0], [2, 0], [2, 2], [0, 2], [0, 0]]],
                        ],
                    }
                }
            ]
        }
    }
    with patch("urllib.request.urlopen", return_value=_mock_response(body)):
        ring = cadastral.fetch_parcel_boundary_wgs84("77:01:0001001:1")
    assert len(ring) == 4  # the 5-point ring wins, then closing point dropped


def test_fetch_parcel_boundary_not_found():
    body = {"data": {"features": []}}
    with patch("urllib.request.urlopen", return_value=_mock_response(body)):
        with pytest.raises(cadastral.CadastralLookupError, match="не найден"):
            cadastral.fetch_parcel_boundary_wgs84("77:01:0001001:1")


def test_fetch_parcel_boundary_no_geometry():
    body = {"data": {"features": [{"geometry": {}}]}}
    with patch("urllib.request.urlopen", return_value=_mock_response(body)):
        with pytest.raises(cadastral.CadastralLookupError, match="не вернул границы"):
            cadastral.fetch_parcel_boundary_wgs84("77:01:0001001:1")


def test_fetch_parcel_boundary_network_error():
    with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("no route")):
        with pytest.raises(cadastral.CadastralLookupError, match="Не удалось связаться"):
            cadastral.fetch_parcel_boundary_wgs84("77:01:0001001:1")


def test_fetch_parcel_boundary_http_error():
    err = urllib.error.HTTPError("url", 503, "Service Unavailable", {}, None)
    with patch("urllib.request.urlopen", side_effect=err):
        with pytest.raises(cadastral.CadastralLookupError, match="503"):
            cadastral.fetch_parcel_boundary_wgs84("77:01:0001001:1")


def test_fetch_parcel_boundary_bad_json():
    mock = MagicMock()
    mock.read.return_value = b"<html>captcha</html>"
    mock.__enter__.return_value = mock
    mock.__exit__.return_value = False
    with patch("urllib.request.urlopen", return_value=mock):
        with pytest.raises(cadastral.CadastralLookupError, match="неожиданном формате"):
            cadastral.fetch_parcel_boundary_wgs84("77:01:0001001:1")


def test_fetch_parcel_boundary_rejects_invalid_number_before_request():
    with patch("urllib.request.urlopen") as mocked:
        with pytest.raises(cadastral.CadastralLookupError):
            cadastral.fetch_parcel_boundary_wgs84("not-a-number")
        mocked.assert_not_called()


# --- projection ---------------------------------------------------------


def test_lonlat_ring_to_local_meters_centers_on_centroid():
    ring = [[37.60, 55.75], [37.61, 55.75], [37.61, 55.76], [37.60, 55.76]]
    local, (lon0, lat0) = geo.lonlat_ring_to_local_meters(ring)
    assert lon0 == pytest.approx(37.605)
    assert lat0 == pytest.approx(55.755)
    # centroid of the projected ring should land close to the origin
    cx = sum(p[0] for p in local) / len(local)
    cy = sum(p[1] for p in local) / len(local)
    assert cx == pytest.approx(0, abs=1.0)
    assert cy == pytest.approx(0, abs=1.0)


def test_lonlat_ring_to_local_meters_approximate_scale():
    # ~0.01 deg longitude at ~55.75N should be roughly 0.01 * 111320 * cos(55.75deg) meters
    import math

    ring = [[37.60, 55.75], [37.61, 55.75], [37.61, 55.76], [37.60, 55.76]]
    local, _ = geo.lonlat_ring_to_local_meters(ring)
    width = abs(local[1][0] - local[0][0])
    expected = math.radians(0.01) * 6371000.0 * math.cos(math.radians(55.75))
    assert width == pytest.approx(expected, rel=0.01)


def test_lonlat_ring_to_local_meters_empty_raises():
    with pytest.raises(geo.GeometryError):
        geo.lonlat_ring_to_local_meters([])
