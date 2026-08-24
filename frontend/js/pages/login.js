import { api, setToken, ApiError } from "../api.js";
import { navigate } from "../router.js";
import { clearUserCache } from "../layout.js";

export function renderLogin(container) {
  document.getElementById("topbar").innerHTML = `<div class="brand">Site Configurator</div>`;
  container.innerHTML = `
    <div class="panel" style="max-width:420px;margin:40px auto">
      <div class="tabs">
        <button type="button" class="tab-btn active" data-tab="login">Вход</button>
        <button type="button" class="tab-btn" data-tab="register">Регистрация</button>
      </div>
      <div id="error-box"></div>
      <form id="login-form">
        <label>Email</label>
        <input type="email" id="email" required>
        <label>Пароль</label>
        <input type="password" id="password" required minlength="8">
        <div id="display-name-wrap" style="display:none">
          <label>Имя (необязательно)</label>
          <input id="display-name">
        </div>
        <div style="margin-top:16px">
          <button type="submit" id="submit-btn">Войти</button>
        </div>
      </form>
      <p class="hint">MVP-аутентификация: логин/пароль (см. ограничения в README). Данные хранятся только для идентификации автора проектов/расчётов.</p>
    </div>
  `;

  let mode = "login";
  const tabs = container.querySelectorAll(".tab-btn");
  tabs.forEach((btn) =>
    btn.addEventListener("click", () => {
      mode = btn.dataset.tab;
      tabs.forEach((b) => b.classList.toggle("active", b === btn));
      document.getElementById("display-name-wrap").style.display = mode === "register" ? "" : "none";
      document.getElementById("submit-btn").textContent = mode === "register" ? "Зарегистрироваться" : "Войти";
    })
  );

  document.getElementById("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errorBox = document.getElementById("error-box");
    errorBox.innerHTML = "";
    const email = document.getElementById("email").value;
    const password = document.getElementById("password").value;
    try {
      let resp;
      if (mode === "register") {
        const display_name = document.getElementById("display-name").value;
        resp = await api.post("/auth/register", { email, password, display_name });
      } else {
        resp = await api.post("/auth/login", { email, password });
      }
      setToken(resp.access_token);
      clearUserCache();
      navigate("/projects");
    } catch (err) {
      errorBox.innerHTML = `<div class="error-banner">${err instanceof ApiError ? err.message : "Ошибка запроса"}</div>`;
    }
  });
}
