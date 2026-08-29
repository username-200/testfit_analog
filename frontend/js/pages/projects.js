import { api, ApiError } from "../api.js";
import { navigate } from "../router.js";
import { renderTopbar } from "../layout.js";

export async function renderProjectsList(container) {
  renderTopbar();
  container.innerHTML = `
    <div class="panel">
      <div class="building-row-title">
        <h1 style="margin:0">Проекты</h1>
        <button id="new-project-btn">+ Новый проект</button>
      </div>
      <div id="new-project-form" style="display:none;margin-top:12px">
        <input id="new-project-name" placeholder="Название проекта">
        <textarea id="new-project-desc" placeholder="Описание (необязательно)" style="margin-top:8px"></textarea>
        <div style="margin-top:8px">
          <button id="create-project-submit">Создать</button>
          <button class="secondary" id="cancel-new-project">Отмена</button>
        </div>
      </div>
    </div>
    <div id="error-box"></div>
    <div id="projects-grid" class="grid-cards"></div>
  `;

  document.getElementById("new-project-btn").addEventListener("click", () => {
    document.getElementById("new-project-form").style.display = "";
  });
  document.getElementById("cancel-new-project").addEventListener("click", () => {
    document.getElementById("new-project-form").style.display = "none";
  });
  document.getElementById("create-project-submit").addEventListener("click", async () => {
    const name = document.getElementById("new-project-name").value.trim();
    if (!name) return;
    try {
      await api.post("/projects", {
        name,
        description: document.getElementById("new-project-desc").value,
      });
      renderProjectsList(container);
    } catch (err) {
      document.getElementById("error-box").innerHTML = `<div class="error-banner">${err.message}</div>`;
    }
  });

  try {
    const projects = await api.get("/projects");
    const grid = document.getElementById("projects-grid");
    if (!projects.length) {
      grid.innerHTML = `<p class="hint">Проектов пока нет. Создайте первый.</p>`;
      return;
    }
    grid.innerHTML = projects
      .map(
        (p) => `
      <div class="card" data-id="${p.id}">
        <h3>${p.name}</h3>
        <div class="desc">${p.description || "Без описания"}</div>
        <span class="badge ok">${p.role}</span>
      </div>`
      )
      .join("");
    grid.querySelectorAll(".card").forEach((card) => {
      card.style.cursor = "pointer";
      card.addEventListener("click", () => navigate(`/projects/${card.dataset.id}`));
    });
  } catch (err) {
    document.getElementById("error-box").innerHTML = `<div class="error-banner">${err instanceof ApiError ? err.message : err.message}</div>`;
  }
}
