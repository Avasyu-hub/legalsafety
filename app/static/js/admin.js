import { $, api, bar, busy, empty, fill, h, me, note, toast } from "./lib.js";

const app = $("#app");
async function start() {
  if ((await me()).role !== "admin") { fill(app, h("div", { class: "card" }, empty("lock", "Admins only", "Sign in with the admin account.", h("a", { class: "btn", href: "/login?next=/admin" }, "Sign in")))); return; }
  const [s, { advocates }] = await Promise.all([api("/api/admin/stats"), api("/api/admin/advocates")]);
  const top = Math.max(1, ...s.by_category.map((c) => c.count));
  const review = (a, status, label, css) => h("button", { class: `btn sm ${css}`, onclick: (e) => busy(e.currentTarget, async () => { await api(`/api/admin/advocates/${a.id}`, { method: "PATCH", body: { status, note: $(`#n-${a.id}`).value } }); toast("Saved"); await start(); }) }, label);
  fill(app, h("div", { class: "grid four stats mb" }, [["Members", s.members], ["Cases", s.cases], ["Resolved", s.resolved], ["Legal Resolution Rate", s.resolution_rate === null ? "No data" : `${s.resolution_rate}%`], ["Routes chosen", s.routes_chosen], ["Evidence files", s.evidence_files], ["Court practice", s.court_sessions], ["Advocates waiting", s.pending_advocates]].map(([label, value]) => h("div", { class: "card flat" }, h("div", { class: "small muted" }, label), h("div", { class: "big-num" }, String(value))))),
    s.by_category.length > 0 && h("section", { class: "card mb" }, h("h2", {}, "Cases by type"), h("div", { class: "stack-s" }, s.by_category.map((c) => h("div", {}, h("div", { class: "row between small" }, c.label, h("strong", {}, String(c.count))), bar(Math.round((100 * c.count) / top)))))),
    h("section", { class: "card" }, h("h2", {}, "Advocates"), note("amber", "badge-check", "Check each enrolment number with the State Bar Council before you verify. People trust this list."), h("hr"), advocates.length ? h("ul", { class: "list" }, advocates.map((a) => h("li", {}, h("div", { class: "row between" }, h("strong", {}, a.full_name), h("span", { class: `tag ${{ verified: "green", pending: "amber", rejected: "red" }[a.status]}` }, a.status)), h("p", { class: "small" }, `${a.enrolment_no}, ${a.bar_council}. ${a.city}, ${a.state}. ${a.email}`), h("p", { class: "small muted" }, a.areas.join(", ")),
      h("div", { class: "row" }, h("div", { class: "grow" }, h("input", { id: `n-${a.id}`, "aria-label": "Note to the advocate", placeholder: "Note (the advocate can see it)", value: a.review_note, maxLength: 300 })), a.status !== "verified" && review(a, "verified", "Verify", ""), a.status !== "rejected" && review(a, "rejected", "Reject", "red-line"))))) : empty("scale", "No applications yet", "New advocates will show up here.")));
}
start().catch((e) => fill(app, note("red", "circle-alert", e.message)));
