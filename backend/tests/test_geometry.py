from __future__ import annotations

import pytest

from app.services import geometry as geo


def test_polygon_from_geojson_square():
    gj = {"type": "Polygon", "coordinates": [[[0, 0], [100, 0], [100, 80], [0, 80], [0, 0]]]}
    poly = geo.polygon_from_geojson(gj)
    assert poly.area == pytest.approx(8000)


def test_polygon_from_geojson_invalid_shape_raises():
    with pytest.raises(geo.GeometryError):
        geo.polygon_from_geojson({"type": "Point", "coordinates": [0, 0]})


def test_polygon_from_geojson_self_intersecting_raises():
    bowtie = {"type": "Polygon", "coordinates": [[[0, 0], [10, 10], [10, 0], [0, 10], [0, 0]]]}
    with pytest.raises(geo.GeometryError):
        geo.polygon_from_geojson(bowtie)


def test_rectangle_footprint_area_and_position():
    box = geo.rectangle_footprint(width_m=20, depth_m=10, position=[50, 50], rotation_deg=0)
    assert box.area == pytest.approx(200)
    assert box.centroid.x == pytest.approx(50)
    assert box.centroid.y == pytest.approx(50)


def test_rectangle_footprint_rotation_preserves_area():
    box = geo.rectangle_footprint(width_m=20, depth_m=10, position=[0, 0], rotation_deg=37)
    assert box.area == pytest.approx(200)


def test_polygon_to_geojson_roundtrip():
    box = geo.rectangle_footprint(width_m=10, depth_m=10, position=[5, 5], rotation_deg=0)
    gj = geo.polygon_to_geojson(box)
    poly2 = geo.polygon_from_geojson(gj)
    assert poly2.area == pytest.approx(box.area)


def test_min_distance_to_boundary():
    site = geo.polygon_from_geojson(
        {"type": "Polygon", "coordinates": [[[0, 0], [100, 0], [100, 100], [0, 100], [0, 0]]]}
    )
    building = geo.rectangle_footprint(width_m=10, depth_m=10, position=[10, 50], rotation_deg=0)
    # left edge of building at x=5, site boundary at x=0 -> distance 5
    assert geo.min_distance_to_boundary(building, site) == pytest.approx(5)


def test_is_within():
    site = geo.polygon_from_geojson(
        {"type": "Polygon", "coordinates": [[[0, 0], [100, 0], [100, 100], [0, 100], [0, 0]]]}
    )
    inside = geo.rectangle_footprint(width_m=10, depth_m=10, position=[50, 50], rotation_deg=0)
    outside = geo.rectangle_footprint(width_m=10, depth_m=10, position=[150, 150], rotation_deg=0)
    assert geo.is_within(inside, site) is True
    assert geo.is_within(outside, site) is False
