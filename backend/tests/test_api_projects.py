from __future__ import annotations

import json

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
    "rules": [
        {"id": "r1", "type": "max_height", "enabled": True, "severity": "error", "params": {"max_height_m": 55}}
    ],
}


def test_create_and_list_project(client, auth_headers):
    headers = auth_headers()
    resp = client.post("/projects", json={"name": "Complex A", "description": "test"}, headers=headers)
    assert resp.status_code == 201
    project_id = resp.json()["id"]

    listed = client.get("/projects", headers=headers)
    assert listed.status_code == 200
    assert any(p["id"] == project_id for p in listed.json())


def test_project_not_visible_to_other_user(client, auth_headers):
    owner_headers = auth_headers("owner@example.com")
    other_headers = auth_headers("other@example.com")
    resp = client.post("/projects", json={"name": "Private"}, headers=owner_headers)
    project_id = resp.json()["id"]

    forbidden = client.get(f"/projects/{project_id}", headers=other_headers)
    assert forbidden.status_code == 403


def test_full_scenario_lifecycle_and_calculation(client, auth_headers):
    headers = auth_headers()
    project = client.post("/projects", json={"name": "Complex B"}, headers=headers).json()

    created = client.post(f"/projects/{project['id']}/scenarios", json=SCENARIO_PAYLOAD, headers=headers)
    assert created.status_code == 201
    scenario = created.json()

    calc = client.post(f"/scenarios/{scenario['id']}/calculate", headers=headers)
    assert calc.status_code == 200
    body = calc.json()
    assert body["indicators"]["total_units"] == 72
    assert body["errors"] == []

    result = client.get(f"/scenarios/{scenario['id']}/result", headers=headers)
    assert result.status_code == 200
    assert result.json()["indicators"]["total_gross_floor_area_m2"] == 7200.0


def test_calculate_without_scenario_data_returns_404_for_result(client, auth_headers):
    headers = auth_headers()
    project = client.post("/projects", json={"name": "Complex C"}, headers=headers).json()
    created = client.post(f"/projects/{project['id']}/scenarios", json=SCENARIO_PAYLOAD, headers=headers)
    scenario = created.json()
    resp = client.get(f"/scenarios/{scenario['id']}/result", headers=headers)
    assert resp.status_code == 404


def test_scenario_copy(client, auth_headers):
    headers = auth_headers()
    project = client.post("/projects", json={"name": "Complex D"}, headers=headers).json()
    created = client.post(f"/projects/{project['id']}/scenarios", json=SCENARIO_PAYLOAD, headers=headers).json()

    copy = client.post(f"/scenarios/{created['id']}/copy", headers=headers)
    assert copy.status_code == 201
    assert copy.json()["parent_scenario_id"] == created["id"]


def test_compare_scenarios(client, auth_headers):
    headers = auth_headers()
    project = client.post("/projects", json={"name": "Complex E"}, headers=headers).json()
    s1 = client.post(f"/projects/{project['id']}/scenarios", json=SCENARIO_PAYLOAD, headers=headers).json()
    s2 = client.post(f"/projects/{project['id']}/scenarios", json=SCENARIO_PAYLOAD, headers=headers).json()
    client.post(f"/scenarios/{s1['id']}/calculate", headers=headers)

    resp = client.get(f"/projects/{project['id']}/compare", params={"scenario_ids": f"{s1['id']},{s2['id']}"}, headers=headers)
    assert resp.status_code == 200
    rows = resp.json()["rows"]
    assert rows[0]["status"] == "done"
    assert rows[1]["error"] == "Not calculated yet"


def test_scenario_requires_efficiency_ratio(client, auth_headers):
    headers = auth_headers()
    project = client.post("/projects", json={"name": "Complex G"}, headers=headers).json()
    payload = json.loads(json.dumps(SCENARIO_PAYLOAD))
    del payload["inputs"]["buildings"][0]["efficiency_ratio"]
    resp = client.post(f"/projects/{project['id']}/scenarios", json=payload, headers=headers)
    assert resp.status_code == 422


def test_scenario_requires_units_count_or_avg_unit_area(client, auth_headers):
    headers = auth_headers()
    project = client.post("/projects", json={"name": "Complex H"}, headers=headers).json()
    payload = json.loads(json.dumps(SCENARIO_PAYLOAD))
    del payload["inputs"]["buildings"][0]["units_count"]
    resp = client.post(f"/projects/{project['id']}/scenarios", json=payload, headers=headers)
    assert resp.status_code == 422

    payload["inputs"]["buildings"][0]["avg_unit_area_m2"] = 80
    resp2 = client.post(f"/projects/{project['id']}/scenarios", json=payload, headers=headers)
    assert resp2.status_code == 201


def test_scenario_accepts_cadastral_number_as_informational_only(client, auth_headers):
    headers = auth_headers()
    project = client.post("/projects", json={"name": "Complex I"}, headers=headers).json()
    payload = json.loads(json.dumps(SCENARIO_PAYLOAD))
    payload["inputs"]["site"]["cadastral_number"] = "77:01:0001001:1"
    resp = client.post(f"/projects/{project['id']}/scenarios", json=payload, headers=headers)
    assert resp.status_code == 201
    assert resp.json()["inputs"]["site"]["cadastral_number"] == "77:01:0001001:1"


def test_editor_can_edit_viewer_cannot(client, auth_headers):
    owner_headers = auth_headers("owner2@example.com")
    editor_headers = auth_headers("editor2@example.com")
    viewer_headers = auth_headers("viewer2@example.com")
    project = client.post("/projects", json={"name": "Complex F"}, headers=owner_headers).json()

    client.post(f"/projects/{project['id']}/members", json={"email": "editor2@example.com", "role": "editor"}, headers=owner_headers)
    client.post(f"/projects/{project['id']}/members", json={"email": "viewer2@example.com", "role": "viewer"}, headers=owner_headers)

    created = client.post(f"/projects/{project['id']}/scenarios", json=SCENARIO_PAYLOAD, headers=editor_headers)
    assert created.status_code == 201

    denied = client.post(f"/projects/{project['id']}/scenarios", json=SCENARIO_PAYLOAD, headers=viewer_headers)
    assert denied.status_code == 403
