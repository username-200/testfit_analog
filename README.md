# Site Configurator (testfit_analog)

Online configurator for a parametric building / residential-complex model:
you enter site, geometry, technical and situational parameters plus your
own declarative rules, the server computes footprints, floor areas and
basic feasibility indicators, and returns a structured result with a
2D plan, warnings/errors, and JSON/GeoJSON/CSV export.

It is a functional analog of TestFit.io's site-planning shell, built from
open/self-hosted components — **not** a reimplementation of TestFit's
proprietary layers (built-in US zoning datasets, a market-priced financial
pro forma, geodetic cut/fill). See [Scope and limitations](#scope-and-limitations).

## What this program does *not* do

This is stated explicitly because it is easy to misread a feasibility tool
as more authoritative than it is:

- It does **not** know or apply any building code, zoning ordinance, SNiP,
  GOST, SanPiN, insolation requirement, or other regulation. All numeric
  thresholds live in the **rules** you define yourself (§ [Rules](#rules-format));
  if you don't define a rule, that aspect is simply never checked.
- It does **not** claim or imply automatic legal/regulatory compliance.
  A scenario with zero warnings/errors means "no *user-defined* rule was
  violated" - nothing more.
- It never invents a value you didn't supply. The fields a building needs
  for its core ТЭП (`efficiency_ratio`, and either `units_count` or
  `avg_unit_area_m2`) are **required** - the API rejects saving a scenario
  without them (see [Mandatory fields](#mandatory-fields)) rather than
  quietly computing a partial result. Anything not required that's still
  missing (e.g. `parking_spaces`) leaves the dependent output field `null`
  with a warning explaining why - never guessed or defaulted.
- It is not a BIM tool. There is no IFC, no structural/MEP model, no
  clash detection - only footprints, floor counts, and derived areas.
- The 2D plan uses a **local planar coordinate system in meters**, not
  real-world geographic coordinates. See [Coordinate system](#coordinate-system).

## Architecture

```
backend/   FastAPI + SQLAlchemy + Shapely REST API, all calculations run here
frontend/  Static HTML/CSS/vanilla-JS SPA (no build step), Leaflet for the
           2D plan, optional Three.js for 3D extrusion
docker-compose.yml   backend + Nginx-served frontend (reverse-proxies /api)
```

Everything expensive (geometry, rules, area math, export generation) runs
server-side, per the hard requirement that the client stay usable on a weak
PC: no 3D by default, no bundler, static assets under ~1 MB gzip aside from
the optional Three.js module which is only fetched if you enable 3D.

## Quick start (Docker Compose)

```bash
cp .env.example .env
# generate a real secret and put it in .env as JWT_SECRET_KEY:
python3 -c "import secrets; print(secrets.token_urlsafe(48))"

docker compose up --build
```

Open `http://localhost:8080`. The backend listens on `http://localhost:8080/api`
(proxied by Nginx; it is not published directly by default). SQLite data
persists in the `backend-data` named volume.

To stop: `docker compose down` (add `-v` to also delete the database volume).

## Local development (without Docker)

Backend:

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
JWT_SECRET_KEY=dev-secret DATABASE_URL=sqlite:///./data/app.db \
  uvicorn app.main:app --reload --port 8000
```

Run the test suite (43 tests covering geometry, rules, calculation formulas,
and the API):

```bash
cd backend && source .venv/bin/activate && pytest
```

Frontend (static files, no build step - any static server works):

```bash
cd frontend
python3 -m http.server 8080
```

Since the frontend calls the API at `/api/...` by default, either run it
behind a reverse proxy (see `frontend/nginx.conf` for the exact rule) or, for
quick local testing, set `window.API_BASE = "http://localhost:8000"` before
`js/main.js` loads (e.g. via the browser console, or a small inline script
in `index.html` that you don't commit).

## Environment variables

See `.env.example` for the authoritative list. Summary:

| Variable | Required | Default | Notes |
|---|---|---|---|
| `JWT_SECRET_KEY` | yes (unless `DEBUG=true`) | — | Signs auth tokens. No safe default is provided. |
| `DATABASE_URL` | no | `sqlite:///./data/app.db` | Any SQLAlchemy URL; use a `postgresql+psycopg2://...` DSN for a real deployment. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | no | `1440` | JWT lifetime. |
| `CORS_ORIGINS` | no | `http://localhost:8080` | Comma-separated list of allowed browser origins. |
| `DEBUG` | no | `false` | Relaxes the `JWT_SECRET_KEY` requirement for local dev only. |
| `HTTP_PORT` | no | `8080` | Host port the frontend is published on (Compose only). |

No third-party paid service, API key, or external network call is used
anywhere by default - the app is fully self-contained (the 2D map does not
even load map tiles; see below).

## Coordinate system

Site and building geometry are stored as GeoJSON-shaped `Polygon` objects,
but the coordinates are **plain planar (x, y) values in meters** - a local,
user-defined coordinate system, not WGS84 longitude/latitude. This is a
deliberate simplification:

- Shapely can then compute areas and distances exactly, with no map
  projection or geodesy library needed (real geodetic siting/cut-fill is
  explicitly out of scope, see spec).
- The 2D plan (`frontend/js/map2d.js`) renders with Leaflet in
  `CRS.Simple` mode - i.e. as a schematic technical plan, with **no tile
  server and no internet dependency** for the map itself.

If you need to place a scenario on a real map later, that is a separate,
explicitly out-of-scope feature (geocoding/projection module).

## Cadastral map reference

The site form has an optional **cadastral number** field with two buttons.

### "Открыть на ПКК Росреестра" - a plain link, always reliable

Opens the official Public Cadastral Map (`https://pkk.rosreestr.ru/`) in a
new browser tab, pre-searched by that number. This is a plain client-side
`window.open()` - no backend call, no key, no cost, works entirely in the
user's own browser, and cannot break because it doesn't depend on any
particular API shape.

`cadastral_number` (`inputs.site.cadastral_number`) itself is stored purely
as a reference string, exactly like the other situational notes fields -
it is never validated against the registry.

### "Загрузить границы с НСПД" - best-effort boundary auto-fetch

Fills the site boundary polygon automatically from the cadastral number, by
querying NSPD (`nspd.gov.ru`) - Rosreestr's current public cadastral map
portal (the successor to PKK). This is explicitly an **unofficial,
best-effort** feature, not a verified integration, added after confirming
there is no free, documented, officially-supported Rosreestr API for this
(only paid third-party EGRN-data resellers are - see git history / PR
discussion for that research). Concretely:

- `app/services/cadastral.py` calls the same internal search endpoint
  NSPD's own web map uses (`GET .../api/geoportal/v2/search/geoportal`) -
  confirmed by reading the source of the open-source
  [rosreestr2coord](https://github.com/rendrom/rosreestr2coord) project,
  not guessed. It has no published contract, no SLA, and can change,
  rate-limit, or start requiring a CAPTCHA at any time without notice.
- Every failure (parcel not found, service down, timeout, unexpected
  response shape) surfaces a clear Russian-language message and changes
  nothing - manual boundary entry (rectangle or polygon) remains the
  primary, fully-supported path regardless of whether this button works.
- The fetched geometry arrives from NSPD as WGS84 (lon/lat). Since the rest
  of the app works in local planar meters (see
  [Coordinate system](#coordinate-system)), it's converted with
  `geometry.lonlat_ring_to_local_meters` - a simple equirectangular
  approximation centered on the parcel's own centroid, not a real geodetic
  projection (no MSK/UTM zone lookup, no new dependency). For a
  single-parcel scale (tens to low hundreds of meters across) the
  resulting area error is a small fraction of a percent - fine for a
  feasibility estimate, not a substitute for a real survey.
- The user still reviews (and can hand-edit) the filled-in polygon before
  saving, and is prompted to cross-check it against the official PKK link.
- **Not live-tested end-to-end**: this was built and unit-tested (with a
  mocked HTTP layer) in a sandboxed environment whose egress policy blocks
  `nspd.gov.ru` outright, so the real network call has not been exercised
  against the live service. Test it against the real endpoint after you
  deploy, and treat it as experimental until you've confirmed it works
  from your own network.

## Data model

### Scenario input (`ScenarioInputs`)

```
{
  "site": { "boundary": <GeoJSON Polygon, local meters>, "area_m2"?: number,
            "coordinate_system": "local", "cadastral_number"?: string },
  "geometry": { "max_height_m"?, "max_floors"?, "setback_m"?, "orientation_deg"? },
  "technical": { "building_type"?, "structural_scheme"?, "parking": {"spaces"?, "area_m2"?}, "notes"? },
  "situational": { "restricted_zones": [Polygon...], "neighboring_buildings": [Polygon...],
                   "existing_roads": [...], "orientation_note"?, "wind_note"?, "noise_note"?, "notes"? },
  "buildings": [
    {
      "id": "building-1", "name"?,
      "shape": { "type": "rectangle", "width_m", "depth_m", "position": [x,y], "rotation_deg" }
             | { "type": "polygon", "coordinates": [[x,y], ...] },
      "floors_above_ground", "floor_height_m", "basement_floors"?,
      "efficiency_ratio", "units_count"?, "avg_unit_area_m2"?, "parking_spaces"?
    }
  ]
}
```

`?` marks an optional field; `cadastral_number` is covered above. A
rectangular footprint is a first-class shape; any other outline (L-shaped,
U-shaped/П-образная, or fully arbitrary) is expressed as `"type": "polygon"`
with an explicit coordinate list - there is no separate generator for named
shapes beyond the rectangle convenience case.

### Mandatory fields

Every `buildings[]` entry must include `efficiency_ratio`, plus at least
one of `units_count` / `avg_unit_area_m2` - these are exactly the inputs
the calculation engine needs to produce `usable_area_m2` and `units_count`
without guessing. This is enforced by the API itself
(`POST`/`PUT .../scenarios`, `app/schemas/scenario.py`): a request missing
either returns `422` and the scenario is not saved, and the frontend form
mirrors this - the "Создать сценарий"/"Сохранить" button won't submit
until those fields are filled (native HTML5 `required` on
`efficiency_ratio`, plus a client-side check for the units-or-avg-area
pair, with a Russian-language error naming the building and the missing
field). `parking_spaces` and everything else stays genuinely optional -
its output is `null` with a warning, not blocked, since not every scenario
needs parking accounted for.

### Rules format

```json
{ "id": "max_height", "type": "max_height", "enabled": true, "severity": "error",
  "params": { "max_height_m": 55 } }
```

Supported `type` values, and their `params` (see `app/schemas/rules.py`,
served live at `GET /reference/rule-types`): `min_setback_from_boundary`
(`distance_m`), `max_height` (`max_height_m`), `max_floors` (`max_floors`),
`max_building_coverage` (`max_ratio`), `min_distance_between_buildings`
(`distance_m`), `min_site_area` (`min_area_m2`), `parking_ratio`
(`spaces_per_unit`), `no_buildings_in_restricted_zones` (no params),
`min_unit_area` (`min_area_m2`). None of these carry a default numeric
value anywhere in the codebase - you must supply the number.

### Calculation result

Matches the spec's target JSON shape: `id`, `project_id`, `scenario_id`,
`created_at`, `status`, `inputs` (echoed back), `applied_rules`,
`buildings[]` (each with `footprint`, floors, height, areas, and a
`formula_log` of the exact arithmetic used), `indicators` (site/aggregate
ТЭП), `warnings[]`, `errors[]`. See `app/schemas/result.py`.

### Formulas (transparent, no hidden coefficients)

```
height_m               = floors_above_ground * floor_height_m
gross_floor_area_m2    = footprint_area_m2 * floors_above_ground
usable_area_m2         = gross_floor_area_m2 * efficiency_ratio        (only if efficiency_ratio given)
units_count             = floor(usable_area_m2 / avg_unit_area_m2)     (only if not given directly)
building_coverage_ratio = total_footprint_area_m2 / site_area_m2
parking required (rule) = ceil(total_units * spaces_per_unit)
```

Every building's `formula_log` in the API response spells out the same
formulas with the actual numbers substituted, so a result can be checked
by hand.

## API

```
POST   /auth/register
POST   /auth/login
GET    /auth/me
GET    /projects
POST   /projects
GET    /projects/{project_id}
PUT    /projects/{project_id}
DELETE /projects/{project_id}
GET    /projects/{project_id}/members
POST   /projects/{project_id}/members
GET    /projects/{project_id}/scenarios
POST   /projects/{project_id}/scenarios
GET    /projects/{project_id}/compare?scenario_ids=a,b,c
GET    /scenarios/{scenario_id}
PUT    /scenarios/{scenario_id}
DELETE /scenarios/{scenario_id}
GET    /scenarios/{scenario_id}/revisions
POST   /scenarios/{scenario_id}/copy
POST   /scenarios/{scenario_id}/calculate
GET    /scenarios/{scenario_id}/result
GET    /scenarios/{scenario_id}/export/json
GET    /scenarios/{scenario_id}/export/geojson
GET    /scenarios/{scenario_id}/export/csv
GET    /reference/building-types | /structural-schemes | /units | /rule-types
GET    /cadastral/lookup?number=...   # best-effort NSPD boundary fetch, see "Cadastral map reference"
```

Interactive OpenAPI docs are served at `/docs` by FastAPI.

## Roles and access control

`owner` / `editor` / `viewer` per project (the project creator is always
`owner`; `POST /projects/{id}/members` adds others by email). Editors can
create/edit/calculate scenarios; viewers are read-only; only the owner can
manage members or delete the project. This is MVP-level login/password +
JWT auth (spec §2.8) - no OAuth/OIDC yet.

## Testing

`backend/tests/` (pytest) covers: geometry primitives (Shapely wrappers,
including invalid-polygon rejection), every rule type in the rules engine,
the calculation engine against the spec's own worked example (§4/§6:
9-storey, 800 m² footprint -> 7200 m² gross -> 5760 m² usable), missing-data
warning behavior, the full API (auth, projects, roles, scenario lifecycle,
compare, export). Run with `pytest -q` from `backend/` (43 tests).

The frontend was exercised end-to-end with a scripted browser (register ->
create project -> create scenario with a building and a rule -> calculate ->
verify indicators match the formulas -> render 2D plan -> render optional 3D
-> export) during development; there is no automated frontend test in the
repo (kept out of scope for the MVP per the "don't add heavyweight tooling
where not needed" instruction).

## Scope and limitations

Out of scope for this MVP (spec §9) - deliberately not implemented, and not
simulated as if implemented: full BIM/IFC, certified regulatory compliance
checking, precise insolation, CFD wind analysis, acoustics, structural
analysis, MEP/utility networks, a financial model with taxes/loans, a mobile
app, cadastral integration, billing/payments. Building placement is
user-defined (you position each footprint), not solved by a generative
optimizer across thousands of variants - that is one of the things closed
behind TestFit's proprietary R&D and is intentionally not imitated here.

Additional simplifications made for this MVP, documented so they aren't
mistaken for hidden defaults:

- Coordinates are local/planar, not geo-referenced (see above).
- L/U-shaped and other non-rectangular footprints are entered as an
  explicit polygon, not generated from named-shape parameters.
- Calculations run synchronously inside the request (`POST .../calculate`).
  The result model already carries a `status` field (`done`/`error`) so a
  background-worker/queue mode (spec §2.6) can be added later without an
  API-shape change; it isn't needed at MVP scale.
- History is an append-only revision log (`GET /scenarios/{id}/revisions`)
  of input/rule snapshots, not a full diff/branching UI.
- Export (spec UI page 8) is a set of buttons on the scenario result page
  rather than a separate route - the three export formats are one click
  away from the data they export, which needs no dedicated page.

## License

See `LICENSE`.
