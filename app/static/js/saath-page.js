import { $, api, empty, fill, h, icon, note } from "./lib.js";

const app = $("#app");
api("/api/cases").then(({ cases }) => {
  const open = cases.filter((c) => c.saath_ok && c.status !== "resolved");
  if (!open.length) { fill(app, h("div", { class: "card" }, empty("users", "Start with your own case", "Tell us what happened. Then open the Saath tab in your case.", h("a", { class: "btn gold", href: "/start" }, "Start a case")))); return; }
  fill(app, h("section", { class: "card" }, h("h2", {}, "Choose a case"), h("ul", { class: "list" }, open.map((c) => h("li", { class: "row between" },
    h("div", { class: "grow" }, h("strong", {}, c.respondent ? `${c.label}: ${c.respondent}` : c.label), h("p", { class: "small muted" }, !c.saath ? "Not checked yet" : c.saath.others ? `${c.saath.others === 1 ? "1 other person" : `${c.saath.others} other people`} matched` : "Looking. Nobody else yet")),
    h("a", { class: `btn sm ${c.saath?.others ? "gold" : "line"}`, href: `/case/${c.id}#saath` }, icon("users"), c.saath ? "Open" : "Look for others"))))));
}).catch((e) => fill(app, note("red", "circle-alert", e.message)));
