import { api } from "../api.js";
import { getQueryParams } from "../router.js";
import { renderTopbar } from "../layout.js";

export async function renderCompare(container, { projectId }) {
  renderTopbar();
  const ids = getQueryParams().get("ids") || "";
  container.innerHTML = `<div class="panel"><span class="spinner"></span> Загрузка...</div>`;

  let data;
  try {
    data = await api.get(`/projects/${projectId}/compare`, { params: { scenario_ids: ids } });
  } catch (err) {
    container.innerHTML = `<div class="panel error-banner">${err.message}</div>`;
    return;
  }

  const rows = data.rows;
  container.innerHTML = `
    <div class="panel">
      <p><a href="#/projects/${projectId}">&larr; К проекту</a></p>
      <h1>Сравнение сценариев</h1>
      <div style="overflow-x:auto">
      <table>
        <thead>
          <tr>
            <th>Сценарий</th>
            <th>Статус</th>
            <th>Площадь застройки, м²</th>
            <th>Общая площадь, м²</th>
            <th>Кол-во квартир</th>
            <th>Машино-мест</th>
            <th>% застройки</th>
            <th>Предупреждения</th>
            <th>Ошибки</th>
          </tr>
        </thead>
        <tbody>
          ${rows
            .map((r) => {
              if (r.error) {
                return `<tr><td>${r.name || r.scenario_id}</td><td colspan="8" class="hint">${r.error}</td></tr>`;
              }
              const ind = r.indicators;
              return `<tr>
                <td><a href="#/scenarios/${r.scenario_id}">${r.name}</a></td>
                <td><span class="badge ${r.errors_count ? "error" : "ok"}">${r.status}</span></td>
                <td>${ind.total_footprint_area_m2}</td>
                <td>${ind.total_gross_floor_area_m2}</td>
                <td>${ind.total_units ?? "—"}</td>
                <td>${ind.total_parking_spaces ?? "—"}</td>
                <td>${(ind.building_coverage_ratio * 100).toFixed(1)}%</td>
                <td>${r.warnings_count}</td>
                <td>${r.errors_count}</td>
              </tr>`;
            })
            .join("")}
        </tbody>
      </table>
      </div>
    </div>
  `;
}
