"use strict";
const $ = (id) => document.getElementById(id);
const data = JSON.parse($("dataset").textContent);
const titles = {
  amount_threshold: "Amount threshold",
  velocity_count: "Payment frequency",
  velocity_sum: "Transfer volume",
  structuring_pattern: "Repeated near-limit deposits",
  dormant_reactivation: "Dormant account activity",
  new_beneficiary_large_transfer: "New beneficiary transfer",
  watchlist_match: "Watchlist match",
  account_event_sequence: "Account change sequence",
};
const names = ["Cases", "Rule sets", "Replay", "Analysis"];
const path = {
  lock: "M6 10V7a6 6 0 0112 0v3 M4 10h16v12H4z M12 15v2",
  shield: "M12 2 3 6v6q0 6 9 10 9-4 9-10V6z M8 12l3 3 5-6",
  search: "M18 10a8 8 0 11-16 0 8 8 0 0116 0 M16 16l6 6",
  down: "m6 9 6 6 6-6",
};
const icon = (key, cls = "") =>
  `<svg aria-hidden="true" class="${cls}" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round"><path d="${path[key]}"/></svg>`;
const escapeHTML = (x) =>
  String(x)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const code = (x) => `<pre>${escapeHTML(JSON.stringify(x, null, 2))}</pre>`;
const label = (x) => x[0].toUpperCase() + x.slice(1).replaceAll("_", " ");
const tag = (x) =>
  `<span class="tag ${x}">${["high", "medium", "low"].includes(x) ? '<i class="dot"></i>' : ""}${label(x)}</span>`;
const date = (x) =>
  new Date(x).toLocaleString("en-US", {
    timeZone: "UTC",
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }) + " UTC";
const fmt = (x) => x.toLocaleString("en-US");
const money = (n) =>
  "$" +
  (n / 100).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
const cases = data.cases;
const last = (c) => c.events.at(-1);
const hits = (e) => e.rules.filter((r) => r.outcome === "flag").reverse();
const title = (c) => titles[hits(last(c))[0].rule_key];
const cid = (c) => "C-" + String(c.id).padStart(4, "0");
const table = (heads, rows) =>
  `<div class="table" tabindex="0" role="region" aria-label="${heads[0]} table"><table><thead><tr>${heads.map((h) => `<th scope="col">${h}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => "<tr>" + row.map((v, i) => `<td data-label="${heads[i]}">${v}</td>`).join("") + "</tr>").join("")}</tbody></table></div>`;
const fold = (heading, body, text = "") =>
  `<details><summary><span class="row">${heading}${icon("down", "chev")}</span>${text ? `<p>${escapeHTML(text)}</p>` : ""}</summary>${body}</details>`;
const audit = data.audit;
const verified = `<span class="verified" title="Verified at export">${icon("shield")} ${fmt(audit.rows)} audit rows verified</span>`;
const heading = (h, p) =>
  `<div class="heading row"><div><h1>${h}</h1><p>${p}</p></div>${verified}</div>`;
const statuses = ["open", "in_review", "escalated", "cleared"];
const levels = ["high", "medium", "low"];
cases.sort(
  (a, b) =>
    statuses.indexOf(a.status) - statuses.indexOf(b.status) ||
    levels.indexOf(a.severity) - levels.indexOf(b.severity) ||
    hits(last(b)).length - hits(last(a)).length ||
    b.id - a.id,
);
let selected = cases[0],
  event = last(selected),
  tab = 0,
  more = false,
  query = "",
  statusFilter = "",
  severity = "",
  showList = false;
$("demo").insertAdjacentHTML("afterbegin", icon("lock"));
$("nav").innerHTML = names
  .map((n, i) => `<button onclick="go(${i})">${n}</button>`)
  .join("");
function go(i) {
  [...$("nav").children].forEach((b, j) =>
    b.setAttribute("aria-current", j === i ? "page" : "false"),
  );
  $("main").innerHTML = [queue, rules, replay, analysis][i]();
  if (i === 0) {
    $("search").value = query;
    $("status").value = statusFilter;
    $("severity").value = severity;
    filterList();
    detail();
  }
  window.scrollTo(0, 0);
}
function queue() {
  const choices = (items) =>
    items.map((x) => `<option value="${x}">${label(x)}</option>`).join("");
  return (
    heading(
      "Case queue",
      `${cases.length} cases from ${fmt(data.replay.summary.events)} synthetic events <span class="dates">Jan 1 – Mar 31, 2026</span>`,
    ) +
    `
 <div class="workspace ${showList ? "show-list" : ""}" id="workspace">
 <aside class="box" aria-label="Case list">
 <div class="tools">
 <label class="search">${icon("search")}<input type="search" aria-label="Find cases" id="search" placeholder="Search cases, accounts or rules" oninput="query=this.value;filterList()"></label>
 <div class="filter"><select id="status" aria-label="Status" onchange="statusFilter=this.value;filterList()"><option value="">All statuses</option>${choices(statuses)}</select>
 <select id="severity" aria-label="Severity" onchange="severity=this.value;filterList()"><option value="">All severities</option>${choices(levels)}</select></div>
 </div>
 <div id="list"></div>
 </aside><section id="detail" class="box pad" aria-label="Selected case"></section></div>`
  );
}
function filterList() {
  const filtered = cases.filter(
    (c) =>
      (!statusFilter || c.status === statusFilter) &&
      (!severity || c.severity === severity) &&
      [
        cid(c),
        c.account_id,
        ...c.events.flatMap((e) => [
          e.idempotency_key,
          ...hits(e).flatMap((r) => [r.rule_key, titles[r.rule_key]]),
        ]),
      ]
        .join(" ")
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  if (!filtered.includes(selected)) {
    selected = filtered[0];
    event = selected && last(selected);
    tab = 0;
    more = false;
    detail();
  }
  $("list").innerHTML =
    filtered
      .map(
        (
          c,
        ) => `<button class="entry" id="entry${c.id}" aria-pressed="${selected === c}" onclick="selectCase(${c.id})">
 <span class="row"><span class="code">${cid(c)}</span>${tag(c.severity)}</span>
 <strong>${title(c)}</strong><span class="sub row"><span>${c.account_id} &nbsp; · &nbsp; ${c.events.length} event${c.events.length === 1 ? "" : "s"}</span>${label(c.status)}</span></button>`,
      )
      .join("") || '<p class="empty">No cases match these filters.</p>';
  $("list").scrollTop = 0;
}
function selectCase(id, key) {
  selected = cases.find((c) => c.id === id);
  event =
    selected.events.find((e) => e.idempotency_key === key) || last(selected);
  tab = 0;
  more = false;
  showList = false;
  $("workspace").classList.remove("show-list");
  document
    .querySelectorAll(".entry")
    .forEach((b) => b.setAttribute("aria-pressed", b.id === "entry" + id));
  detail();
  if (matchMedia("(max-width:730px)").matches) window.scrollTo(0, 0);
}
function detail() {
  const c = selected;
  if (!c) {
    $("detail").innerHTML =
      '<div class="empty">Choose a different status, severity or search term.</div>';
    return;
  }
  $("detail").innerHTML =
    `<button class="mobile link" onclick="showList=true;$('workspace').classList.add('show-list');$('search').focus()">← Browse cases</button>
 <div class="headline"><div class="row"><h2>Case ${cid(c)}</h2>${tag(c.status)}</div>${tag(c.severity)}</div>
 <div class="sub">${c.account_id} &nbsp; · &nbsp; ${c.assigned_to || "Unassigned"} &nbsp; · &nbsp; ${c.events.length} flagged event${c.events.length > 1 ? "s" : ""}</div>
 <div class="tabs">${["Findings", "History", "Audit trail"].map((x, i) => `<button aria-pressed="${tab === i}" onclick="tab=${i};detail();document.querySelectorAll('.tabs button')[tab].focus()">${x}</button>`).join("")}</div>
 ${[findings, historyView, auditView][tab](c)}`;
}
const waves = `<svg class="wave" aria-hidden="true" viewBox="0 0 400 160" preserveAspectRatio="none">${Array.from({ length: 34 }, (_, i) => `<path d="M 0 ${160 + i * 2} C 145 ${160 - i * 6}, 245 ${-120 + i * 12}, 414 ${95 - i * 3}" fill="none" stroke="#83c8ff" opacity=".34" stroke-width=".9"/>`).join("")}</svg>`;
function changeEvent(i) {
  event = selected.events[i];
  more = false;
  detail();
  $("events").focus();
}
function findings(c) {
  const e = event,
    flags = hits(e);
  const line = (r) =>
    fold(
      tag(r.outcome) + titles[r.rule_key],
      code({
        rule: r.rule_key,
        rule_id: r.rule_id,
        version: e.rule_set_id,
        severity: r.severity,
        observed: r.observed_values,
        parameters: r.parameters,
      }),
      r.reason_text,
    );
  return `${c.events.length > 1 ? `<div class="row between eventbar"><label for="events">Flagged event</label><select id="events" onchange="changeEvent(this.value)">${c.events.map((x, i) => `<option value="${i}" ${e.id === x.id ? "selected" : ""}>#${x.id} · ${label(x.event_type)}${x.amount_cents ? " · " + money(x.amount_cents) : ""}</option>`).join("")}</select></div>` : ""}
 <div class="ticket">${waves}<span class="caps">${label(e.event_type)} &nbsp; / &nbsp; Event #${e.id}</span><small class="stamp">Rule set v${e.rule_set_id}</small>
 <strong>${e.amount_cents ? money(e.amount_cents) + ' <span class="money">' + e.currency + "</span>" : "Account update"}</strong>
 <div class="row ticket-info">${e.counterparty_name ? "<span>" + escapeHTML(e.counterparty_name) + "</span>" : ""}<span class="dates">${date(e.occurred_at)}</span></div></div>
 <div class="row between"><h3>Rule outcomes</h3><small>${flags.length} flagged / ${e.rules.length} checked</small></div>
 <div class="results">${flags.map(line).join("")}${
   more
     ? e.rules
         .filter((r) => r.outcome !== "flag")
         .map(line)
         .join("")
     : ""
 }</div>
 <button class="link" id="expand" aria-expanded="${more}" onclick="more=!more;detail();$('expand').focus({preventScroll:true})">${more ? "Show flagged rules only" : "Show all " + e.rules.length + " rules"} ${icon("down")}</button>
 <div class="raw">${fold("Event inputs and identifiers", code({ payload: e.raw_payload, payload_hash: e.payload_hash, evaluation: e.evaluation_id, version: e.rule_set_id, evaluator: e.evaluator_version }))}</div>`;
}
function historyView(c) {
  return `<div class="timeline"><article><strong>Case opened</strong><p>${c.events.length} flagged event${c.events.length > 1 ? "s" : ""} linked to ${c.account_id}.</p><small>${date(c.opened_at)}</small></article>${c.actions.map((a) => `<article><strong>${label(a.action)} · ${escapeHTML(a.actor)}</strong><p>${escapeHTML(a.reason_text)}</p><small>${date(a.created_at)}</small></article>`).join("")}</div>`;
}
function auditView(c) {
  return `<p style="margin:16px 0">This excerpt shows the case and its linked events. The full chain was verified at export.</p><div class="results">${c.audit.map((a) => fold(`<span class="code">#${a.sequence}</span> ${label(a.entity_type)} · ${label(a.action)}`, code(a), date(a.created_at) + " · " + a.actor)).join("")}${fold("Verified chain head", code(audit))}</div>`;
}
function rules() {
  const [base, draft] = data.versions;
  return (
    heading(
      "Rule sets",
      "Compare the active configuration with the proposed changes.",
    ) +
    `<div class="stack"><section class="box pad"><h2>Version 1 → Version 2</h2><p>${escapeHTML(draft.change_note)}</p>${table(["Parameter", "v1 · Active", "v2 · Draft"], [["Outbound amount", money(base.rules[0].parameters.limit_cents), money(draft.rules[0].parameters.limit_cents)]])}</section>
 ${data.versions
   .map(
     (v) =>
       `<section class="box pad"><div class="row"><h2>Version ${v.version}</h2>${tag(v.status)}</div><p>${escapeHTML(v.change_note)} · ${v.rules.length} rules</p><div class="results">${v.rules
         .map((r) =>
           fold(
             tag(r.severity) + titles[r.rule_key],
             code(r),
             Object.entries(r.parameters)
               .map(([k, x]) => label(k) + " = " + x)
               .join(" · "),
           ),
         )
         .join("")}</div></section>`,
   )
   .join("")}</div>`
  );
}
function locate(key) {
  query = "";
  severity = "";
  statusFilter = "";
  showList = false;
  const c = cases.find((x) => x.events.some((e) => e.idempotency_key === key));
  selected = c;
  event = c.events.find((e) => e.idempotency_key === key);
  tab = 0;
  more = false;
  go(0);
  $("entry" + c.id).scrollIntoView({ block: "nearest" });
  window.scrollTo(0, 0);
}
function replay() {
  const run = data.replay,
    s = run.summary;
  return (
    heading(
      "Replay comparison",
      "Recorded run 01 · Same 5,000 events, same order, two rule versions.",
    ) +
    `<div class="stack"><section class="box pad"><h2>What changed at $2,500?</h2><p>The higher outbound threshold removed ${s.flips} flags. The original cases and decisions remain unchanged.</p>
 <div class="metrics">${[
   ["v1 flagged", s.baseline_flags],
   ["v2 flagged", s.candidate_flags],
   ["Decisions changed", s.flips],
 ]
   .map(
     ([t, n]) =>
       `<div class="metric"><span>${t}</span><strong>${n}</strong><small>of ${fmt(s.events)} events</small></div>`,
   )
   .join("")}</div></section>
 <section class="box pad"><h2>Flags by rule</h2><p>One event can trigger several rules.</p>${table(
   ["Rule", "v1", "v2", "Change"],
   Object.entries(s.per_rule).map(([k, v]) => [
     titles[k],
     v.baseline,
     v.candidate,
     v.delta,
   ]),
 )}</section>
 <section class="box pad"><h2>Changed events</h2><p>Select an event to inspect the original case.</p>${table(
   ["Event key", "Original", "Replay", "Reason"],
   run.changes.map((x) => [
     `<button class="link" onclick="locate('${x.event_id}')">${x.event_id}</button>`,
     tag(x.baseline_outcome),
     tag(x.candidate_outcome),
     label(x.flip_reason),
   ]),
 )}</section></div>`
  );
}
const rate = (x) =>
  `<b>${x.d ? x.percent + "%" : "N/A"}</b><small>${fmt(x.n)} / ${fmt(x.d)}</small>`;
function analysis() {
  return (
    heading(
      "Flag analysis",
      "Synthetic labels measure the generator. These results cannot predict real-world performance.",
    ) +
    `<div class="stack">
 <section class="box pad"><h2>Outbound threshold sweep</h2><p>At $2,500 the rule catches all 125 injected amounts. At $3,000 it misses 25. Each row uses the same 5,000 synthetic events.</p>
 ${table(
   ["Threshold", "Flags", "Precision proxy", "Pattern capture"],
   data.sweep.map((x) => [
     money(x.limit_cents),
     `${x.flags}<div class="bar"><i style="width:${(x.flags / data.sweep[0].flags) * 100}%"></i></div>`,
     rate(x.precision_proxy),
     rate(x.capture),
   ]),
 ).replace(
   '<tr><td data-label="Threshold">$2,500.00',
   '<tr class="highlight"><td data-label="Threshold">$2,500.00',
 )}</section>
 <section class="box pad"><h2>Rule performance · v1</h2><p>Flag rate uses applicable events. Clear rate counts flags in cleared cases. Precision proxy counts flags matching injected labels among labeled flags. Decisions are scripted.</p>
 ${table(
   ["Rule", "Checked", "Flag rate", "Clear rate", "Precision proxy"],
   data.stats.map((r) => [
     titles[r.rule_key],
     fmt(r.evaluated),
     rate(r.flag_rate),
     rate(r.clear_rate),
     rate(r.precision_proxy),
   ]),
 )}</section></div>`
  );
}
go(0);
