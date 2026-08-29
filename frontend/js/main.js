import { isLoggedIn } from "./api.js";
import { route, startRouter, navigate } from "./router.js";
import { renderLogin } from "./pages/login.js";
import { renderProjectsList } from "./pages/projects.js";
import { renderProjectPage } from "./pages/project.js";
import { renderScenarioForm } from "./pages/scenarioForm.js";
import { renderResultPage } from "./pages/result.js";
import { renderCompare } from "./pages/compare.js";

const view = document.getElementById("view");

function guarded(renderFn) {
  return async (params) => {
    if (!isLoggedIn()) {
      navigate("/login");
      return;
    }
    await renderFn(view, params);
  };
}

route("/login", async () => {
  if (isLoggedIn()) {
    navigate("/projects");
    return;
  }
  renderLogin(view);
});

route("/", async () => navigate(isLoggedIn() ? "/projects" : "/login"));
route("/projects", guarded(renderProjectsList));
route("/projects/:projectId", guarded((c, p) => renderProjectPage(c, { projectId: p.projectId })));
route("/projects/:projectId/scenarios/new", guarded((c, p) => renderScenarioForm(c, { projectId: p.projectId })));
route("/projects/:projectId/compare", guarded((c, p) => renderCompare(c, { projectId: p.projectId })));
route("/scenarios/:scenarioId", guarded((c, p) => renderResultPage(c, { scenarioId: p.scenarioId })));
route("/scenarios/:scenarioId/edit", guarded((c, p) => renderScenarioForm(c, { scenarioId: p.scenarioId })));

startRouter();
