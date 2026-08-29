const routes = [];

export function route(pattern, handler) {
  // pattern like "/projects/:id"
  const paramNames = [];
  const regex = new RegExp(
    "^" +
      pattern.replace(/:[^/]+/g, (m) => {
        paramNames.push(m.slice(1));
        return "([^/]+)";
      }) +
      "$"
  );
  routes.push({ regex, paramNames, handler });
}

export function navigate(path) {
  window.location.hash = "#" + path;
}

function currentPath() {
  const hash = window.location.hash || "#/";
  return (hash.slice(1) || "/").split("?")[0];
}

export function getQueryParams() {
  const hash = window.location.hash || "#/";
  const idx = hash.indexOf("?");
  return new URLSearchParams(idx >= 0 ? hash.slice(idx + 1) : "");
}

export async function resolve() {
  const path = currentPath();
  for (const r of routes) {
    const match = path.match(r.regex);
    if (match) {
      const params = {};
      r.paramNames.forEach((name, i) => (params[name] = decodeURIComponent(match[i + 1])));
      await r.handler(params);
      return;
    }
  }
  const notFound = document.getElementById("view");
  if (notFound) notFound.innerHTML = "<div class='panel'><h1>404</h1><p>Page not found.</p></div>";
}

export function startRouter() {
  window.addEventListener("hashchange", resolve);
  resolve();
}
