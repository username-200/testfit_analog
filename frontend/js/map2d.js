// 2D site plan rendered with Leaflet in CRS.Simple mode - i.e. plain
// planar (x, y) meters, not geographic lat/lon. There is no tile layer:
// the plan is fully self-contained and needs no network access or map
// service. See README.md "Coordinate system" for the rationale.
import "../vendor/leaflet/leaflet.js";
/* global L */

function toLatLng([x, y]) {
  return [y, x];
}

function ringToLatLngs(coordinates) {
  // GeoJSON Polygon: coordinates[0] is the exterior ring
  return coordinates[0].map(toLatLng);
}

export function renderMap2D(containerId, { site, buildings = [], restrictedZones = [], issues = [] }) {
  const container = document.getElementById(containerId);
  if (!container) return null;
  container.innerHTML = "";

  const map = L.map(containerId, {
    crs: L.CRS.Simple,
    attributionControl: false,
    zoomControl: true,
  });

  const layers = [];

  if (site && site.boundary) {
    const siteLayer = L.polygon(ringToLatLngs(site.boundary.coordinates), {
      color: "#4fa3e3",
      weight: 2,
      fillOpacity: 0.03,
    }).bindTooltip("Участок", { sticky: true });
    siteLayer.addTo(map);
    layers.push(siteLayer);
  }

  for (const zone of restrictedZones) {
    const zoneLayer = L.polygon(ringToLatLngs(zone.coordinates), {
      color: "#e0645a",
      weight: 1,
      fillOpacity: 0.15,
      dashArray: "4 4",
    }).bindTooltip("Зона ограничений", { sticky: true });
    zoneLayer.addTo(map);
    layers.push(zoneLayer);
  }

  const issuesByBuilding = {};
  for (const issue of issues) {
    if (!issue.building_id) continue;
    const existing = issuesByBuilding[issue.building_id];
    if (!existing || (existing !== "error" && issue.severity === "error")) {
      issuesByBuilding[issue.building_id] = issue.severity;
    }
  }

  for (const b of buildings) {
    const severity = issuesByBuilding[b.id];
    const color = severity === "error" ? "#e0645a" : severity === "warning" ? "#e0b84a" : "#6fd0a8";
    const buildingLayer = L.polygon(ringToLatLngs(b.footprint.coordinates), {
      color,
      weight: 2,
      fillOpacity: 0.35,
    }).bindTooltip(
      `${b.name || b.id}<br>${b.floors_above_ground} эт. / ${b.height_m} м<br>${b.footprint_area_m2} м²`,
      { sticky: true }
    );
    buildingLayer.addTo(map);
    layers.push(buildingLayer);
  }

  if (layers.length) {
    const group = L.featureGroup(layers);
    map.fitBounds(group.getBounds(), { padding: [20, 20] });
  } else {
    map.setView([0, 0], 0);
  }

  return map;
}
