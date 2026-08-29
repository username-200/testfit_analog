"""Geometry helpers built on Shapely.

Everything here operates on plain planar (x, y) coordinates in meters -
the "local coordinate system" described in README.md. No real geodesy
(precise map projections, datum handling) is performed; that is out of
scope for the MVP (see spec §9). The one deliberate exception is
`lonlat_ring_to_local_meters`, a simple approximation used solely to
turn a WGS84 boundary fetched from the cadastral map (app.services.
cadastral) into this app's local meters - see that function's docstring
and README "Cadastral map reference" for the accuracy tradeoff.
"""
from __future__ import annotations

import math

from shapely.affinity import rotate, translate
from shapely.geometry import Polygon as ShapelyPolygon
from shapely.geometry import shape as shapely_shape
from shapely.validation import explain_validity


class GeometryError(ValueError):
    """Raised when a user-supplied geometry cannot be interpreted."""


def polygon_from_geojson(geojson_polygon: dict) -> ShapelyPolygon:
    try:
        poly = shapely_shape(geojson_polygon)
    except Exception as exc:  # noqa: BLE001 - surface as a clear geometry error
        raise GeometryError(f"Invalid polygon geometry: {exc}") from exc
    if not isinstance(poly, ShapelyPolygon):
        raise GeometryError("Geometry must be a Polygon")
    if not poly.is_valid:
        raise GeometryError(f"Polygon is not valid: {explain_validity(poly)}")
    if poly.area <= 0:
        raise GeometryError("Polygon has zero or negative area")
    return poly


def polygon_to_geojson(poly: ShapelyPolygon) -> dict:
    x, y = poly.exterior.coords.xy
    return {
        "type": "Polygon",
        "coordinates": [[[round(px, 4), round(py, 4)] for px, py in zip(x, y)]],
    }


def rectangle_footprint(width_m: float, depth_m: float, position: list[float], rotation_deg: float) -> ShapelyPolygon:
    half_w, half_d = width_m / 2, depth_m / 2
    box = ShapelyPolygon(
        [(-half_w, -half_d), (half_w, -half_d), (half_w, half_d), (-half_w, half_d)]
    )
    box = rotate(box, rotation_deg, origin=(0, 0), use_radians=False)
    box = translate(box, xoff=position[0], yoff=position[1])
    return box


def polygon_footprint(coordinates: list[list[float]]) -> ShapelyPolygon:
    pts = [tuple(pt) for pt in coordinates]
    if pts[0] != pts[-1]:
        pts = pts + [pts[0]]
    poly = ShapelyPolygon(pts)
    if not poly.is_valid:
        raise GeometryError(f"Building polygon is not valid: {explain_validity(poly)}")
    if poly.area <= 0:
        raise GeometryError("Building polygon has zero or negative area")
    return poly


def min_distance_to_boundary(footprint: ShapelyPolygon, site: ShapelyPolygon) -> float:
    """Minimum distance from the footprint to the site's boundary line
    (not the polygon interior) - i.e. how close the building is to the
    edge of the site."""
    return footprint.distance(site.exterior)


def is_within(footprint: ShapelyPolygon, site: ShapelyPolygon) -> bool:
    return site.contains(footprint) or site.equals(footprint)


def intersects_any(footprint: ShapelyPolygon, others: list[ShapelyPolygon]) -> bool:
    return any(footprint.intersects(o) for o in others)


_EARTH_RADIUS_M = 6371000.0


def lonlat_ring_to_local_meters(ring: list[list[float]]) -> tuple[list[list[float]], tuple[float, float]]:
    """Projects a WGS84 [lon, lat] ring to local planar meters using a
    simple equirectangular approximation centered on the ring's own
    centroid (not a real geodetic projection - no MSK/UTM zone lookup,
    no ellipsoid). Good enough for a single parcel (up to a few km
    across): the distortion this introduces is a small fraction of a
    percent of area at that scale. Returns (local_ring, (lon0, lat0))
    where (lon0, lat0) is the reference point the ring was centered on.
    """
    if not ring:
        raise GeometryError("Empty coordinate ring")
    lon0 = sum(p[0] for p in ring) / len(ring)
    lat0 = sum(p[1] for p in ring) / len(ring)
    lat0_rad = math.radians(lat0)
    local_ring = [
        [
            round(math.radians(lon - lon0) * _EARTH_RADIUS_M * math.cos(lat0_rad), 3),
            round(math.radians(lat - lat0) * _EARTH_RADIUS_M, 3),
        ]
        for lon, lat in ring
    ]
    return local_ring, (lon0, lat0)
