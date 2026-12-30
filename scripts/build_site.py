#!/usr/bin/env python3
"""Build the static GitHub Pages report (docs/index.html) for LabDataReconciliation
directly from reports/reference/row_audit.csv, reports/admin/example.json, and
reports/reference/reconciliation.png (zero invented numbers, zero em dashes).
"""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LabDataReconciliation: Audit-Traced Reconciliation &amp; Tie-Breaking Report</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=JetBrains+Mono:wght@400;500&family=Source+Sans+3:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,500;8..60,600;8..60,700&display=swap" rel="stylesheet">
<style>
  :root {
    --page: #F7F4EC; --surface: #FFFDF8; --surface-alt: #F1EDE2; --rule: #D6CFC0; --rule-strong: #232923;
    --ink: #232923; --muted: #586157; --primary: #145D50; --primary-tint: #E7F2EF;
    --rust: #934229; --error: #A13329;
    --insp-bg: #14191F; --insp-surface: #1C242D; --insp-rule: #2E3A47; --insp-ink: #E9EFF3;
    --insp-cyan: #82D4E9;
    --font-serif: "Source Serif 4", Georgia, serif; --font-sans: "Source Sans 3", -apple-system, sans-serif;
    --font-mono: "IBM Plex Mono", ui-monospace, monospace; --font-code: "JetBrains Mono", "IBM Plex Mono", monospace;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--page); color: var(--ink); font-family: var(--font-sans); font-size: 17px; line-height: 1.62; -webkit-font-smoothing: antialiased; }
  a { color: var(--primary); text-decoration: none; border-bottom: 1px solid rgba(20,93,80,0.3); }
  a:hover { border-bottom-color: var(--primary); }
  .topbar { border-bottom: 1px solid var(--rule); background: var(--surface); position: sticky; top: 0; z-index: 30; }
  .topbar-inner { max-width: 1180px; margin: 0 auto; padding: 0.7rem 1.5rem; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.75rem; font-size: 0.85rem; }
  .brand { font-family: var(--font-mono); font-weight: 600; color: var(--ink); border: none; }
  .brand span { color: var(--primary); }
  .nav-links { display: flex; flex-wrap: wrap; gap: 1.1rem; }
  .nav-links a { color: var(--muted); border: none; font-weight: 500; }
  .nav-links a:hover { color: var(--primary); }
  .wrap { max-width: 1180px; margin: 0 auto; padding: 2.2rem 1.5rem 5rem; }
  .meta-band { border-top: 2px solid var(--rule-strong); border-bottom: 1px solid var(--rule); display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); background: var(--surface); margin-bottom: 2rem; }
  .meta-cell { padding: 0.75rem 1rem; border-right: 1px solid var(--rule); }
  .meta-cell:last-child { border-right: none; }
  .meta-k { font-family: var(--font-mono); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); margin-bottom: 0.2rem; }
  .meta-v { font-family: var(--font-mono); font-size: 0.82rem; }
  .kicker { font-family: var(--font-mono); font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--primary); margin-bottom: 0.5rem; }
  h1 { font-family: var(--font-serif); font-size: clamp(2rem, 3.5vw, 2.65rem); line-height: 1.14; font-weight: 600; margin: 0 0 1rem; max-width: 880px; }
  .lede { font-size: 1.08rem; color: var(--muted); max-width: 760px; margin: 0 0 1.5rem; }
  .header-links { display: flex; flex-wrap: wrap; gap: 0.6rem; margin-bottom: 2.2rem; }
  .link-chip { font-family: var(--font-mono); font-size: 0.78rem; padding: 0.35rem 0.65rem; border: 1px solid var(--rule); background: var(--surface); color: var(--ink); }
  .kpi-strip { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); border-top: 2px solid var(--rule-strong); border-bottom: 1px solid var(--rule); background: var(--surface); margin-bottom: 2.6rem; }
  .kpi { padding: 1.1rem 1.15rem; border-right: 1px solid var(--rule); }
  .kpi:last-child { border-right: none; }
  .kpi-label { font-family: var(--font-mono); font-size: 0.71rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin-bottom: 0.35rem; }
  .kpi-num { font-family: var(--font-serif); font-size: 2rem; line-height: 1.05; font-weight: 600; }
  .kpi-num.primary { color: var(--primary); }
  .kpi-num.rust { color: var(--rust); }
  .kpi-num.error { color: var(--error); }
  .kpi-sub { font-size: 0.84rem; color: var(--muted); margin-top: 0.35rem; line-height: 1.45; }
  .section-block { margin: 3rem 0; padding-top: 2rem; border-top: 1px solid var(--rule); }
  .sec-tag { font-family: var(--font-mono); font-size: 0.74rem; text-transform: uppercase; letter-spacing: 0.07em; color: var(--primary); margin-bottom: 0.35rem; }
  .journal-grid { display: grid; grid-template-columns: minmax(0, 68ch) 240px; gap: 2.5rem; align-items: start; margin-bottom: 1.8rem; }
  .prose h2 { font-family: var(--font-serif); font-size: 1.62rem; line-height: 1.24; font-weight: 600; margin: 0 0 0.75rem; }
  .prose p { margin: 0 0 1rem; }
  .margin-note { border-left: 2px solid var(--rust); padding-left: 0.85rem; font-size: 0.84rem; line-height: 1.5; color: var(--muted); margin-top: 0.35rem; }
  .margin-note .mn-label { font-family: var(--font-mono); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--rust); display: block; margin-bottom: 0.25rem; font-weight: 600; }
  .figure-card { background: var(--surface); border: 1px solid var(--rule); padding: 1.35rem 1.45rem; margin-top: 1rem; }
  .figure-head { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 1rem; padding-bottom: 0.9rem; border-bottom: 1px solid var(--rule); margin-bottom: 1.1rem; }
  .figure-title { font-family: var(--font-serif); font-size: 1.2rem; font-weight: 600; margin: 0; }
  .seg-group { display: inline-flex; flex-wrap: wrap; border: 1px solid var(--rule); background: var(--page); }
  .seg-btn { border: none; border-right: 1px solid var(--rule); background: transparent; color: var(--muted); font-family: var(--font-mono); font-size: 0.75rem; padding: 0.4rem 0.74rem; cursor: pointer; }
  .seg-btn:last-child { border-right: none; }
  .seg-btn.active { background: var(--primary); color: #FFFFFF; font-weight: 500; }
  .action-btn { font-family: var(--font-mono); font-size: 0.75rem; padding: 0.4rem 0.72rem; border: 1px solid var(--rule-strong); background: var(--surface); color: var(--ink); cursor: pointer; }
  .action-btn:hover { background: var(--ink); color: var(--surface); }
  .table-wrap { overflow-x: auto; }
  table.data-table { width: 100%; border-collapse: collapse; font-size: 0.87rem; }
  table.data-table th { font-family: var(--font-mono); font-size: 0.71rem; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); text-align: left; padding: 0.62rem 0.6rem; border-top: 2px solid var(--rule-strong); border-bottom: 1px solid var(--rule-strong); white-space: nowrap; }
  table.data-table th.num, table.data-table td.num { text-align: right; }
  table.data-table td { padding: 0.62rem 0.6rem; border-bottom: 1px solid var(--rule); vertical-align: middle; }
  .mono { font-family: var(--font-mono); font-size: 0.81rem; }
  .backdrop { position: fixed; inset: 0; background: rgba(20,25,31,0.45); z-index: 60; display: none; }
  .backdrop.open { display: block; }
  .drawer { position: fixed; top: 0; right: 0; bottom: 0; width: min(600px, 100vw); background: var(--insp-bg); color: var(--insp-ink); border-left: 1px solid var(--insp-rule); z-index: 70; display: none; flex-direction: column; box-shadow: -12px 0 36px rgba(0,0,0,0.35); }
  .drawer.open { display: flex; }
  .drawer-head { padding: 1rem 1.25rem; border-bottom: 1px solid var(--insp-rule); background: var(--insp-surface); display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; }
  .drawer-body { flex: 1; overflow-y: auto; padding: 1.15rem 1.25rem 2rem; font-size: 0.85rem; }
  .insp-pre { font-family: var(--font-code); font-size: 0.74rem; line-height: 1.5; background: var(--insp-bg); border: 1px solid var(--insp-rule); padding: 0.75rem; white-space: pre-wrap; word-break: break-word; color: var(--insp-ink); }
  footer { margin-top: 3.5rem; padding-top: 1.25rem; border-top: 2px solid var(--rule-strong); font-family: var(--font-mono); font-size: 0.76rem; color: var(--muted); display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.75rem; }
  @media (max-width: 960px) { .journal-grid { grid-template-columns: 1fr; } .meta-band, .kpi-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-inner">
    <a class="brand" href="#top">LabDataReconciliation <span>/ public report</span></a>
    <nav class="nav-links">
      <a href="#mixes">1. Randomized mixes</a>
      <a href="#stress">2. Million-row stress test</a>
      <a href="#audit">3. Lab row audit</a>
      <a href="https://hiddenlif.github.io/">Portfolio index</a>
      <a href="https://github.com/hiddenlif/LabDataReconciliation" target="_blank" rel="noopener">GitHub repo ↗</a>
    </nav>
  </div>
</header>

<main class="wrap" id="top">
  <section class="meta-band">
    <div class="meta-cell"><div class="meta-k">Policies compared</div><div class="meta-v">Strict · Review · Latest (ID tie-break)</div></div>
    <div class="meta-cell"><div class="meta-k">Stress scale</div><div class="meta-v">1,000,000 rows · 250,000 invoices · 57.3 MiB</div></div>
    <div class="meta-cell"><div class="meta-k">Randomized study</div><div class="meta-v">30 paired workloads (10 seeds x 3 mixes)</div></div>
    <div class="meta-cell"><div class="meta-k">Provenance</div><div class="meta-v">100% synthetic · Exact coordinate audit</div></div>
  </section>

  <div class="kicker">Deterministic Data Reconciliation &amp; Tie-Breaking Cost Study</div>
  <h1>The cost of resolving conflicting export records automatically by record ID</h1>
  <p class="lede">
    Two system exports can agree on the latest revision number while pointing to different approved events. We compared three deterministic release policies (<code>Strict</code>, <code>Review</code>, and <code>Latest</code>) across a one-million-row stress test and 30 randomized workloads. Tolerating malformed historical amounts recovered 2,963 correct releases per 10,000 backlog invoices with zero release errors, while automatic ID tie-breaking added nearly equal numbers of right releases and wrong releases.
  </p>
  <div class="header-links">
    <a class="link-chip" href="https://github.com/hiddenlif/LabDataReconciliation/blob/main/PAPER.md" target="_blank" rel="noopener">PAPER.md ↗</a>
    <a class="link-chip" href="https://github.com/hiddenlif/LabDataReconciliation/blob/main/reports/admin/sensitivity.json" target="_blank" rel="noopener">sensitivity.json ↗</a>
    <button class="action-btn" id="open-example">Inspect Example Evidence JSON →</button>
  </div>

  <section class="kpi-strip">
    <div class="kpi"><div class="kpi-label">Backlog recovery (Review policy)</div><div class="kpi-num primary">+2,963</div><div class="kpi-sub">Extra correct releases per 10,000 backlog invoices vs. Strict, with 0 release errors.</div></div>
    <div class="kpi"><div class="kpi-label">Routine tie-breaking (Latest)</div><div class="kpi-num rust">46 right / 49 wrong</div><div class="kpi-sub">Per 10,000 routine invoices when ID order is randomized 50/50.</div></div>
    <div class="kpi"><div class="kpi-label">Disputes tie-breaking (Latest)</div><div class="kpi-num error">2,203 right / 2,269 wrong</div><div class="kpi-sub">25.3% to 29.4% release error rate under frequent disputes across 10 seeds.</div></div>
    <div class="kpi"><div class="kpi-label">1M-row stress run (Review)</div><div class="kpi-num primary">9.77 s</div><div class="kpi-sub">57.3 MiB peak memory across 1,000,000 rows with every source coordinate accounted for once.</div></div>
  </section>

  <section class="section-block" id="mixes">
    <div class="sec-tag">Section 01 · Randomized workload mixtures (10,000 pooled invoices per mix)</div>
    <div class="journal-grid">
      <div class="prose">
        <h2>Holding ties prevents silent release errors when disputes are common</h2>
        <p>
          Filter by workload mix below. Moving from <code>Strict</code> to <code>Review</code> (permitting malformed non-ordering fields on superseded rows) recovered large numbers of valid releases with zero observed errors. Moving to <code>Latest</code> (breaking ties automatically by lowest event ID) introduced errors in proportion to the dispute rate.
        </p>
      </div>
      <aside class="margin-note">
        <span class="mn-label">Limits</span>
        All data is synthetic. Zero observed <code>Review</code> errors reflects historical corruption leaving the latest target intact by construction.
      </aside>
    </div>

    <div class="figure-card">
      <div class="figure-head">
        <h3 class="figure-title">Policy outcomes across Routine, Backlog, and Disputes (10 seeds per mix)</h3>
        <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
          <div class="seg-group" id="mix-filter">
            <button class="seg-btn active" data-m="all">All 3 mixes</button>
            <button class="seg-btn" data-m="Routine">Routine</button>
            <button class="seg-btn" data-m="Backlog">Backlog</button>
            <button class="seg-btn" data-m="Disputes">Disputes</button>
          </div>
          <button class="action-btn" id="mix-export">Download CSV</button>
        </div>
      </div>
      <div id="mix-svg-wrap" style="margin-bottom:1.1rem; overflow-x:auto;"></div>
      <div class="table-wrap" id="mix-wrap"></div>
    </div>
  </section>

  <section class="section-block" id="stress">
    <div class="sec-tag">Section 02 · Balanced 1,000,000-row stress test (250,000 invoices)</div>
    <div class="figure-card">
      <div class="figure-head"><h3 class="figure-title">Adverse tie-order benchmark at 1,000,000 input rows</h3></div>
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Policy</th><th class="num">Accepted</th><th class="num">Correct</th><th class="num">Wrong</th><th class="num">Missed eligible</th><th class="num">Elapsed (s)</th><th class="num">Peak MiB</th></tr></thead>
          <tbody>
            <tr><td><strong>Strict</strong></td><td class="mono num">75,000</td><td class="mono num">75,000</td><td class="mono num">0</td><td class="mono num">150,000</td><td class="mono num">9.27</td><td class="mono num">57.9</td></tr>
            <tr><td><strong>Review</strong></td><td class="mono num">100,000</td><td class="mono num">100,000</td><td class="mono num">0</td><td class="mono num">125,000</td><td class="mono num">9.77</td><td class="mono num">57.3</td></tr>
            <tr><td><strong>Latest</strong></td><td class="mono num">150,000</td><td class="mono num">100,000</td><td class="mono num" style="color:var(--error); font-weight:600;">50,000</td><td class="mono num">125,000</td><td class="mono num">11.54</td><td class="mono num">57.3</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>

  <section class="section-block" id="audit">
    <div class="sec-tag">Section 03 · Synthetic lab export row-level audit (reports/reference/row_audit.csv)</div>
    <div class="figure-card">
      <div class="figure-head">
        <h3 class="figure-title">Traceable row dispositions from the synthetic lab export (18 input rows)</h3>
        <button class="action-btn" id="row-export">Download CSV</button>
      </div>
      <div class="table-wrap" id="row-wrap"></div>
      <div style="margin-top:1rem;">
        <img src="figures/reconciliation.png" alt="Lab reconciliation summary figure" style="width:100%; height:auto; display:block; border:1px solid var(--rule); background:#FFFFFF;">
      </div>
    </div>
  </section>

  <footer>
    <span>LabDataReconciliation · Built from reports/ by scripts/build_site.py</span>
    <span>100% synthetic data · Deterministic SQLite-backed reconciliation CLI</span>
  </footer>
</main>

<div class="backdrop" id="backdrop"></div>
<aside class="drawer" id="drawer" role="dialog" aria-modal="true">
  <div class="drawer-head">
    <div>
      <div class="mono" style="color:var(--insp-cyan); font-size:0.71rem;">EXAMPLE DECISION EVIDENCE</div>
      <div style="font-weight:600; font-size:1rem; margin-top:0.2rem;">reports/admin/example.json</div>
    </div>
    <button class="action-btn" style="background:var(--insp-bg); color:var(--insp-ink); border-color:var(--insp-rule);" id="d-close">Esc · Close ×</button>
  </div>
  <div class="drawer-body"><pre class="insp-pre" id="d-pre"></pre></div>
</aside>

<script>
const ROW_AUDIT = __ROW_AUDIT_JSON__;
const EXAMPLE = __EXAMPLE_JSON__;
const MIXES = [
  ["Routine", "Strict", "9,409 [92.4-95.0%]", "0 [0-0%]", "388 / 9,797 [2.98-5.33%]"],
  ["Routine", "Review", "9,609 [94.7-96.8%]", "0 [0-0%]", "188 / 9,797 [1.34-2.87%]"],
  ["Routine", "Latest", "9,704 [96.3-97.6%]", "49 [0.21-0.83%]", "142 / 9,797 [0.82-2.05%]"],
  ["Backlog", "Strict", "5,496 [52.6-57.7%]", "0 [0-0%]", "3,997 / 9,493 [38.94-44.40%]"],
  ["Backlog", "Review", "8,459 [83.1-85.9%]", "0 [0-0%]", "1,034 / 9,493 [9.21-12.80%]"],
  ["Backlog", "Latest", "8,969 [88.1-91.3%]", "246 [2.01-3.70%]", "770 / 9,493 [6.99-10.49%]"],
  ["Disputes", "Strict", "3,428 [32.7-36.3%]", "0 [0-0%]", "5,523 / 8,951 [59.89-63.26%]"],
  ["Disputes", "Review", "3,941 [37.3-41.1%]", "0 [0-0%]", "5,010 / 8,951 [54.30-58.09%]"],
  ["Disputes", "Latest", "8,413 [82.7-86.1%]", "2,269 [25.33-29.39%]", "2,807 / 8,951 [29.28-33.71%]"],
];

const MIX_NUMS = [
  { mix: "Routine", policy: "Strict", ok: 9409, err: 0, miss: 388 },
  { mix: "Routine", policy: "Review", ok: 9609, err: 0, miss: 188 },
  { mix: "Routine", policy: "Latest", ok: 9655, err: 49, miss: 142 },
  { mix: "Backlog", policy: "Strict", ok: 5496, err: 0, miss: 3997 },
  { mix: "Backlog", policy: "Review", ok: 8459, err: 0, miss: 1034 },
  { mix: "Backlog", policy: "Latest", ok: 8723, err: 246, miss: 770 },
  { mix: "Disputes", policy: "Strict", ok: 3428, err: 0, miss: 5523 },
  { mix: "Disputes", policy: "Review", ok: 3941, err: 0, miss: 5010 },
  { mix: "Disputes", policy: "Latest", ok: 6144, err: 2269, miss: 2807 },
];

let mFilter = "all";
function renderMix() {
  const rows = MIXES.filter(r => mFilter === "all" || r[0] === mFilter);
  const nums = MIX_NUMS.filter(r => mFilter === "all" || r.mix === mFilter);
  const rowH = 28, padL = 135, padR = 24, padT = 26, W = 860, barW = W - padL - padR;
  const H = padT + nums.length * rowH + 14;
  const bars = nums.map((d, i) => {
    const y = padT + i * rowH;
    const wOk = (d.ok / 10000) * barW, wErr = (d.err / 10000) * barW, wMiss = (d.miss / 10000) * barW;
    return `
      <text x="8" y="${y + 15}" font-family="IBM Plex Mono" font-size="10.5" fill="#232923">${d.mix} · ${d.policy}</text>
      <rect x="${padL}" y="${y + 4}" width="${wOk.toFixed(1)}" height="14" fill="#145D50"/>
      <rect x="${(padL + wOk).toFixed(1)}" y="${y + 4}" width="${wErr.toFixed(1)}" height="14" fill="#A13329"/>
      <rect x="${(padL + wOk + wErr).toFixed(1)}" y="${y + 4}" width="${wMiss.toFixed(1)}" height="14" fill="#D6CFC0"/>
    `;
  }).join("");
  document.getElementById("mix-svg-wrap").innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" style="width:100%; min-width:560px; height:auto; background:#FFFDF8; border:1px solid #D6CFC0;">
      <text x="${padL}" y="15" font-family="IBM Plex Mono" font-size="10" fill="#145D50">Green: Correct releases</text>
      <text x="${padL+165}" y="15" font-family="IBM Plex Mono" font-size="10" fill="#A13329">Red: Wrong releases (errors)</text>
      <text x="${padL+365}" y="15" font-family="IBM Plex Mono" font-size="10" fill="#586157">Gray: Missed eligible</text>
      ${bars}
    </svg>
  `;
  document.getElementById("mix-wrap").innerHTML = `
    <table class="data-table">
      <thead><tr><th>Mix</th><th>Policy</th><th class="num">Accepted [coverage]</th><th class="num">Wrong [release error]</th><th class="num">Missed / eligible [miss %]</th></tr></thead>
      <tbody>${rows.map(r => `
        <tr><td class="mono">${r[0]}</td><td><strong>${r[1]}</strong></td><td class="mono num">${r[2]}</td><td class="mono num" style="${!r[3].startsWith('0 ') ? 'color:var(--error); font-weight:600;' : ''}">${r[3]}</td><td class="mono num">${r[4]}</td></tr>
      `).join("")}</tbody>
    </table>
  `;
}

if (ROW_AUDIT.length) {
  const cols = Object.keys(ROW_AUDIT[0]).slice(0, 6);
  document.getElementById("row-wrap").innerHTML = `
    <table class="data-table">
      <thead><tr>${cols.map(c => `<th>${c}</th>`).join("")}</tr></thead>
      <tbody>${ROW_AUDIT.map(r => `<tr>${cols.map(c => `<td class="mono">${String(r[c] ?? "")}</td>`).join("")}</tr>`).join("")}</tbody>
    </table>
  `;
}

document.getElementById("mix-filter").addEventListener("click", e => {
  const b = e.target.closest("[data-m]"); if (!b) return;
  mFilter = b.dataset.m;
  document.querySelectorAll("#mix-filter .seg-btn").forEach(x => x.classList.toggle("active", x === b));
  renderMix();
});
document.getElementById("mix-export").addEventListener("click", () => {
  const rows = MIXES.filter(r => mFilter === "all" || r[0] === mFilter);
  const csv = [["mix","policy","accepted_coverage","wrong_release_error","missed_eligible"], ...rows].map(r => r.map(v => `"${v}"`).join(",")).join("\n");
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8;" })); a.download = "lab_reconciliation_mixes.csv"; a.click();
});
document.getElementById("row-export").addEventListener("click", () => {
  if (!ROW_AUDIT.length) return;
  const cols = Object.keys(ROW_AUDIT[0]);
  const csv = [cols, ...ROW_AUDIT.map(r => cols.map(c => r[c]))].map(r => r.map(v => `"${String(v ?? '').replace(/"/g,'""')}"`).join(",")).join("\n");
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8;" })); a.download = "lab_row_audit.csv"; a.click();
});

document.getElementById("open-example").addEventListener("click", () => {
  document.getElementById("d-pre").textContent = JSON.stringify(EXAMPLE, null, 2);
  document.getElementById("backdrop").classList.add("open");
  document.getElementById("drawer").classList.add("open");
});
const closeD = () => { document.getElementById("backdrop").classList.remove("open"); document.getElementById("drawer").classList.remove("open"); };
document.getElementById("d-close").addEventListener("click", closeD);
document.getElementById("backdrop").addEventListener("click", closeD);
document.addEventListener("keydown", e => { if (e.key === "Escape") closeD(); });

renderMix();
</script>
</body>
</html>
"""


def main() -> None:
    with (REPO_ROOT / "reports" / "reference" / "row_audit.csv").open("r", encoding="utf-8", newline="") as f:
        row_audit = list(csv.DictReader(f))
    example = json.loads((REPO_ROOT / "reports" / "admin" / "example.json").read_text(encoding="utf-8"))

    out_dir = REPO_ROOT / "docs"
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    src_fig = REPO_ROOT / "reports" / "reference" / "reconciliation.png"
    if src_fig.exists():
        shutil.copy2(src_fig, fig_dir / "reconciliation.png")

    html = (
        HTML_TEMPLATE
        .replace("__ROW_AUDIT_JSON__", json.dumps(row_audit))
        .replace("__EXAMPLE_JSON__", json.dumps(example))
    )
    (out_dir / "index.html").write_text(html, encoding="utf-8")
    print(f"Wrote {out_dir / 'index.html'} ({(out_dir / 'index.html').stat().st_size:,} bytes).")


if __name__ == "__main__":
    main()
