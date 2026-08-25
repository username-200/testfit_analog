import { api, getToken } from "../api.js";
import { navigate } from "../router.js";
import { renderTopbar } from "../layout.js";
import { renderMap2D } from "../map2d.js";

let map3dHandle = null;

function indicatorCard(label, value, unit = "") {
  const display = value === null || value === undefined ? "—" : `${value}${unit}`;
  return `<div class="indicator"><div class="label">${label}</div><div class="value">${display}</div></div>`;
}

function issueItem(issue) {
  return `<li class="${issue.severity}">
    <strong>${issue.type}</strong>${issue.building_id ? ` (корпус: ${issue.building_id})` : ""}<br>
    ${issue.message}
  </li>`;
}

export async function renderResultPage(container, { scenarioId }) {
  renderTopbar();
  container.innerHTML = `<div class="panel"><span class="spinner"></span> Загрузка...</div>`;

  let scenario;
  try {
    scenario = await api.get(`/scenarios/${scenarioId}`);
  } catch (err) {
    container.innerHTML = `<div class="panel error-banner">${err.message}</div>`;
    return;
  }

  let result = null;
  let resultError = null;
  try {
    result = await api.get(`/scenarios/${scenarioId}/result`);
  } catch (err) {
    resultError = err;
  }

  container.innerHTML = `
    <div class="panel">
      <p><a href="#/projects/${scenario.project_id}">&larr; К проекту</a></p>
      <div class="building-row-title">
        <h1 style="margin:0">${scenario.name}</h1>
        <div>
          <button id="edit-btn" class="secondary">Редактировать</button>
          <button id="calculate-btn">Рассчитать</button>
        </div>
      </div>
    </div>
    <div id="result-body"></div>
  `;

  document.getElementById("edit-btn").addEventListener("click", () =>
    navigate(`/scenarios/${scenarioId}/edit`)
  );
  document.getElementById("calculate-btn").addEventListener("click", async () => {
    const btn = document.getElementById("calculate-btn");
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner"></span> Расчёт...`;
    try {
      result = await api.post(`/scenarios/${scenarioId}/calculate`, {});
      renderBody();
    } catch (err) {
      document.getElementById("result-body").innerHTML = `<div class="error-banner">${err.message}</div>`;
    } finally {
      btn.disabled = false;
      btn.textContent = "Рассчитать";
    }
  });

  renderBody();

  function renderBody() {
    const body = document.getElementById("result-body");
    if (!result) {
      body.innerHTML = `<div class="panel info-banner">
        Расчёт для этого сценария ещё не выполнялся. Нажмите «Рассчитать», чтобы получить параметрическую модель и показатели.
      </div>`;
      return;
    }

    const ind = result.indicators;
    body.innerHTML = `
      <div class="panel">
        <h2>Технико-экономические показатели</h2>
        <div class="indicator-grid">
          ${indicatorCard("Площадь участка", ind.site_area_m2, " м²")}
          ${indicatorCard("Площадь застройки", ind.total_footprint_area_m2, " м²")}
          ${indicatorCard("% застройки", (ind.building_coverage_ratio * 100).toFixed(1), "%")}
          ${indicatorCard("Общая площадь (брутто)", ind.total_gross_floor_area_m2, " м²")}
          ${indicatorCard("Полезная площадь", ind.total_usable_area_m2, " м²")}
          ${indicatorCard("Квартир", ind.total_units)}
          ${indicatorCard("Машино-мест", ind.total_parking_spaces)}
          ${indicatorCard("Корпусов", ind.buildings_count)}
        </div>
      </div>

      <div class="panel">
        <div class="building-row-title">
          <h2 style="margin:0">2D-план</h2>
          <label style="display:flex;align-items:center;gap:6px;margin:0"><input type="checkbox" id="toggle-3d"> Показать 3D (опционально)</label>
        </div>
        <div id="map2d"></div>
        <div id="map3d" style="display:none;margin-top:10px"></div>
        <p class="hint">Локальная плоская система координат (метры), без привязки к реальным географическим координатам — см. README.</p>
        ${
          result.inputs.site?.cadastral_number
            ? `<p class="hint">Кадастровый номер (справочно): <strong>${result.inputs.site.cadastral_number}</strong>
                <button type="button" class="secondary" id="open-pkk-result-btn" style="margin-left:8px">Открыть на ПКК Росреестра ↗</button></p>`
            : ""
        }
      </div>

      <div class="panel">
        <h2>Предупреждения и ошибки</h2>
        ${
          result.errors.length === 0 && result.warnings.length === 0
            ? '<p class="hint">Нет ошибок и предупреждений.</p>'
            : `<ul class="issue-list">
                ${result.errors.map(issueItem).join("")}
                ${result.warnings.map(issueItem).join("")}
              </ul>`
        }
      </div>

      <div class="panel">
        <h2>Корпуса</h2>
        <table>
          <thead><tr><th>ID</th><th>Этажей</th><th>Высота, м</th><th>Площадь застройки, м²</th><th>Общая, м²</th><th>Полезная, м²</th><th>Квартир</th><th>М/мест</th></tr></thead>
          <tbody>
            ${result.buildings
              .map(
                (b) => `<tr>
              <td>${b.name || b.id}</td>
              <td>${b.floors_above_ground}</td>
              <td>${b.height_m}</td>
              <td>${b.footprint_area_m2}</td>
              <td>${b.gross_floor_area_m2}</td>
              <td>${b.usable_area_m2 ?? "—"}</td>
              <td>${b.units_count ?? "—"}</td>
              <td>${b.parking_spaces ?? "—"}</td>
            </tr>`
              )
              .join("")}
          </tbody>
        </table>
        <details style="margin-top:10px">
          <summary class="hint" style="cursor:pointer">Показать формулы расчёта (лог)</summary>
          ${result.buildings
            .map((b) => `<p><strong>${b.id}</strong><br>${b.formula_log.join("<br>")}</p>`)
            .join("")}
        </details>
      </div>

      <div class="panel">
        <h2>Экспорт</h2>
        <button class="secondary" id="export-json">JSON</button>
        <button class="secondary" id="export-geojson">GeoJSON</button>
        <button class="secondary" id="export-csv">CSV (ТЭП)</button>
      </div>
    `;

    renderMap2D("map2d", {
      site: result.inputs.site,
      buildings: result.buildings,
      restrictedZones: result.inputs.situational?.restricted_zones || [],
      issues: [...result.errors, ...result.warnings],
    });

    const pkkBtn = document.getElementById("open-pkk-result-btn");
    if (pkkBtn) {
      pkkBtn.addEventListener("click", () => {
        const number = result.inputs.site.cadastral_number;
        const url = `https://pkk.rosreestr.ru/#/search/${encodeURIComponent(number)}`;
        window.open(url, "_blank", "noopener,noreferrer");
      });
    }

    document.getElementById("toggle-3d").addEventListener("change", async (e) => {
      const el3d = document.getElementById("map3d");
      if (e.target.checked) {
        el3d.style.display = "";
        const { renderMap3D } = await import("../map3d.js");
        map3dHandle = await renderMap3D("map3d", { site: result.inputs.site, buildings: result.buildings });
      } else {
        el3d.style.display = "none";
        if (map3dHandle) map3dHandle.dispose();
        map3dHandle = null;
      }
    });

    for (const [id, fmt] of [
      ["export-json", "json"],
      ["export-geojson", "geojson"],
      ["export-csv", "csv"],
    ]) {
      document.getElementById(id).addEventListener("click", () => downloadExport(scenarioId, fmt));
    }
  }
}

async function downloadExport(scenarioId, fmt) {
  const resp = await api.raw(`/scenarios/${scenarioId}/export/${fmt}`);
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `scenario-${scenarioId}.${fmt === "geojson" ? "geojson" : fmt}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
