import { api, getToken, setToken, isLoggedIn } from "./api.js";
import { navigate } from "./router.js";

let cachedUser = null;

export async function getCurrentUser() {
  if (!isLoggedIn()) return null;
  if (cachedUser) return cachedUser;
  try {
    cachedUser = await api.get("/auth/me");
    return cachedUser;
  } catch {
    setToken(null);
    return null;
  }
}

export function clearUserCache() {
  cachedUser = null;
}

export function renderTopbar() {
  const el = document.getElementById("topbar");
  if (!el) return;
  const loggedIn = isLoggedIn();
  el.innerHTML = `
    <div class="brand">Site Configurator <span class="muted">аналог функциональной оболочки TestFit — MVP</span></div>
    <nav>${loggedIn ? '<a href="#/projects">Проекты</a>' : ""}</nav>
    <div class="user-box">
      ${loggedIn ? `<span id="user-email"></span><button class="secondary" id="logout-btn">Выйти</button>` : ""}
    </div>
  `;
  if (loggedIn) {
    getCurrentUser().then((u) => {
      const span = document.getElementById("user-email");
      if (span && u) span.textContent = u.email;
    });
    document.getElementById("logout-btn").addEventListener("click", () => {
      setToken(null);
      clearUserCache();
      navigate("/login");
    });
  }
}
