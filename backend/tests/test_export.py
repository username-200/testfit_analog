from __future__ import annotations

import csv
import io

SCENARIO_PAYLOAD = {
    "name": "Baseline",
    "inputs": {
        "site": {
            "boundary": {
                "type": "Polygon",
                "coordinates": [[[0, 0], [120, 0], [120, 100], [0, 100], [0, 0]]],
            }
        },
        "buildings": [
            {
                "id": "building-1",
                "shape": {"type": "rectangle", "width_m": 40, "depth_m": 20, "position": [60, 50], "rotation_deg": 0},
                "floors_above_ground": 9,
                "floor_height_m": 3.2,
                "efficiency_ratio": 0.8,
                "units_count": 72,
                "parking_spaces": 36,
            }
        ],
    },
    "rules": [],
}


def _prep_calculated_scenario(client, auth_headers):
    headers = auth_headers()
    project = client.post("/projects", json={"name": "ExportProj"}, headers=headers).json()
    scenario = client.post(f"/projects/{project['id']}/scenarios", json=SCENARIO_PAYLOAD, headers=headers).json()
    client.post(f"/scenarios/{scenario['id']}/calculate", headers=headers)
    return scenario["id"], headers


def test_export_json(client, auth_headers):
    scenario_id, headers = _prep_calculated_scenario(client, auth_headers)
    resp = client.get(f"/scenarios/{scenario_id}/export/json", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["indicators"]["total_units"] == 72


def test_export_geojson(client, auth_headers):
    scenario_id, headers = _prep_calculated_scenario(client, auth_headers)
    resp = client.get(f"/scenarios/{scenario_id}/export/geojson", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) == 2  # 1 building + site boundary


def test_export_csv(client, auth_headers):
    scenario_id, headers = _prep_calculated_scenario(client, auth_headers)
    resp = client.get(f"/scenarios/{scenario_id}/export/csv", headers=headers)
    assert resp.status_code == 200
    rows = list(csv.reader(io.StringIO(resp.text)))
    header = rows[0]
    assert "building_id" in header
    assert rows[1][0] == "building-1"


def test_export_without_calculation_404(client, auth_headers):
    headers = auth_headers()
    project = client.post("/projects", json={"name": "ExportProj2"}, headers=headers).json()
    scenario = client.post(f"/projects/{project['id']}/scenarios", json=SCENARIO_PAYLOAD, headers=headers).json()
    resp = client.get(f"/scenarios/{scenario['id']}/export/json", headers=headers)
    assert resp.status_code == 404
