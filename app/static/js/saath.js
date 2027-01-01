// Saath tab: join, wait, match, agree, talk, act together. Redraws only when something changed.
import { $, api, busy, confirmBox, day, dialog, fill, h, icon, inr, loading, note, openFile, size, stamp, toast } from "./lib.js";

let timer = 0, turn = 0;
export function stopSaath() { clearTimeout(timer); turn += 1; }

const people = (n) => (n === 1 ? "1 other person" : `${n} other people`);
const field = (id, label, control, hint) => h("div", { class: "field" }, h("label", { for: id }, label), control, hint && h("p", { class: "hint" }, hint));

export function saathPanel({ id, c, user, onjoined, ondraft, onchange }) {
  const url = `/api/saath/${id}`, box = h("div", {}, loading()), mine = turn;
  let last = "", known = null, parts = null, state;

  const show = (s) => {
    state = s;
    const text = JSON.stringify(s);
    if (text === last) return;
    const before = known;
    last = text;
    if (!s.joined) { fill(box, joinView(s)); return; }
    known = s.people.length;
    onjoined({ others: known, asking: s.people.filter((p) => p.they_agreed && !p.i_agreed).length, unread: 0 });
    if (!parts) {
      parts = { head: h("div"), people: h("div", { class: "stack" }), chat: chatView(), side: h("aside", { class: "stack" }) };
      fill(box, h("div", { class: "stack" }, parts.head, h("div", { class: "grid side" }, h("div", { class: "stack" }, parts.people, parts.chat.el), parts.side)));
    }
    draw(s, before !== null && known > before);
  };
  const act = async (path, opts, message) => { show(await api(url + path, opts)); if (message) toast(message); };

  async function tick() {
    if (mine !== turn) return;
    if (!document.hidden && state?.joined) {
      try { const s = await api(url); if (mine === turn) show(s); } catch { /* try again on the next round */ }
    }
    if (mine === turn) timer = setTimeout(tick, 4000);
  }
  api(url).then((s) => { if (mine === turn) { show(s); timer = setTimeout(tick, 4000); } }).catch((e) => fill(box, note("red", "circle-alert", e.message)));

  // --- Before joining ---------------------------------------------------------------------------
  function joinView(s) {
    const intro = h("section", { class: "card" }, h("h2", {}, "You may not be the only one"),
      h("p", {}, "The same landlord, seller or employer may have done this to others, who gave up because their loss felt too small. Saath means together."),
      h("ol", { class: "small" }, h("li", {}, "Give their phone number, UPI ID or GST number."), h("li", {}, "We check quietly if anyone else reported the same one."), h("li", {}, "If someone did, you both see only “1 other person”. Names open only when you both agree.")));
    const rules = h("aside", { class: "stack" },
      h("section", { class: "card sunk" }, h("h3", {}, "How you are protected"), h("ul", { class: "small" },
        h("li", {}, "There is no public list and no search."), h("li", {}, "Saath keeps the number only as a secret code, and never shows it to others."), h("li", {}, "Others never see your name, city, amount or story unless you agree to share with that person."), h("li", {}, "You can leave at any time."))),
      note("amber", "triangle-alert", h("strong", {}, "One risk to know. "), "The person you have a problem with could join and pretend to be a victim. They would learn that someone reported them, but not who. If that alone could put you in danger, do not use Saath."));
    const page = (card) => h("div", { class: "grid side" }, h("div", { class: "stack" }, intro, card), rules);

    if (!s.signed_in) {
      return page(h("section", { class: "card" }, h("h3", {}, "Create a free account first"), h("p", {}, "Accounts make it harder for one person to pretend to be many. Your case moves with you."),
        h("a", { class: "btn gold", href: `/login?next=${encodeURIComponent(`/case/${id}#saath`)}#new` }, "Create a free account")));
    }
    if (s.confirm_email) {
      const send = h("button", { class: "btn gold", onclick: () => busy(send, async () => { toast((await api("/api/auth/confirm/send", { method: "POST" })).message); }) }, icon("mail"), "Email me a link");
      const again = h("button", { class: "btn line", onclick: () => busy(again, async () => { const r = await api(url); show(r); if (r.confirm_email) toast("Not confirmed yet. Please open the link in the email.", true); }) }, "Continue");
      return page(h("section", { class: "card" }, h("h3", {}, "Confirm your email first"), h("p", {}, `We will send a link to ${s.email}. After you open it, come back and press Continue.`), h("div", { class: "row" }, send, again)));
    }

    const input = (name, attrs) => h("input", { id: `s-${name}`, name, autocomplete: "off", ...attrs });
    const inputs = { phone: input("phone", { inputMode: "tel", maxLength: 30, placeholder: "98765 43210" }), upi: input("upi", { maxLength: 100, autocapitalize: "none", placeholder: "name@bank" }), gst: input("gst", { maxLength: 25, placeholder: "Printed on the bill" }) };
    const chips = s.suggestions.map((x) => {
      const chip = h("button", { type: "button", "aria-pressed": "false", onclick: () => { inputs[x.kind].value = inputs[x.kind].value === x.value ? "" : x.value; paint(); } }, x.value, h("span", { class: "small" }, ` in ${x.from}`));
      return { ...x, chip };
    });
    const paint = () => { for (const x of chips) x.chip.setAttribute("aria-pressed", String(inputs[x.kind].value === x.value)); };
    for (const el of Object.values(inputs)) el.addEventListener("input", paint);
    const error = h("p", { class: "error-text", role: "alert" }), button = h("button", { class: "btn gold big" }, icon("search"), "Look for others");
    const form = h("form", { class: "card", onsubmit: (e) => {
      e.preventDefault();
      error.textContent = "";
      busy(button, async () => {
        try {
          const r = await api(`${url}/join`, { body: { phone: inputs.phone.value, upi: inputs.upi.value, gst: inputs.gst.value, honest: true } });
          known = 0;
          show(r);
          scrollTo({ top: 0 });
        } catch (x) { error.textContent = x.message; }
      });
    } },
      h("h2", {}, "Whose details do you have?"), h("p", { class: "muted" }, "Enter theirs, never your own. One is enough."),
      chips.length > 0 && h("div", { class: "field" }, h("span", { class: "label" }, "Found in your case. Tap the ones that belong to them."), h("div", { class: "choices" }, chips.map((x) => x.chip))),
      field("s-phone", "Their phone number", inputs.phone), h("div", { class: "grid two" }, field("s-upi", "Their UPI ID", inputs.upi), field("s-gst", "Their GST number", inputs.gst)),
      h("label", { class: "check mb" }, h("input", { type: "checkbox", required: true }), "This really happened to me, and these details belong to the person or company I have a problem with."), error, button);
    return page(form);
  }

  // --- After joining ----------------------------------------------------------------------------
  function draw(s, isNew) {
    const n = s.people.length, open = s.people.filter((p) => p.card);
    const faces = h("div", { class: "faces", "aria-hidden": "true" }, h("span", { class: "me" }, "You"),
      s.people.slice(0, 5).map((p) => h("span", { class: p.card ? "open" : "" }, p.card ? [...p.card.name.trim()][0].toUpperCase() : icon("user"))), n > 5 && h("span", {}, `+${n - 5}`), !n && h("span", { class: "wait" }, "?"));
    const words = n
      ? [h("h2", {}, "You are not alone"), h("p", {}, s.together ? `${s.together.people} of you are acting together${s.together.amount ? `, for ${inr(s.together.amount)} in all` : ""}.` : `${people(n)} reported the same person or company.`)]
      : [h("h2", {}, "Nobody else yet"), h("p", {}, user.features.email && user.email_reminders ? "We keep checking. If someone reports the same details, it shows here and we email you." : "We keep checking. If someone reports the same details, it shows here.")];
    fill(parts.head, h("section", { class: `match${n ? " found" : ""}${isNew ? " pop" : ""}`, role: "status" }, faces, h("div", { class: "grow" }, words)));
    fill(parts.people, n > 0 && peopleView(s), s.elsewhere > 0 && note("", "info", `${people(s.elsewhere)} reported one of these details, but in another group. We do not join groups that have already started, to keep them private.`),
      !n && h("section", { class: "card" }, h("h3", {}, "Do not wait for others"), h("p", {}, "Carry on with your own notice or complaint. Your time limit runs even if nobody else comes forward.")));
    parts.chat.draw(s);
    fill(parts.side,
      n > 0 && h("section", { class: "card" }, h("h3", {}, "Act together"), open.length
        ? [h("p", { class: "small" }, "One paper with everyone who agreed. You read it, correct it, and each person signs."), h("button", { class: "btn gold", onclick: (e) => busy(e.currentTarget, async () => ondraft(await api(`${url}/joint`, { method: "POST" }))) }, icon("files"), "Create a joint paper"), h("p", { class: "small mt" }, h("a", { href: `/advocates?case=${id}` }, "Find one advocate for all of you"))]
        : h("p", { class: "small muted" }, "When you and one other person agree to share names, we can prepare one paper for all of you.")),
      open.length > 0 && pattern(s),
      h("section", { class: "card" }, h("h3", {}, `Here you are ${s.alias}`), h("p", { class: "small muted" }, "You joined with:"), h("ul", { class: "small" }, s.keys.map((k) => h("li", {}, `${k.kind} ${k.hint}`))),
        h("div", { class: "row" }, s.card && h("button", { class: "btn line sm", onclick: () => cardBox(s, []) }, icon("pencil"), "Edit what I share"), h("button", { class: "btn red-line sm", onclick: leave }, "Leave"))),
      note("amber", "shield-check", h("span", { class: "small" }, "A match shows that others reported the same details. It does not prove that anyone broke the law. Do not post names online. That can be defamation.")));
  }

  async function leave() {
    if (!(await confirmBox("Leave Saath?", "Your messages and shared details are removed. People you already shared with may have saved them or used them in a joint paper.", "Leave"))) return;
    try { await api(url, { method: "DELETE" }); toast("You have left"); await onchange(); } catch (e) { toast(e.message, true); }
  }

  function pattern(s) {
    const rows = [{ ...s.card, name: "You" }, ...s.people.filter((p) => p.card).map((p) => p.card)].filter((x) => x.date).sort((a, b) => a.date.localeCompare(b.date));
    return rows.length > 1 && h("section", { class: "card" }, h("h3", {}, "The pattern"), h("ul", { class: "timeline small" }, rows.map((x) => h("li", {}, h("strong", {}, day(x.date)), h("div", {}, `${x.name}${x.amount ? `, ${inr(x.amount)}` : ""}`)))));
  }

  function person(s, p) {
    const [tone, label] = p.card ? ["green", "Both agreed"] : p.they_agreed ? ["gold", "Wants to share names"] : p.i_agreed ? ["amber", "Waiting for them"] : ["", "Name hidden"];
    return h("li", {},
      h("div", { class: "row between" }, h("strong", {}, p.card ? p.card.name : p.alias), h("span", { class: `tag ${tone}` }, label)),
      h("p", { class: "small muted" }, [p.matched.length ? `Same ${p.matched.join(" and ")}` : "Linked through another person here", p.has_proof ? "has added proof" : "no proof added yet", p.email_checked ? "email confirmed" : "email not confirmed"].join(" · ")),
      p.card && [h("p", { class: "small" }, [p.card.contact, p.card.place, p.card.amount && inr(p.card.amount), p.card.date && day(p.card.date)].filter(Boolean).join(" · ")), h("p", { class: "pre" }, p.card.text),
        p.card.files.length > 0 && h("div", { class: "row mb" }, p.card.files.map((f) => h("button", { class: "btn line sm", onclick: () => openFile(`${url}/people/${p.id}/files/${f.id}`, /^(image|audio|video)\/|pdf$/.test(f.mime) ? {} : { download: f.filename }) }, icon("file-text"), `${f.filename} (${size(f.size)})`)))],
      h("div", { class: "row" },
        p.i_agreed ? h("button", { class: "btn line sm", onclick: (e) => busy(e.currentTarget, () => act(`/people/${p.id}`, { method: "DELETE" }, "You no longer share with them")) }, "Stop sharing")
          : h("button", { class: `btn sm ${p.they_agreed ? "gold" : ""}`, onclick: () => cardBox(s, [p]) }, p.they_agreed ? "Agree and see their name" : "Offer to share names"),
        h("button", { class: "btn quiet sm", onclick: () => reportBox(p) }, "Report")));
  }
  function peopleView(s) {
    const waiting = s.people.filter((p) => !p.i_agreed);
    return h("section", { class: "card" }, h("div", { class: "row between mb" }, h("h2", {}, "Who else is here"), waiting.length > 1 && h("button", { class: "btn line sm", onclick: () => cardBox(s, waiting) }, "Offer to everyone here")), h("ul", { class: "list" }, s.people.map((p) => person(s, p))));
  }

  function cardBox(s, to) {
    const f = c.facts;
    const v = s.card || { name: f.claimant || user.name || "", contact: f.sender?.sender_contact || user.email || "", place: f.city || f.state || "", amount: f.amount ?? "", date: f.incident_date || "", text: f.summary || "", files: [] };
    const input = (name, label, attrs = {}) => field(`c-${name}`, label, h("input", { id: `c-${name}`, name, value: v[name] ?? "", ...attrs }));
    const files = c.evidence.map((e) => h("label", { class: "check" }, h("input", { type: "checkbox", name: "files", value: e.id, checked: v.files.includes(e.id) }), e.filename));
    const button = h("button", { class: "btn gold" }, to.length ? "Agree to share" : "Save");
    const form = h("form", { onsubmit: (e) => {
      e.preventDefault();
      busy(button, async () => {
        const data = new FormData(form), body = Object.fromEntries(["name", "contact", "place", "date", "text"].map((k) => [k, data.get(k)]));
        await act("/card", { method: "PUT", body: { ...body, amount: data.get("amount") === "" ? null : Number(data.get("amount")), files: data.getAll("files"), share_with: to.map((p) => p.id) } });
        dlg.close();
        const now = state.people.some((p) => p.card && to.some((t) => t.id === p.id));
        toast(!to.length ? "Saved" : now ? "You can now see each other's names" : "Sent. Now they must agree too.");
      });
    } },
      to.length > 0 && note("amber", "info", `${to.length === 1 ? to[0].alias : `These ${to.length} people`} will see this only if they agree to share with you too. Not sure they are real? Ask them a question in messages first.`),
      h("div", { class: "grid two mt" }, input("name", "Your name", { required: true, minLength: 2, maxLength: 120, autocomplete: "name" }), input("contact", "Your phone or email", { required: true, minLength: 5, maxLength: 200 }),
        input("place", "City or area", { maxLength: 120 }), input("amount", "Amount you lost (₹)", { type: "number", min: 0, step: "any", inputMode: "decimal" }), input("date", "When it happened", { type: "date" })),
      field("c-text", "What happened to you", h("textarea", { id: "c-text", name: "text", rows: 4, required: true, minLength: 5, maxLength: 1500, value: v.text })),
      files.length > 0 && h("div", { class: "field" }, h("span", { class: "label" }, "Proof they may open (optional)"), h("div", { class: "stack-s" }, files)), button);
    const dlg = dialog(to.length ? "Share names with each other" : "What I share", form);
  }

  function reportBox(p) {
    const button = h("button", { class: "btn red" }, "Send report"), why = h("textarea", { id: "r-why", required: true, minLength: 5, maxLength: 1000, rows: 4 });
    const form = h("form", { onsubmit: (e) => { e.preventDefault(); busy(button, async () => { await act(`/people/${p.id}/report`, { body: { reason: why.value } }); dlg.close(); toast("Reported. You no longer share with them."); }); } },
      h("p", {}, "Use this if you think they are pretending, threatening or misusing Saath. Our admin reads what you write here, but cannot open your case."), field("r-why", "What is wrong?", why), button);
    const dlg = dialog(`Report ${p.card ? p.card.name : p.alias}`, form);
  }

  function chatView() {
    const list = h("div", { class: "chat scroll", "aria-live": "polite", tabIndex: 0, "aria-label": "Messages" });
    const input = h("input", { "aria-label": "Your message", placeholder: "Example: Did he give you a reason?", maxLength: 1000, autocomplete: "off" }), send = h("button", { class: "btn" }, icon("send"), "Send");
    const form = h("form", { class: "row mt", onsubmit: (e) => { e.preventDefault(); if (input.value.trim()) busy(send, async () => { await act("/messages", { body: { text: input.value } }); input.value = ""; }); } }, h("div", { class: "grow" }, input), send);
    const el = h("section", { class: "card" }, h("h2", {}, "Messages"), h("p", { class: "small muted" }, "Everyone here can read these. Do not write your name, address or amount until you trust them."), list, form);
    let newest = "";
    return { el, draw(s) {
      el.hidden = !s.people.length;
      fill(list, s.messages.map((m) => h("div", { class: `bubble${m.mine ? " me" : ""}` }, !m.mine && h("div", { class: "tiny strong" }, m.from), m.text, h("div", { class: "tiny when" }, stamp(m.at)))));
      const end = s.messages.at(-1)?.id || "";
      if (end !== newest) { newest = end; requestAnimationFrame(() => { list.scrollTop = list.scrollHeight; }); }
    } };
  }
  return box;
}
