import { $, api, bar, day, daysLeft, empty, fill, h, icon, inr, me, note, plural } from "./lib.js";

const STATUS = { active: ["gold", "Active"], waiting: ["amber", "Waiting"], resolved: ["green", "Resolved"] };

function card(c) {
  const [tone, label] = STATUS[c.status];
  const act = c.next_action, d = c.next_deadline;
  return h("a", { class: "card", href: `/case/${c.id}` },
    h("div", { class: "row between" }, h("span", { class: "row strong" }, icon(c.icon), c.label), h("span", { class: `tag ${tone}` }, label)),
    h("p", { class: "mt" }, c.summary.length > 170 ? `${c.summary.slice(0, 167)}...` : c.summary),
    h("p", { class: "small muted" }, [c.respondent && `Against ${c.respondent}`, c.amount && inr(c.amount), `Updated ${day(c.updated_at)}`].filter(Boolean).join(" · ")),
    c.saath?.others > 0 && h("p", { class: "row" }, h("span", { class: "tag teal" }, icon("users"), c.saath.others === 1 ? "1 other person matched" : `${c.saath.others} others matched`), (c.saath.unread > 0 || c.saath.asking > 0) && h("span", { class: "tag gold" }, "Something new")),
    c.status !== "resolved" && h("div", { class: "stack-s" },
      h("div", { class: "note" }, icon("arrow-right"), h("div", {}, h("strong", {}, "Next: "), act.title)),
      d && h("p", { class: "small row" }, icon("calendar"), h("span", { class: d.days_left <= 7 ? "error-text" : "" }, `${d.title}: ${daysLeft(d.days_left).toLowerCase()}`)),
      h("div", { class: "row small" }, h("span", {}, `Ready ${c.readiness}%`), h("div", { class: "grow" }, bar(c.readiness, c.readiness >= 80 ? "green" : ""))),
      c.quiet_days >= 14 && h("p", { class: "small muted" }, `Quiet for ${plural(c.quiet_days, "day")}. Has anything changed?`)),
    c.status === "resolved" && c.outcome && h("p", { class: "small" }, h("strong", {}, "Outcome: "), c.outcome));
}

async function load() {
  const app = $("#app");
  try {
    const [{ cases }, user] = await Promise.all([api("/api/cases"), me()]);
    if (!cases.length) { fill(app, h("div", { class: "card" }, empty("folder-open", "No cases yet", "Tell us what happened and we will show you what to do next.", h("a", { class: "btn gold", href: "/start" }, "Start a case")))); return; }
    const open = cases.filter((c) => c.status !== "resolved"), done = cases.filter((c) => c.status === "resolved");
    const urgent = open.filter((c) => c.next_deadline && c.next_deadline.days_left <= 7);
    fill(app,
      user.guest && h("div", { class: "mb" }, note("amber", "info", "You are using JurisPath as a guest. Your cases are only in this browser. ", h("a", { href: "/login#new" }, "Create a free account"), " to keep them safe.")),
      urgent.length > 0 && h("div", { class: "mb" }, note("red", "clock", `${plural(urgent.length, "case")} with a date in the next 7 days.`)),
      h("div", { class: "row between mb" }, h("h2", {}, plural(open.length, "open case")), h("a", { class: "btn", href: "/start" }, icon("plus"), "New case")),
      h("div", { class: "grid two" }, open.map(card)),
      done.length > 0 && [h("h2", { class: "mt" }, "Resolved"), h("div", { class: "grid two" }, done.map(card))]);
  } catch (e) { fill(app, note("red", "circle-alert", e.message)); }
}
load();
