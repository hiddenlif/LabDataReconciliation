(() => {
  "use strict";

  const PAGE = 100;
  const STRIP_LIMIT = 300;
  const SVG = "http://www.w3.org/2000/svg";
  const $ = (id) => document.getElementById(id);

  /* Wording follows the decision rules in reconciliation/core.py. */
  const POLICY_RULES = new Map([
    ["strict", "Holds an entity when any row is invalid or the highest revision is ambiguous."],
    ["review", "Allows invalid older rows when the revision order is intact."],
    ["latest", "Allows invalid older rows. Settles competing highest revisions by lowest record ID, then lowest amount."],
  ]);

  const REASONS = new Map([
    ["approved", ["Approved", "The highest revision is approved and every row passed validation."]],
    ["invalid_history_ignored", ["Older invalid row allowed", "An older row failed validation. This policy allows that because the highest revision is valid and approved."]],
    ["tie_broken", ["Tie settled by rule", "Different records share the highest revision. This policy takes the lowest record ID, then the lowest amount."]],
    ["ambiguous_latest", ["Ambiguous highest revision", "Different records share the highest revision. This policy holds the entity."]],
    ["pending", ["Highest revision pending", "A row at the highest revision is awaiting approval."]],
    ["shared_id", ["Shared record ID", "A record ID in this entity also appears under another key."]],
    ["invalid_key", ["Invalid key", "The entity key is blank or malformed."]],
    ["invalid_revision", ["Invalid revision", "A revision is blank or is not a whole number, so the rows have no reliable order."]],
    ["invalid_id", ["Invalid record ID", "A record ID is blank or malformed."]],
    ["invalid_amount", ["Invalid amount", "An amount does not match the format of its source file."]],
    ["invalid_timestamp", ["Invalid timestamp", "A timestamp cannot be read."]],
    ["missing_offset", ["Missing UTC offset", "A timestamp has no UTC offset."]],
    ["invalid_state", ["Invalid state", "A state is neither approved nor pending."]],
  ]);

  const DISPOSITIONS = new Map([
    ["selected", "This row supplies the accepted record."],
    ["duplicate", "This row carries the same record as the selected row."],
    ["superseded", "This row has a lower revision than the selected row."],
    ["competing", "This row shares the highest revision and holds a different record."],
    ["invalid", "This row failed validation."],
    ["quarantined", "This row is held with its entity."],
  ]);

  /* Original column names, as declared for each export. */
  const COLUMNS = new Map([
    ["ledger.csv", { key: "invoice", id: "entry", revision: "revision", state: "state", amount: "usd", timestamp: "posted" }],
    ["portal.csv", { key: "ticket", id: "event", revision: "version", state: "decision", amount: "cents", timestamp: "timestamp" }],
  ]);

  const state = { base: null, other: null, trace: null, key: null, view: "all", query: "", limit: PAGE };
  let policies = [];
  let keys = [];
  let visible = [];

  /* ---------- DOM helpers: all data enters as text nodes ---------- */

  function fill(node, attrs, kids) {
    for (const [name, value] of Object.entries(attrs || {})) {
      if (value === null || value === undefined || value === false) continue;
      node.setAttribute(name, value === true ? "" : String(value));
    }
    for (const kid of kids.flat()) {
      if (kid === null || kid === undefined) continue;
      node.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    }
    return node;
  }
  const el = (tag, attrs, ...kids) => fill(document.createElement(tag), attrs, kids);
  const svg = (tag, attrs, ...kids) => fill(document.createElementNS(SVG, tag), attrs, kids);

  function glyph(kind, className) {
    const solid = kind === "accepted" || kind === "selected";
    return svg("svg", { viewBox: "0 0 22 22", class: className, "aria-hidden": "true", focusable: "false" },
      solid ? svg("path", { d: "M11 0l11 11-11 11L0 11z", class: `glyph-${kind}` })
        : svg("rect", { x: 3, y: 3, width: 16, height: 16, class: "glyph-other" }));
  }

  const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);
  const count = (n, one, many) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
  const keyText = (key) => (key.trim() === "" ? "(blank key)" : key);
  const reasonLabel = (code) => (REASONS.has(code) ? REASONS.get(code)[0] : code || "No reason given");

  function usd(cents) {
    const size = Math.abs(cents);
    const dollars = Math.floor(size / 100).toLocaleString("en-US");
    return `${cents < 0 ? "-" : ""}$${dollars}.${String(size % 100).padStart(2, "0")}`;
  }

  /* Same formats that the reconciler accepts: portal cents, ledger dollars. */
  function readCents(row) {
    if (row.source === "portal.csv") return /^[0-9]{1,12}$/.test(row.amount) ? Number(row.amount) : null;
    if (row.source === "ledger.csv") return /^[0-9]{1,10}\.[0-9]{2}$/.test(row.amount) ? Number(row.amount.replace(".", "")) : null;
    return null;
  }

  /* ---------- Validation ---------- */

  function inspect(data) {
    const problems = [];
    const need = (ok, text) => { if (!ok) problems.push(text); return ok; };
    const object = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
    const text = (v) => typeof v === "string";
    const whole = (v) => Number.isSafeInteger(v) && v >= 0;

    if (!need(object(data), "EXAMPLE must be an object.")) return problems;
    need(data.schema_version === 1, "schema_version must be 1.");
    if (!need(Array.isArray(data.policies) && data.policies.length > 0, "policies must be a list with at least one policy.")) return problems;

    const names = new Set();
    data.policies.forEach((policy, p) => {
      const at = `policies[${p}]`;
      if (!need(object(policy), `${at} must be an object.`)) return;
      need(text(policy.name) && policy.name !== "", `${at}.name must be text.`);
      need(!names.has(policy.name), `${at}.name repeats an earlier policy.`);
      names.add(policy.name);
      for (const field of ["rows", "entities", "accepted", "quarantined"]) {
        need(object(policy.summary) && whole(policy.summary[field]), `${at}.summary.${field} must be a whole number.`);
      }
      if (!need(Array.isArray(policy.records), `${at}.records must be a list.`)) return;
      const seen = new Set();
      policy.records.forEach((record, r) => {
        const here = `${at}.records[${r}]`;
        if (!need(object(record), `${here} must be an object.`)) return;
        need(text(record.key), `${here}.key must be text.`);
        need(!seen.has(record.key), `${here}.key repeats an earlier record.`);
        seen.add(record.key);
        need(record.status === "accepted" || record.status === "quarantined", `${here}.status must be accepted or quarantined.`);
        need(text(record.reason), `${here}.reason must be text.`);
        if (record.status === "accepted") {
          need(text(record.selected), `${here}.selected must name the accepted record.`);
          need(whole(record.amount_cents), `${here}.amount_cents must be a whole number.`);
        } else {
          need(record.selected === null, `${here}.selected must be null when quarantined.`);
          need(record.amount_cents === null, `${here}.amount_cents must be null when quarantined.`);
        }
        if (!need(Array.isArray(record.lineage), `${here}.lineage must be a list.`)) return;
        record.lineage.forEach((row, n) => {
          const line = `${here}.lineage[${n}]`;
          if (!need(object(row), `${line} must be an object.`)) return;
          need(whole(row.line), `${line}.line must be a whole number.`);
          for (const field of ["source", "id", "revision", "state", "amount", "disposition"]) {
            need(text(row[field]), `${line}.${field} must be text.`);
          }
        });
      });
    });
    return problems;
  }

  function showProblem(title, explanation, items) {
    const list = items.slice(0, 6).map((item) => el("li", null, item));
    $("problem").replaceChildren(
      el("h2", null, title),
      el("p", null, explanation),
      ...(list.length ? [el("ul", null, list)] : []),
      ...(items.length > 6 ? [el("p", null, `${count(items.length - 6, "more problem", "more problems")} in this file.`)] : []),
    );
    $("problem").hidden = false;
  }

  /* Report disagreement between supplied summaries and supplied records. */
  function findMismatches() {
    const notes = [];
    for (const policy of policies) {
      const listed = {
        rows: policy.records.reduce((sum, record) => sum + record.lineage.length, 0),
        entities: policy.records.length,
        accepted: policy.records.filter((record) => record.status === "accepted").length,
        quarantined: policy.records.filter((record) => record.status === "quarantined").length,
      };
      const off = Object.keys(listed).filter((field) => listed[field] !== policy.summary[field]);
      if (off.length) {
        notes.push(`The ${policy.name} summary differs from its listed records: ${off.map((field) => `${field} ${policy.summary[field]} in the summary, ${listed[field]} listed`).join("; ")}.`);
      }
      const missing = keys.length - policy.byKey.size;
      if (missing) notes.push(`${policy.name} has no record for ${count(missing, "key", "keys")} listed by another policy.`);
    }
    return notes;
  }

  /* ---------- Comparison ---------- */

  const policyNamed = (name) => policies.find((policy) => policy.name === name);

  function changesBetween(left, right) {
    if (!left && !right) return [];
    if (!left || !right) return ["Listed once"];
    if (left.status !== right.status) return ["Status"];
    const changes = [];
    if (left.selected !== right.selected) changes.push("Record");
    if (left.amount_cents !== right.amount_cents) changes.push("Amount");
    if (left.reason !== right.reason) changes.push("Reason");
    return changes;
  }

  function compareAll() {
    const left = policyNamed(state.base).byKey;
    const right = policyNamed(state.other).byKey;
    return keys.map((key) => {
      const a = left.get(key);
      const b = right.get(key);
      return { key, a, b, changes: changesBetween(a, b), held: a?.status === "quarantined" || b?.status === "quarantined" };
    });
  }

  /* ---------- Outcomes table ---------- */

  function strip(policy) {
    const total = keys.length;
    const accepted = policy.records.filter((record) => record.status === "accepted").length;
    const label = `${count(accepted, "accepted entity", "accepted entities")} and ${count(policy.records.length - accepted, "quarantined entity", "quarantined entities")} in key order`;
    const image = svg("svg", { class: "strip", viewBox: "0 0 1000 40", preserveAspectRatio: "none", role: "img", "aria-label": label });
    if (!total) return image;
    if (total > STRIP_LIMIT) {
      const edge = (accepted / total) * 1000;
      const held = ((policy.records.length - accepted) / total) * 1000;
      image.setAttribute("aria-label", label.replace(" in key order", ", drawn as proportions"));
      image.append(svg("rect", { x: 0, y: 0, width: edge, height: 40, class: "accepted" }),
        svg("rect", { x: edge, y: 27, width: held, height: 13, class: "quarantined" }));
      return image;
    }
    const step = 1000 / total;
    keys.forEach((key, i) => {
      const record = policy.byKey.get(key);
      if (!record) return;
      const good = record.status === "accepted";
      image.append(svg("rect", { x: i * step, y: good ? 0 : 27, width: step * 0.72, height: good ? 40 : 13, class: record.status }));
    });
    return image;
  }

  function renderTally() {
    const measure = (label, value) => el("td", { role: "cell", class: "num" }, el("span", { class: "col-label", "aria-hidden": "true" }, label), value);
    $("tally-body").replaceChildren(...policies.map((policy) => {
      const total = policy.records.reduce((sum, record) => sum + (record.amount_cents ?? 0), 0);
      const { rows, entities, accepted, quarantined } = policy.summary;
      return el("tr", { role: "row" },
        el("th", { role: "rowheader", scope: "row" },
          el("span", { class: "policy-name" }, policy.name),
          POLICY_RULES.has(policy.name) ? el("span", { class: "policy-rule" }, POLICY_RULES.get(policy.name)) : null),
        el("td", { role: "cell", class: "strip-cell" }, strip(policy)),
        measure("Source rows", rows.toLocaleString("en-US")),
        measure("Entities", entities.toLocaleString("en-US")),
        measure("Accepted", accepted.toLocaleString("en-US")),
        measure("Quarantined", quarantined.toLocaleString("en-US")),
        measure("Accepted total, USD", usd(total)));
    }));
  }

  /* ---------- Ledger ---------- */

  function verdict(status) {
    return el("span", { class: "verdict" }, glyph(status), el("span", null, capital(status)));
  }

  function outcomeCell(record, policyName) {
    const label = el("span", { class: "col-label", "aria-hidden": "true" }, policyName);
    if (!record) return el("td", { role: "cell" }, label, el("span", { class: "sub" }, "No record listed"));
    return el("td", { role: "cell" }, label, verdict(record.status),
      record.status === "accepted"
        ? [el("span", { class: "money" }, usd(record.amount_cents)), el("span", { class: "sub" }, `Record ${record.selected}`)]
        : el("span", { class: "sub" }, reasonLabel(record.reason)));
  }

  function ledgerRow(item, index) {
    const open = item.key === state.key;
    const changed = item.changes.length > 0;
    return el("tr", { role: "row", class: open ? "open" : null, "data-index": index },
      el("th", { role: "rowheader", scope: "row" },
        el("button", { type: "button", class: "key", "aria-current": open ? "true" : null }, keyText(item.key))),
      outcomeCell(item.a, state.base),
      el("td", { role: "cell" }, el("span", { class: changed ? "change yes" : "change no" }, changed ? item.changes.join(", ") : "Same")),
      outcomeCell(item.b, state.other));
  }

  function emptyMessage() {
    if (!keys.length) return "This example lists no entities.";
    if (state.query.trim()) return `No key in this view contains "${state.query.trim()}".`;
    if (state.view === "changed") {
      return state.base === state.other
        ? `Both columns show ${state.base}. Choose two different policies to see changes.`
        : `${capital(state.base)} and ${state.other} agree on every entity.`;
    }
    return "Every entity is accepted under the policies shown.";
  }

  function renderLedger() {
    const all = compareAll();
    const held = all.filter((item) => item.held);
    const changed = all.filter((item) => item.changes.length);
    $("count-all").textContent = all.length;
    $("count-quarantined").textContent = held.length;
    $("count-changed").textContent = changed.length;

    const needle = state.query.trim().toLowerCase();
    const pool = state.view === "quarantined" ? held : state.view === "changed" ? changed : all;
    visible = pool.filter((item) => keyText(item.key).toLowerCase().includes(needle));
    const shown = visible.slice(0, state.limit);

    $("head-base").textContent = state.base;
    $("head-other").textContent = state.other;
    $("ledger-body").replaceChildren(...shown.map(ledgerRow));
    $("ledger").hidden = shown.length === 0;
    $("ledger-empty").hidden = shown.length > 0;
    $("empty-text").textContent = shown.length ? "" : emptyMessage();
    $("clear").hidden = !state.query && state.view === "all";
    $("more").hidden = shown.length >= visible.length;

    const scope = state.view === "quarantined" ? " Quarantined under either policy."
      : state.view === "changed" ? ` Changed between ${state.base} and ${state.other}.` : "";
    $("ledger-status").textContent = `Showing ${shown.length} of ${count(all.length, "entity", "entities")}.${scope}`;
  }

  function openRecord(key) {
    state.key = key;
    for (const row of $("ledger-body").children) {
      const open = visible[Number(row.dataset.index)].key === key;
      row.classList.toggle("open", open);
      const button = row.querySelector(".key");
      if (open) button.setAttribute("aria-current", "true");
      else button.removeAttribute("aria-current");
    }
    renderDetail();
    if (matchMedia("(max-width: 1079px)").matches) {
      $("detail").scrollIntoView({ block: "start" });
      $("detail-title").focus({ preventScroll: true });
    } else {
      $("detail").scrollTop = 0;
      announce(`${keyText(key)} opened in the record panel.`);
    }
  }

  /* ---------- Record panel ---------- */

  function renderDetail() {
    const panel = $("detail");
    if (state.key === null) {
      panel.replaceChildren(
        el("p", { class: "kicker" }, "Record provenance"),
        el("h2", { id: "detail-title", tabindex: "-1" }, "No record open"),
        el("p", null, keys.length ? "Choose a key in the ledger to see its source rows." : "The example has no records to trace."));
      return;
    }

    const options = policies.map((policy) => {
      const record = policy.byKey.get(state.key);
      const input = el("input", { type: "radio", name: "trace", value: policy.name });
      input.checked = policy.name === state.trace;
      input.addEventListener("change", () => { state.trace = policy.name; renderTrace(); });
      return el("label", { class: "option" }, input,
        el("span", { class: "name" }, policy.name),
        record ? verdict(record.status) : el("span", null, "No record"),
        el("span", { class: "money" }, record?.status === "accepted" ? usd(record.amount_cents) : ""),
        record ? el("span", { class: "sub" }, reasonLabel(record.reason)) : null);
    });

    panel.replaceChildren(
      el("p", { class: "kicker" }, "Record provenance"),
      el("h2", { id: "detail-title", tabindex: "-1" }, keyText(state.key)),
      el("fieldset", { class: "options" }, el("legend", null, "Trace under policy"), options),
      el("div", { id: "trace", class: "trace" }),
      el("a", { class: "back", href: "#compare" }, "Back to the ledger"));
    renderTrace();
  }

  function rawValue(value) {
    return value.trim() === "" ? el("span", { class: "blank" }, value === "" ? "(blank)" : "(spaces only)") : el("span", { class: "raw" }, value);
  }

  function sourceRow(row, index, selectedAt) {
    const columns = COLUMNS.get(row.source);
    const pair = (label, field, value, extra) => el("div", null,
      el("dt", null, label, columns ? [" ", el("code", null, columns[field])] : null),
      el("dd", null, rawValue(value), extra || null));
    const cents = readCents(row);
    const reading = el("span", { class: "sub" }, cents === null ? "No valid USD reading" : `${usd(cents)} USD`);
    const classes = ["slip"];
    if (row.disposition === "selected") classes.push("selected");
    if (index <= selectedAt) classes.push("path-in");
    if (index < selectedAt) classes.push("path-out");

    return el("li", { class: classes.join(" ") },
      glyph(row.disposition, "node"),
      el("div", { class: "slip-body" },
        el("p", { class: "slip-head" }, el("span", null, `${row.source}, line ${row.line}`), el("strong", null, capital(row.disposition))),
        el("dl", null,
          pair("Key", "key", state.key),
          pair("Record ID", "id", row.id),
          pair("Revision", "revision", row.revision),
          pair("State", "state", row.state),
          pair("Amount", "amount", row.amount, reading),
          typeof row.timestamp === "string" ? pair("Time", "timestamp", row.timestamp) : null),
        DISPOSITIONS.has(row.disposition) ? el("p", { class: "slip-note" }, DISPOSITIONS.get(row.disposition),
          row.collision === true ? " Its record ID also appears under another key." : null) : null));
  }

  function renderTrace() {
    const record = policyNamed(state.trace).byKey.get(state.key);
    const heading = el("h3", null, `Source trace, ${state.trace}`);
    if (!record) {
      $("trace").replaceChildren(heading, el("p", null, "This policy lists no record for this key."));
      return;
    }

    const accepted = record.status === "accepted";
    const selectedAt = accepted ? record.lineage.findIndex((row) => row.disposition === "selected") : -1;
    const tallies = new Map();
    for (const row of record.lineage) tallies.set(row.disposition, (tallies.get(row.disposition) || 0) + 1);
    const breakdown = [...tallies].map(([name, n]) => `${n} ${name}`).join(", ");

    const outcome = el("li", { class: selectedAt >= 0 ? "outcome path-out" : "outcome" },
      glyph(record.status, "node"),
      el("p", null, el("strong", null, capital(record.status))),
      accepted
        ? [el("p", { class: "figure" }, usd(record.amount_cents), " ", el("small", null, "USD")),
          el("p", null, "Selected record ", el("code", null, record.selected))]
        : el("p", { class: "figure" }, "No amount accepted"),
      el("p", null, REASONS.has(record.reason) ? [REASONS.get(record.reason)[1], " "] : "Reason: ", el("code", null, record.reason || "(blank)")));

    const download = el("button", { type: "button", class: "primary" }, "Download receipt");
    download.addEventListener("click", () => downloadReceipt(record));
    const print = el("button", { type: "button" }, "Print");
    print.addEventListener("click", () => window.print());

    $("trace").replaceChildren(
      heading,
      el("p", { class: "sub" }, record.lineage.length
        ? `${count(record.lineage.length, "source row", "source rows")}: ${breakdown}. Values appear as supplied.`
        : "This record lists no source rows."),
      el("ol", { class: "rail" }, outcome, record.lineage.map((row, index) => sourceRow(row, index, selectedAt))),
      ...(accepted && selectedAt < 0 ? [el("p", null, "No source row is marked as selected in this file.")] : []),
      el("div", { class: "actions" }, download, print));
  }

  function downloadReceipt(record) {
    const receipt = {
      receipt_version: 1,
      data: "Synthetic administrative example",
      currency: "USD",
      source_schema_version: window.EXAMPLE.schema_version,
      policy: state.trace,
      record,
    };
    const safe = (text) => text.replace(/[^A-Za-z0-9_-]/g, "_").slice(0, 64) || "record";
    const name = `receipt-${safe(state.trace)}-${safe(record.key)}.json`;
    const url = URL.createObjectURL(new Blob([JSON.stringify(receipt, null, 2) + "\n"], { type: "application/json" }));
    const link = el("a", { href: url, download: name, hidden: true });
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    announce(`Receipt prepared: ${name}`);
  }

  function announce(message) {
    $("announce").textContent = message;
  }

  /* ---------- Controls ---------- */

  function resetLimitAndRender() {
    state.limit = PAGE;
    renderLedger();
  }

  function connectControls() {
    for (const [id, field] of [["base", "base"], ["other", "other"]]) {
      $(id).replaceChildren(...policies.map((policy) => el("option", { value: policy.name }, policy.name)));
      $(id).value = state[field];
      $(id).addEventListener("change", (event) => {
        state[field] = event.target.value;
        state.trace = event.target.value;
        resetLimitAndRender();
        renderDetail();
      });
    }
    $("query").value = "";
    $("query").addEventListener("input", (event) => { state.query = event.target.value; resetLimitAndRender(); });

    const views = [...document.querySelectorAll('input[name="view"]')];
    for (const input of views) {
      input.checked = input.value === state.view;
      input.addEventListener("change", () => { state.view = input.value; resetLimitAndRender(); });
    }
    $("clear").addEventListener("click", () => {
      state.query = "";
      state.view = "all";
      $("query").value = "";
      for (const input of views) input.checked = input.value === "all";
      resetLimitAndRender();
      $("query").focus();
    });
    $("more").addEventListener("click", () => {
      const next = state.limit;
      state.limit += PAGE;
      renderLedger();
      $("ledger-body").children[next]?.querySelector(".key").focus();
    });

    $("ledger-body").addEventListener("click", (event) => {
      const row = event.target.closest("tr");
      if (row) openRecord(visible[Number(row.dataset.index)].key);
    });
    $("ledger-body").addEventListener("keydown", (event) => {
      if (!event.target.matches(".key") || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
      const buttons = [...$("ledger-body").querySelectorAll(".key")];
      const at = buttons.indexOf(event.target);
      const target = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: buttons.length - 1 }[event.key];
      if (target === undefined) return;
      event.preventDefault();
      buttons[Math.max(0, Math.min(buttons.length - 1, target))].focus();
    });
  }

  function connectTheme() {
    const root = document.documentElement;
    const button = $("theme");
    const system = matchMedia("(prefers-color-scheme: dark)");
    let chosen = false;
    try { chosen = localStorage.getItem("ledger-theme") !== null; } catch { /* storage unavailable */ }
    const apply = (dark) => {
      root.dataset.theme = dark ? "dark" : "light";
      button.setAttribute("aria-pressed", String(dark));
    };
    apply(root.dataset.theme === "dark");
    button.addEventListener("click", () => {
      chosen = true;
      apply(root.dataset.theme !== "dark");
      try { localStorage.setItem("ledger-theme", root.dataset.theme); } catch { /* storage unavailable */ }
    });
    system.addEventListener("change", (event) => { if (!chosen) apply(event.matches); });
  }

  /* ---------- Start ---------- */

  connectTheme();

  if (window.EXAMPLE === undefined) {
    showProblem("The example data did not load",
      "This page needs example.js in the same folder as index.html. Restore that file, then reload the page.", []);
    return;
  }
  const problems = inspect(window.EXAMPLE);
  if (problems.length) {
    showProblem("The example data could not be read", "Correct example.js, then reload the page. These entries need attention:", problems);
    return;
  }

  policies = window.EXAMPLE.policies.map((policy) => ({ ...policy, byKey: new Map(policy.records.map((record) => [record.key, record])) }));
  keys = [...new Set(policies.flatMap((policy) => policy.records.map((record) => record.key)))];
  state.base = policies[0].name;
  state.other = policies[policies.length - 1].name;
  state.trace = state.other;
  const first = compareAll().find((item) => item.changes.length);
  state.key = first ? first.key : keys[0] ?? null;

  const notes = findMismatches();
  $("notices").replaceChildren(...notes.map((note) => el("p", null, note)));
  $("notices").hidden = notes.length === 0;

  connectControls();
  renderTally();
  renderLedger();
  renderDetail();
  $("app").hidden = false;
})();
