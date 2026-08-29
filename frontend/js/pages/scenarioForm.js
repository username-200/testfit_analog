import { api, ApiError } from "../api.js";
import { navigate } from "../router.js";
import { renderTopbar } from "../layout.js";

let ruleTypesCatalog = [];
let buildingTypes = [];
let structuralSchemes = [];

function closeRing(points) {
  if (points.length && (points[0][0] !== points[points.length - 1][0] || points[0][1] !== points[points.length - 1][1])) {
    return [...points, points[0]];
  }
  return points;
}

function parsePointList(text) {
  const parsed = JSON.parse(text);
  if (!Array.isArray(parsed) || !parsed.every((p) => Array.isArray(p) && p.length === 2)) {
    throw new Error("Ожидается массив пар [x, y]");
  }
  return parsed;
}

function rectanglePolygonCoords(width, depth) {
  return closeRing([[0, 0], [width, 0], [width, depth], [0, depth]]);
}

function siteShapeBlock(existing) {
  const mode = existing && existing._mode === "polygon" ? "polygon" : "rectangle";
  const width = existing?._width ?? 100;
  const depth = existing?._depth ?? 80;
  const polyText = existing ? JSON.stringify(existing.boundary?.coordinates?.[0]?.slice(0, -1) ?? []) : "[[0,0],[100,0],[100,80],[0,80]]";
  return `
    <label>Форма участка</label>
    <select id="site-mode">
      <option value="rectangle" ${mode === "rectangle" ? "selected" : ""}>Прямоугольник (ширина x глубина)</option>
      <option value="polygon" ${mode === "polygon" ? "selected" : ""}>Произвольный полигон (координаты, м)</option>
    </select>
    <div id="site-rectangle-fields" style="${mode === "rectangle" ? "" : "display:none"}">
      <div class="row">
        <div><label>Ширина, м *</label><input type="number" id="site-width" value="${width}" min="1" step="0.1"></div>
        <div><label>Глубина, м *</label><input type="number" id="site-depth" value="${depth}" min="1" step="0.1"></div>
      </div>
    </div>
    <div id="site-polygon-fields" style="${mode === "polygon" ? "" : "display:none"}">
      <label>Координаты контура (JSON, [[x,y], ...], локальная СК в метрах) *</label>
      <textarea id="site-polygon">${polyText}</textarea>
    </div>
    <label>Площадь участка, м² (необязательно; если не указана — вычисляется из контура)</label>
    <input type="number" id="site-area" min="0" step="0.01" value="${existing?.area_m2 ?? ""}">

    <label>Кадастровый номер участка (необязательно)</label>
    <div class="row" style="align-items:flex-end">
      <input id="site-cadastral" placeholder="напр. 77:01:0001001:1" value="${existing?.cadastral_number ?? ""}">
      <button type="button" class="secondary" id="open-pkk-btn" style="flex:0 0 auto">Открыть на ПКК Росреестра ↗</button>
      <button type="button" class="secondary" id="fetch-nspd-btn" style="flex:0 0 auto">Загрузить границы с НСПД ⚠</button>
    </div>
    <div id="nspd-status"></div>
    <p class="hint">
      «Открыть на ПКК» — просто ссылка на официальную карту Росреестра в новой вкладке, для визуальной сверки.<br>
      «Загрузить границы с НСПД» — экспериментальная автозагрузка контура участка с nspd.gov.ru по кадастровому
      номеру: подставит полигон в поле ниже, который затем можно проверить и поправить вручную.
      Это <strong>не официальный API</strong> (внутренний эндпоинт карты Росреестра, без гарантий и SLA) — он может
      не сработать, вернуть капчу или измениться в любой момент; в этом случае просто задайте контур вручную,
      как раньше. Координаты пересчитываются из широты/долготы в локальные метры простым приближением
      (без точной геодезической проекции) — для участка это даёт точность до долей процента по площади,
      но не является точной геодезической съёмкой. Подробнее — в README.
    </p>
  `;
}

function buildingBlock(index, b) {
  const shape = b?.shape || { type: "rectangle" };
  const isRect = shape.type !== "polygon";
  return `
  <div class="building-block" data-building-index="${index}">
    <div class="building-row-title">
      <strong>Корпус ${index + 1}</strong>
      <button type="button" class="secondary remove-building">Удалить</button>
    </div>
    <div class="row">
      <div><label>ID корпуса *</label><input class="b-id" value="${b?.id ?? "building-" + (index + 1)}" required></div>
      <div><label>Название (необязательно)</label><input class="b-name" value="${b?.name ?? ""}"></div>
    </div>
    <label>Форма</label>
    <select class="b-shape-type">
      <option value="rectangle" ${isRect ? "selected" : ""}>Прямоугольник</option>
      <option value="polygon" ${!isRect ? "selected" : ""}>Произвольный полигон / Г-, П-образный (координаты)</option>
    </select>
    <div class="b-rect-fields" style="${isRect ? "" : "display:none"}">
      <div class="row">
        <div><label>Ширина, м</label><input class="b-width" type="number" min="0.1" step="0.1" value="${shape.width_m ?? 20}"></div>
        <div><label>Глубина, м</label><input class="b-depth" type="number" min="0.1" step="0.1" value="${shape.depth_m ?? 15}"></div>
      </div>
      <div class="row">
        <div><label>Центр X, м</label><input class="b-pos-x" type="number" step="0.1" value="${shape.position?.[0] ?? 50}"></div>
        <div><label>Центр Y, м</label><input class="b-pos-y" type="number" step="0.1" value="${shape.position?.[1] ?? 40}"></div>
        <div><label>Поворот, °</label><input class="b-rotation" type="number" step="1" value="${shape.rotation_deg ?? 0}"></div>
      </div>
    </div>
    <div class="b-poly-fields" style="${!isRect ? "" : "display:none"}">
      <label>Координаты контура (JSON, [[x,y], ...], локальная СК)</label>
      <textarea class="b-polygon">${shape.coordinates ? JSON.stringify(shape.coordinates) : "[[40,30],[70,30],[70,50],[55,50],[55,65],[40,65]]"}</textarea>
      <p class="hint">Так задаются Г-образные, П-образные и другие произвольные формы.</p>
    </div>
    <div class="row">
      <div><label>Этажей (надземных) *</label><input class="b-floors" type="number" min="1" value="${b?.floors_above_ground ?? 9}" required></div>
      <div><label>Высота этажа, м *</label><input class="b-floor-height" type="number" min="0.1" step="0.05" value="${b?.floor_height_m ?? 3.0}" required></div>
      <div><label>Подземных этажей</label><input class="b-basement" type="number" min="0" value="${b?.basement_floors ?? 0}"></div>
    </div>
    <div class="row">
      <div><label>Коэфф. эффективности этажа (0-1) *</label><input class="b-efficiency" type="number" min="0.01" max="1" step="0.01" value="${b?.efficiency_ratio ?? ""}" required></div>
      <div><label>Кол-во квартир **</label><input class="b-units" type="number" min="0" value="${b?.units_count ?? ""}"></div>
      <div><label>Средняя площадь квартиры, м² **</label><input class="b-avg-unit" type="number" min="0" step="0.1" value="${b?.avg_unit_area_m2 ?? ""}"></div>
    </div>
    <p class="hint">* обязательно — без него нельзя посчитать полезную площадь.
      ** обязательно заполнить хотя бы одно из двух — без этого нельзя посчитать
      количество квартир и, соответственно, требуемое число машино-мест.</p>
    <label>Машино-мест у корпуса (если задано пользователем)</label>
    <input class="b-parking" type="number" min="0" value="${b?.parking_spaces ?? ""}">
  </div>`;
}

function ruleBlock(index, r) {
  const options = ruleTypesCatalog
    .map((rt) => `<option value="${rt.type}" ${r?.type === rt.type ? "selected" : ""}>${rt.type}</option>`)
    .join("");
  const type = r?.type || ruleTypesCatalog[0]?.type;
  const paramsHtml = paramFieldsHtml(type, r?.params || {});
  return `
  <div class="building-block" data-rule-index="${index}">
    <div class="building-row-title">
      <strong>Правило ${index + 1}</strong>
      <button type="button" class="secondary remove-rule">Удалить</button>
    </div>
    <div class="row">
      <div><label>ID правила</label><input class="r-id" value="${r?.id ?? "rule-" + (index + 1)}"></div>
      <div>
        <label>Тип</label>
        <select class="r-type">${options}</select>
      </div>
      <div>
        <label>Серьёзность</label>
        <select class="r-severity">
          <option value="error" ${r?.severity !== "warning" ? "selected" : ""}>Ошибка (error)</option>
          <option value="warning" ${r?.severity === "warning" ? "selected" : ""}>Предупреждение (warning)</option>
        </select>
      </div>
      <div>
        <label>Включено</label>
        <input type="checkbox" class="r-enabled" ${r?.enabled === false ? "" : "checked"}>
      </div>
    </div>
    <div class="r-params">${paramsHtml}</div>
  </div>`;
}

function paramFieldsHtml(type, params) {
  const schema = (ruleTypesCatalog.find((rt) => rt.type === type) || {}).params || {};
  const keys = Object.keys(schema);
  if (!keys.length) return "<p class='hint'>Для этого правила параметры не требуются.</p>";
  return `<div class="row">${keys
    .map(
      (k) =>
        `<div><label>${k} (${schema[k]})</label><input class="r-param" data-param="${k}" type="number" step="any" value="${params[k] ?? ""}"></div>`
    )
    .join("")}</div>`;
}

function readSiteInput() {
  const mode = document.getElementById("site-mode").value;
  let coords;
  if (mode === "rectangle") {
    const width = parseFloat(document.getElementById("site-width").value);
    const depth = parseFloat(document.getElementById("site-depth").value);
    if (!(width > 0) || !(depth > 0)) throw new Error("Укажите положительные ширину и глубину участка");
    coords = rectanglePolygonCoords(width, depth);
  } else {
    coords = closeRing(parsePointList(document.getElementById("site-polygon").value));
  }
  const areaRaw = document.getElementById("site-area").value;
  const site = {
    boundary: { type: "Polygon", coordinates: [coords] },
    coordinate_system: "local",
  };
  if (areaRaw !== "") site.area_m2 = parseFloat(areaRaw);
  const cadastral = document.getElementById("site-cadastral").value.trim();
  if (cadastral) site.cadastral_number = cadastral;
  return site;
}

function openPublicCadastralMap() {
  const number = document.getElementById("site-cadastral").value.trim();
  const url = number
    ? `https://pkk.rosreestr.ru/#/search/${encodeURIComponent(number)}`
    : "https://pkk.rosreestr.ru/";
  window.open(url, "_blank", "noopener,noreferrer");
}

async function fetchNspdBoundary(container) {
  const numberInput = document.getElementById("site-cadastral");
  const statusBox = document.getElementById("nspd-status");
  const number = numberInput.value.trim();
  if (!number) {
    statusBox.innerHTML = `<div class="error-banner">Сначала укажите кадастровый номер участка.</div>`;
    numberInput.focus();
    return;
  }

  const btn = document.getElementById("fetch-nspd-btn");
  btn.disabled = true;
  const originalLabel = btn.textContent;
  btn.innerHTML = `<span class="spinner"></span> Запрашиваю НСПД...`;
  statusBox.innerHTML = "";

  try {
    const result = await api.get("/cadastral/lookup", { params: { number } });
    const ring = result.boundary.coordinates[0].slice(0, -1); // drop closing point for the editor

    document.getElementById("site-mode").value = "polygon";
    document.getElementById("site-rectangle-fields").style.display = "none";
    document.getElementById("site-polygon-fields").style.display = "";
    const polyField = document.getElementById("site-polygon");
    polyField.value = JSON.stringify(ring);
    polyField.dispatchEvent(new Event("input", { bubbles: true }));

    statusBox.innerHTML = `<div class="info-banner">
      Контур загружен с НСПД (${result.source}). Это неофициальный источник без гарантий — сверьте
      его визуально по ссылке «Открыть на ПКК» и при необходимости поправьте координаты вручную
      перед сохранением. Площадь участка будет пересчитана из этого контура.
    </div>`;
    refreshValidationHighlights(container);
  } catch (err) {
    statusBox.innerHTML = `<div class="error-banner">
      Не удалось загрузить границы с НСПД: ${err.message} Можно задать контур участка вручную выше.
    </div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = originalLabel;
  }
}

function readBuildings() {
  const blocks = document.querySelectorAll("[data-building-index]");
  const buildings = [];
  for (const block of blocks) {
    const shapeType = block.querySelector(".b-shape-type").value;
    let shape;
    if (shapeType === "rectangle") {
      shape = {
        type: "rectangle",
        width_m: parseFloat(block.querySelector(".b-width").value),
        depth_m: parseFloat(block.querySelector(".b-depth").value),
        position: [parseFloat(block.querySelector(".b-pos-x").value), parseFloat(block.querySelector(".b-pos-y").value)],
        rotation_deg: parseFloat(block.querySelector(".b-rotation").value || "0"),
      };
    } else {
      shape = { type: "polygon", coordinates: parsePointList(block.querySelector(".b-polygon").value) };
    }
    const num = (el) => (el.value === "" ? null : parseFloat(el.value));
    const b = {
      id: block.querySelector(".b-id").value.trim(),
      name: block.querySelector(".b-name").value.trim() || null,
      shape,
      floors_above_ground: parseInt(block.querySelector(".b-floors").value, 10),
      floor_height_m: parseFloat(block.querySelector(".b-floor-height").value),
      basement_floors: parseInt(block.querySelector(".b-basement").value || "0", 10),
      efficiency_ratio: num(block.querySelector(".b-efficiency")),
      units_count: block.querySelector(".b-units").value === "" ? null : parseInt(block.querySelector(".b-units").value, 10),
      avg_unit_area_m2: num(block.querySelector(".b-avg-unit")),
      parking_spaces:
        block.querySelector(".b-parking").value === "" ? null : parseInt(block.querySelector(".b-parking").value, 10),
    };
    if (!b.id) throw new Error("У каждого корпуса должен быть ID");
    if (b.efficiency_ratio === null) {
      throw new Error(`Корпус «${b.id}»: не заполнен коэффициент эффективности этажа — без него нельзя посчитать полезную площадь.`);
    }
    if (b.units_count === null && b.avg_unit_area_m2 === null) {
      throw new Error(`Корпус «${b.id}»: заполните «Кол-во квартир» или «Среднюю площадь квартиры» — без этого нельзя посчитать количество квартир.`);
    }
    buildings.push(b);
  }
  return buildings;
}

function readRules() {
  const blocks = document.querySelectorAll("[data-rule-index]");
  const rules = [];
  for (const block of blocks) {
    const params = {};
    block.querySelectorAll(".r-param").forEach((input) => {
      if (input.value !== "") params[input.dataset.param] = parseFloat(input.value);
    });
    rules.push({
      id: block.querySelector(".r-id").value.trim() || `rule-${rules.length + 1}`,
      type: block.querySelector(".r-type").value,
      severity: block.querySelector(".r-severity").value,
      enabled: block.querySelector(".r-enabled").checked,
      params,
    });
  }
  return rules;
}

function readRestrictedZones() {
  const blocks = document.querySelectorAll("[data-zone-index]");
  const zones = [];
  for (const block of blocks) {
    const text = block.querySelector(".zone-polygon").value.trim();
    if (!text) continue;
    zones.push({ type: "Polygon", coordinates: [closeRing(parsePointList(text))] });
  }
  return zones;
}

let buildingCounter = 0;
let ruleCounter = 0;
let zoneCounter = 0;

/** Every field the calculation engine actually needs to produce a full
 * result (not merely "nice to have"), keyed to a human label for the
 * consolidated error message. Kept in one place so the highlighting and
 * the submit-blocking check can never drift apart. */
function collectRequiredFields(root) {
  const items = [];
  const mode = document.getElementById("site-mode")?.value;
  if (mode === "rectangle") {
    items.push({ el: document.getElementById("site-width"), label: "Участок: ширина" });
    items.push({ el: document.getElementById("site-depth"), label: "Участок: глубина" });
  } else if (mode === "polygon") {
    items.push({ el: document.getElementById("site-polygon"), label: "Участок: координаты контура" });
  }
  root.querySelectorAll("[data-building-index]").forEach((block, i) => {
    const n = i + 1;
    items.push({ el: block.querySelector(".b-id"), label: `Корпус ${n}: ID` });
    items.push({ el: block.querySelector(".b-floors"), label: `Корпус ${n}: этажность` });
    items.push({ el: block.querySelector(".b-floor-height"), label: `Корпус ${n}: высота этажа` });
    items.push({ el: block.querySelector(".b-efficiency"), label: `Корпус ${n}: коэфф. эффективности` });
  });
  return items.filter((it) => it.el);
}

/** Fields where at least one of two inputs must be filled. */
function collectOrRequiredPairs(root) {
  const pairs = [];
  root.querySelectorAll("[data-building-index]").forEach((block, i) => {
    const elA = block.querySelector(".b-units");
    const elB = block.querySelector(".b-avg-unit");
    if (elA && elB) {
      pairs.push({ elA, elB, label: `Корпус ${i + 1}: «Кол-во квартир» или «Средняя площадь квартиры»` });
    }
  });
  return pairs;
}

/** Toggles the .needs-input highlight on every required field and
 * returns the list of ones still missing (empty label + element). */
function refreshValidationHighlights(root) {
  const missing = [];
  for (const { el, label } of collectRequiredFields(root)) {
    const empty = el.value.trim() === "";
    el.classList.toggle("needs-input", empty);
    if (empty) missing.push({ el, label });
  }
  for (const { elA, elB, label } of collectOrRequiredPairs(root)) {
    const bothEmpty = elA.value.trim() === "" && elB.value.trim() === "";
    elA.classList.toggle("needs-input", bothEmpty);
    elB.classList.toggle("needs-input", bothEmpty);
    if (bothEmpty) missing.push({ el: elA, label });
  }
  return missing;
}

export async function renderScenarioForm(container, { projectId, scenarioId }) {
  renderTopbar();
  container.innerHTML = `<div class="panel"><span class="spinner"></span> Загрузка...</div>`;

  const isEdit = !!scenarioId;
  let scenario = null;
  try {
    [ruleTypesCatalog, buildingTypes, structuralSchemes] = await Promise.all([
      api.get("/reference/rule-types"),
      api.get("/reference/building-types"),
      api.get("/reference/structural-schemes"),
    ]);
    if (isEdit) scenario = await api.get(`/scenarios/${scenarioId}`);
  } catch (err) {
    container.innerHTML = `<div class="panel error-banner">${err.message}</div>`;
    return;
  }

  const inputs = scenario?.inputs || { site: {}, geometry: {}, technical: {}, situational: {}, buildings: [] };
  const rules = scenario?.rules || [];
  buildingCounter = (inputs.buildings || []).length;
  ruleCounter = rules.length;
  zoneCounter = (inputs.situational?.restricted_zones || []).length;

  container.innerHTML = `
    <div class="panel">
      <h1>${isEdit ? "Редактирование сценария" : "Новый сценарий"}</h1>
      <div id="form-error"></div>
      <form id="scenario-form" novalidate>
        <label>Название сценария</label>
        <input id="scenario-name" value="${scenario?.name ?? "Сценарий 1"}" required>

        <h3>1. Участок (геометрия)</h3>
        ${siteShapeBlock(inputs.site)}

        <h3>2. Геометрические ограничения (информационно)</h3>
        <div class="row">
          <div><label>Макс. высота, м</label><input id="geo-max-height" type="number" step="0.1" value="${inputs.geometry?.max_height_m ?? ""}"></div>
          <div><label>Макс. этажность</label><input id="geo-max-floors" type="number" value="${inputs.geometry?.max_floors ?? ""}"></div>
          <div><label>Отступ от границ, м</label><input id="geo-setback" type="number" step="0.1" value="${inputs.geometry?.setback_m ?? ""}"></div>
          <div><label>Ориентация участка, °</label><input id="geo-orientation" type="number" step="1" value="${inputs.geometry?.orientation_deg ?? ""}"></div>
        </div>
        <p class="hint">Эти значения носят информационный характер. Чтобы они реально проверялись — добавьте соответствующее правило в разделе 5.</p>

        <h3>3. Технические параметры</h3>
        <div class="row">
          <div>
            <label>Тип здания</label>
            <select id="tech-building-type">
              <option value="">— не указано —</option>
              ${buildingTypes.map((t) => `<option ${inputs.technical?.building_type === t ? "selected" : ""}>${t}</option>`).join("")}
            </select>
          </div>
          <div>
            <label>Конструктивная схема</label>
            <select id="tech-structural-scheme">
              <option value="">— не указано —</option>
              ${structuralSchemes.map((t) => `<option ${inputs.technical?.structural_scheme === t ? "selected" : ""}>${t}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="row">
          <div><label>Машино-мест на участке (общее, если не по корпусам)</label><input id="tech-parking-spaces" type="number" min="0" value="${inputs.technical?.parking?.spaces ?? ""}"></div>
          <div><label>Площадь паркинга, м²</label><input id="tech-parking-area" type="number" min="0" step="0.1" value="${inputs.technical?.parking?.area_m2 ?? ""}"></div>
        </div>
        <label>Инженерные ограничения / заметки</label>
        <textarea id="tech-notes">${inputs.technical?.notes ?? ""}</textarea>

        <h3>4. Ситуационные данные (только то, что ввёл пользователь)</h3>
        <div class="row">
          <div><label>Заметка про стороны света</label><input id="sit-orientation-note" value="${inputs.situational?.orientation_note ?? ""}"></div>
          <div><label>Заметка про ветер</label><input id="sit-wind-note" value="${inputs.situational?.wind_note ?? ""}"></div>
          <div><label>Заметка про шум</label><input id="sit-noise-note" value="${inputs.situational?.noise_note ?? ""}"></div>
        </div>
        <label>Прочие заметки (соседние здания, инфраструктура и т.п.)</label>
        <textarea id="sit-notes">${inputs.situational?.notes ?? ""}</textarea>
        <div class="building-row-title"><label style="margin:0">Зоны ограничений (полигоны, м)</label><button type="button" id="add-zone" class="secondary">+ Добавить зону</button></div>
        <div id="zones-container"></div>

        <h3>5. Правила (пользовательские, без встроенных норм)</h3>
        <div id="rules-container"></div>
        <button type="button" id="add-rule" class="secondary">+ Добавить правило</button>

        <h3>6. Корпуса</h3>
        <div id="buildings-container"></div>
        <button type="button" id="add-building" class="secondary">+ Добавить корпус</button>

        <div style="margin-top:20px">
          <button type="submit">${isEdit ? "Сохранить" : "Создать сценарий"}</button>
          <button type="button" class="secondary" id="cancel-btn">Отмена</button>
        </div>
      </form>
    </div>
  `;

  document.getElementById("site-mode").addEventListener("change", (e) => {
    document.getElementById("site-rectangle-fields").style.display = e.target.value === "rectangle" ? "" : "none";
    document.getElementById("site-polygon-fields").style.display = e.target.value === "polygon" ? "" : "none";
  });
  document.getElementById("open-pkk-btn").addEventListener("click", openPublicCadastralMap);
  document.getElementById("fetch-nspd-btn").addEventListener("click", () => fetchNspdBoundary(container));

  const buildingsContainer = document.getElementById("buildings-container");
  const rulesContainer = document.getElementById("rules-container");
  const zonesContainer = document.getElementById("zones-container");

  function addBuilding(b) {
    buildingsContainer.insertAdjacentHTML("beforeend", buildingBlock(buildingCounter++, b));
  }
  function addRule(r) {
    rulesContainer.insertAdjacentHTML("beforeend", ruleBlock(ruleCounter++, r));
  }
  function addZone(coords) {
    const idx = zoneCounter++;
    const text = coords ? JSON.stringify(coords.slice(0, -1)) : "[[10,10],[30,10],[30,30],[10,30]]";
    zonesContainer.insertAdjacentHTML(
      "beforeend",
      `<div class="building-block" data-zone-index="${idx}">
        <div class="building-row-title"><strong>Зона ${idx + 1}</strong><button type="button" class="secondary remove-zone">Удалить</button></div>
        <textarea class="zone-polygon">${text}</textarea>
      </div>`
    );
  }

  (inputs.buildings || []).forEach((b, i) => addBuilding(b));
  rules.forEach((r) => addRule(r));
  (inputs.situational?.restricted_zones || []).forEach((z) => addZone(z.coordinates?.[0]));

  document.getElementById("add-building").addEventListener("click", () => addBuilding(null));
  document.getElementById("add-rule").addEventListener("click", () => addRule(null));
  document.getElementById("add-zone").addEventListener("click", () => addZone(null));

  container.addEventListener("click", (e) => {
    if (e.target.matches(".remove-building")) e.target.closest("[data-building-index]").remove();
    if (e.target.matches(".remove-rule")) e.target.closest("[data-rule-index]").remove();
    if (e.target.matches(".remove-zone")) e.target.closest("[data-zone-index]").remove();
  });

  container.addEventListener("change", (e) => {
    if (e.target.matches(".b-shape-type")) {
      const block = e.target.closest("[data-building-index]");
      const isRect = e.target.value === "rectangle";
      block.querySelector(".b-rect-fields").style.display = isRect ? "" : "none";
      block.querySelector(".b-poly-fields").style.display = isRect ? "none" : "";
    }
    if (e.target.matches(".r-type")) {
      const block = e.target.closest("[data-rule-index]");
      block.querySelector(".r-params").innerHTML = paramFieldsHtml(e.target.value, {});
    }
    if (e.target.id === "site-mode") refreshValidationHighlights(container);
  });

  // Live-highlight required fields as the user types/edits them, so a
  // field that's been fixed loses its red highlight immediately rather
  // than waiting for the next submit attempt.
  container.addEventListener("input", (e) => {
    if (
      e.target.matches(
        "#site-width, #site-depth, #site-polygon, .b-id, .b-floors, .b-floor-height, .b-efficiency, .b-units, .b-avg-unit"
      )
    ) {
      refreshValidationHighlights(container);
    }
  });

  const backProjectId = projectId || scenario?.project_id;
  document.getElementById("cancel-btn").addEventListener("click", () => {
    navigate(backProjectId ? `/projects/${backProjectId}` : "/projects");
  });

  document.getElementById("scenario-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errorBox = document.getElementById("form-error");
    errorBox.innerHTML = "";

    const missing = refreshValidationHighlights(container);
    if (missing.length) {
      errorBox.innerHTML = `<div class="error-banner">
        Заполните обязательные поля, подсвеченные красным:<br>
        ${missing.map((m) => "&bull; " + m.label).join("<br>")}
      </div>`;
      missing[0].el.scrollIntoView({ behavior: "smooth", block: "center" });
      missing[0].el.focus();
      return;
    }

    try {
      const payload = {
        name: document.getElementById("scenario-name").value.trim(),
        inputs: {
          site: readSiteInput(),
          geometry: {
            max_height_m: numOrNull("geo-max-height"),
            max_floors: intOrNull("geo-max-floors"),
            setback_m: numOrNull("geo-setback"),
            orientation_deg: numOrNull("geo-orientation"),
          },
          technical: {
            building_type: document.getElementById("tech-building-type").value || null,
            structural_scheme: document.getElementById("tech-structural-scheme").value || null,
            parking: {
              spaces: intOrNull("tech-parking-spaces"),
              area_m2: numOrNull("tech-parking-area"),
            },
            notes: document.getElementById("tech-notes").value || null,
          },
          situational: {
            restricted_zones: readRestrictedZones(),
            neighboring_buildings: [],
            existing_roads: [],
            orientation_note: document.getElementById("sit-orientation-note").value || null,
            wind_note: document.getElementById("sit-wind-note").value || null,
            noise_note: document.getElementById("sit-noise-note").value || null,
            notes: document.getElementById("sit-notes").value || null,
          },
          buildings: readBuildings(),
        },
        rules: readRules(),
      };

      let saved;
      if (isEdit) {
        saved = await api.put(`/scenarios/${scenarioId}`, payload);
      } else {
        saved = await api.post(`/projects/${projectId}/scenarios`, payload);
      }
      navigate(`/scenarios/${saved.id}`);
    } catch (err) {
      errorBox.innerHTML = `<div class="error-banner">${err instanceof ApiError ? err.message : err.message}</div>`;
    }
  });

  function numOrNull(id) {
    const v = document.getElementById(id).value;
    return v === "" ? null : parseFloat(v);
  }
  function intOrNull(id) {
    const v = document.getElementById(id).value;
    return v === "" ? null : parseInt(v, 10);
  }
}
