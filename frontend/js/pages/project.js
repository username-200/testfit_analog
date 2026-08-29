import { api, ApiError } from "../api.js";
import { navigate } from "../router.js";
import { renderTopbar } from "../layout.js";

export async function renderProjectPage(container, { projectId }) {
  renderTopbar();
  container.innerHTML = `<div class="panel"><span class="spinner"></span> Загрузка...</div>`;

  let project, scenarios, members;
  try {
    [project, scenarios, members] = await Promise.all([
      api.get(`/projects/${projectId}`),
      api.get(`/projects/${projectId}/scenarios`),
      api.get(`/projects/${projectId}/members`),
    ]);
  } catch (err) {
    container.innerHTML = `<div class="panel error-banner">${err.message}</div>`;
    return;
  }

  const canEdit = project.role === "owner" || project.role === "editor";
  const canManage = project.role === "owner";

  container.innerHTML = `
    <div class="panel">
      <p><a href="#/projects">&larr; Все проекты</a></p>
      <h1>${project.name}</h1>
      <p class="hint">${project.description || ""}</p>
      <span class="badge ok">Ваша роль: ${project.role}</span>
    </div>

    <div class="panel">
      <div class="building-row-title">
        <h2 style="margin:0">Сценарии</h2>
        ${canEdit ? '<button id="new-scenario-btn">+ Новый сценарий</button>' : ""}
      </div>
      <div id="scenarios-list"></div>
      <div class="building-row-title" style="margin-top:16px">
        <label style="margin:0">Сравнить сценарии:</label>
        <button id="compare-btn" class="secondary">Сравнить выбранные</button>
      </div>
    </div>

    ${
      canManage
        ? `<div class="panel">
      <h2>Участники проекта</h2>
      <table>
        <thead><tr><th>Email</th><th>Роль</th></tr></thead>
        <tbody id="members-body"></tbody>
      </table>
      <div class="row" style="margin-top:10px">
        <input id="member-email" placeholder="email пользователя">
        <select id="member-role">
          <option value="viewer">viewer</option>
          <option value="editor">editor</option>
        </select>
        <button id="add-member-btn">Добавить</button>
      </div>
      <div id="member-error"></div>
    </div>`
        : ""
    }
  `;

  const scenariosList = document.getElementById("scenarios-list");
  if (!scenarios.length) {
    scenariosList.innerHTML = `<p class="hint">Сценариев пока нет.</p>`;
  } else {
    scenariosList.innerHTML = `
      <table>
        <thead><tr><th></th><th>Название</th><th>Обновлён</th><th></th></tr></thead>
        <tbody>
          ${scenarios
            .map(
              (s) => `
            <tr>
              <td><input type="checkbox" class="compare-check" value="${s.id}"></td>
              <td><a href="#/scenarios/${s.id}">${s.name}</a></td>
              <td>${new Date(s.updated_at).toLocaleString()}</td>
              <td>
                <button class="secondary copy-btn" data-id="${s.id}">Копировать</button>
              </td>
            </tr>`
            )
            .join("")}
        </tbody>
      </table>
    `;
    scenariosList.querySelectorAll(".copy-btn").forEach((btn) =>
      btn.addEventListener("click", async () => {
        await api.post(`/scenarios/${btn.dataset.id}/copy`);
        renderProjectPage(container, { projectId });
      })
    );
  }

  if (canEdit) {
    document.getElementById("new-scenario-btn").addEventListener("click", () => navigate(`/projects/${projectId}/scenarios/new`));
  }

  document.getElementById("compare-btn").addEventListener("click", () => {
    const ids = Array.from(document.querySelectorAll(".compare-check:checked")).map((c) => c.value);
    if (ids.length < 2) {
      alert("Выберите минимум два сценария для сравнения.");
      return;
    }
    navigate(`/projects/${projectId}/compare?ids=${ids.join(",")}`);
  });

  if (canManage) {
    const body = document.getElementById("members-body");
    body.innerHTML = members.map((m) => `<tr><td>${m.email}</td><td>${m.role}</td></tr>`).join("");
    document.getElementById("add-member-btn").addEventListener("click", async () => {
      const email = document.getElementById("member-email").value.trim();
      const role = document.getElementById("member-role").value;
      if (!email) return;
      try {
        await api.post(`/projects/${projectId}/members`, { email, role });
        renderProjectPage(container, { projectId });
      } catch (err) {
        document.getElementById("member-error").innerHTML = `<div class="error-banner">${err.message}</div>`;
      }
    });
  }
}
