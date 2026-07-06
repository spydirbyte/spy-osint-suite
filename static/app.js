// ---------------------------------------------------------------------------
// SPY-OSINT-SUITE dashboard client logic
// ---------------------------------------------------------------------------

let activeCaseId = null;
let cases = [];

document.addEventListener("DOMContentLoaded", () => {
  bindModuleNav();
  bindCaseControls();
  bindModuleActions();
  loadCases();
  initWaterfall();
});

function initWaterfall() {
  const strip = document.getElementById("waterfall");
  if (!strip) return;
  const barCount = 60;
  for (let i = 0; i < barCount; i++) {
    const bar = document.createElement("div");
    bar.className = "bar";
    // randomized duration/delay per bar so the strip feels like a live,
    // organic signal rather than a mechanically repeating loop
    const duration = (2.2 + Math.random() * 2.4).toFixed(2);
    const delay = (Math.random() * -4).toFixed(2);
    bar.style.animationDuration = `${duration}s`;
    bar.style.animationDelay = `${delay}s`;
    strip.appendChild(bar);
  }
}

// ---------------------------------------------------------------------------
// Module tab switching
// ---------------------------------------------------------------------------
function bindModuleNav() {
  document.querySelectorAll(".module-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mod = btn.dataset.module;
      document.querySelectorAll(".module-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      document.querySelectorAll(".module-panel").forEach((p) => (p.style.display = "none"));
      document.querySelector(`.module-panel[data-panel="${mod}"]`).style.display = "block";
      document.getElementById("module-title").textContent = btn.textContent;
      if (mod === "report") renderReportPreview();
    });
  });
}

// ---------------------------------------------------------------------------
// Case management
// ---------------------------------------------------------------------------
function bindCaseControls() {
  document.getElementById("btn-new-case").addEventListener("click", () => {
    const form = document.getElementById("new-case-form");
    form.style.display = form.style.display === "none" ? "flex" : "none";
  });

  document.getElementById("btn-confirm-new-case").addEventListener("click", createCase);

  document.getElementById("btn-delete-case").addEventListener("click", deleteActiveCase);

  document.getElementById("case-select").addEventListener("change", (e) => {
    activeCaseId = e.target.value ? parseInt(e.target.value, 10) : null;
    updateActiveCaseLabel();
    loadLedger();
  });
}

async function loadCases() {
  const res = await fetch("/api/cases");
  cases = await res.json();
  const select = document.getElementById("case-select");
  select.innerHTML = cases.length
    ? cases.map((c) => `<option value="${c.id}">#${c.id} — ${escapeHtml(c.label)}</option>`).join("")
    : `<option value="">No cases yet — create one</option>`;
  if (cases.length && !activeCaseId) {
    activeCaseId = cases[0].id;
    select.value = activeCaseId;
  }
  updateActiveCaseLabel();
  loadLedger();
}

async function createCase() {
  const label = document.getElementById("new-case-label").value.trim();
  const notes = document.getElementById("new-case-notes").value.trim();
  if (!label) return;

  const res = await fetch("/api/cases", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ label, notes }),
  });
  const data = await res.json();
  if (data.ok) {
    activeCaseId = data.case.id;
    document.getElementById("new-case-label").value = "";
    document.getElementById("new-case-notes").value = "";
    document.getElementById("new-case-form").style.display = "none";
    await loadCases();
    document.getElementById("case-select").value = activeCaseId;
    updateActiveCaseLabel();
  }
}

async function deleteActiveCase() {
  if (!activeCaseId) return;
  await fetch(`/api/cases/${activeCaseId}`, { method: "DELETE" });
  activeCaseId = null;
  await loadCases();
}

function updateActiveCaseLabel() {
  const label = document.getElementById("active-case-label");
  const active = cases.find((c) => c.id === activeCaseId);
  label.textContent = active ? `CASE №${active.id} — ${active.label.toUpperCase()}` : "NO CASE OPEN";
}

function setStatus(ok, text) {
  document.getElementById("status-dot").className = "dot " + (ok ? "dot-on" : "dot-off");
  document.getElementById("status-text").textContent = text;
}

function slamStamp(word) {
  const stamp = document.getElementById("stamp");
  stamp.textContent = word || "ACQUIRED";
  stamp.classList.remove("fadeout", "slam");
  void stamp.offsetWidth;
  stamp.classList.add("slam");
  clearTimeout(window.__stampTimer);
  window.__stampTimer = setTimeout(() => stamp.classList.add("fadeout"), 1200);
}

// ---------------------------------------------------------------------------
// Case ledger
// ---------------------------------------------------------------------------
async function loadLedger() {
  const ledger = document.getElementById("ledger");
  if (!activeCaseId) {
    ledger.innerHTML = `<div class="ticker-empty">Open or select a case to start logging findings.</div>`;
    return;
  }
  const res = await fetch(`/api/cases/${activeCaseId}/findings`);
  const findings = await res.json();
  if (!findings.length) {
    ledger.innerHTML = `<div class="ticker-empty">No findings logged yet. Run a module to get started.</div>`;
    return;
  }
  ledger.innerHTML = findings
    .map((f) => {
      const when = (f.created_at || "").slice(11, 19);
      return `<div class="ticker-item"><span style="color:var(--ink-dim)">${when}Z &rsaquo;</span> <span class="mod">${f.module}</span> &mdash; <span class="subj">${escapeHtml(f.subject)}</span></div>`;
    })
    .join("");
}

// ---------------------------------------------------------------------------
// Module actions
// ---------------------------------------------------------------------------
function bindModuleActions() {
  document.getElementById("btn-run-username").addEventListener("click", runUsername);
  document.getElementById("btn-run-email").addEventListener("click", runEmail);
  document.getElementById("btn-run-domain").addEventListener("click", runDomain);
  document.getElementById("btn-run-file").addEventListener("click", runFile);
  document.getElementById("btn-run-phone").addEventListener("click", runPhone);
  document.getElementById("btn-run-dorks").addEventListener("click", runDorks);
  document.getElementById("btn-run-batch").addEventListener("click", runBatch);
  document.getElementById("btn-export-md").addEventListener("click", () => exportReport("md"));
  document.getElementById("btn-export-pdf").addEventListener("click", () => exportReport("pdf"));
}

async function postJSON(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return res.json();
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str == null ? "" : String(str);
  return div.innerHTML;
}

function kvRows(obj, skipKeys = []) {
  return Object.entries(obj)
    .filter(([k, v]) => !skipKeys.includes(k) && v !== null && v !== undefined && v !== "" && !Array.isArray(v) && typeof v !== "object")
    .map(([k, v]) => `<div class="kv-row"><span class="kv-key">${escapeHtml(k)}</span><span class="kv-val">${escapeHtml(v)}</span></div>`)
    .join("");
}

// ---- USERNAME ----
async function runUsername() {
  const username = document.getElementById("input-username").value.trim();
  if (!username) return;
  setStatus(false, "SEARCHING...");
  const btn = document.getElementById("btn-run-username");
  btn.disabled = true;
  try {
    const data = await postJSON("/api/run/username", { username, case_id: activeCaseId });
    const container = document.getElementById("results-username");
    if (!data.ok) {
      container.innerHTML = `<div class="warn-line">${escapeHtml(data.error)}</div>`;
      setStatus(false, "SEARCH FAILED");
      return;
    }
    const { automated, manual } = data.result;
    const autoRows = automated
      .map((r) => `<div class="site-row"><a href="${r.url}" target="_blank" rel="noopener">${escapeHtml(r.site)}</a><span class="status-pill status-${r.status}">${r.status.replace("_", " ")}</span></div>`)
      .join("");
    const manualRows = manual
      .map((r) => `<div class="site-row"><a href="${r.url}" target="_blank" rel="noopener">${escapeHtml(r.site)}</a><span class="status-pill status-unknown">check manually</span></div>`)
      .join("");
    container.innerHTML = `
      <div class="result-block">
        <div class="result-block-head">AUTOMATED CHECKS</div>
        <div class="result-block-body">${autoRows}</div>
      </div>
      <div class="result-block">
        <div class="result-block-head">MANUAL VERIFICATION REQUIRED</div>
        <div class="result-block-body">
          <div class="manual-note">These platforms block/JS-render unauthenticated checks — links open the profile directly for you to confirm by eye.</div>
          ${manualRows}
        </div>
      </div>
    `;
    setStatus(true, "SEARCH COMPLETE");
    slamStamp("ACQUIRED");
    loadLedger();
  } catch (e) {
    setStatus(false, "NETWORK ERROR");
  } finally {
    btn.disabled = false;
  }
}

// ---- EMAIL ----
async function runEmail() {
  const email = document.getElementById("input-email").value.trim();
  if (!email) return;
  const hibpKey = document.getElementById("hibp-key").value.trim();
  setStatus(false, "CHECKING...");
  const btn = document.getElementById("btn-run-email");
  btn.disabled = true;
  try {
    const data = await postJSON("/api/run/email", { email, hibp_api_key: hibpKey, case_id: activeCaseId });
    const container = document.getElementById("results-email");
    if (!data.ok) {
      container.innerHTML = `<div class="warn-line">${escapeHtml(data.error)}</div>`;
      setStatus(false, "CHECK FAILED");
      return;
    }
    const r = data.result;
    let breachHtml = "";
    if (r.hibp.ok && r.hibp.breached) {
      breachHtml = r.hibp.breaches
        .map((b) => `<div class="kv-row"><span class="kv-key">${escapeHtml(b.name)}</span><span class="kv-val">${escapeHtml(b.breach_date)}</span></div>`)
        .join("");
    } else if (r.hibp.ok && !r.hibp.breached) {
      breachHtml = `<div class="kv-row"><span class="kv-key">Breaches</span><span class="kv-val" style="color:var(--good)">None found</span></div>`;
    } else {
      breachHtml = `<div class="manual-note">${escapeHtml(r.hibp.error)}</div>`;
    }
    container.innerHTML = `
      <div class="result-block">
        <div class="result-block-head">EMAIL SUMMARY</div>
        <div class="result-block-body">
          <div class="kv-row"><span class="kv-key">Domain</span><span class="kv-val">${escapeHtml(r.domain)}</span></div>
          <div class="kv-row"><span class="kv-key">Disposable domain</span><span class="kv-val">${r.disposable_domain ? "YES ⚠" : "No"}</span></div>
          <div class="kv-row"><span class="kv-key">Has MX records</span><span class="kv-val">${r.mx.ok ? (r.mx.has_mx ? "Yes" : "No") : "Unknown"}</span></div>
          <div class="kv-row"><span class="kv-key">Gravatar profile</span><span class="kv-val">${r.gravatar.ok && r.gravatar.has_gravatar ? `<a href="${r.gravatar.profile_url}" target="_blank" style="color:var(--brass)">Found</a>` : "None"}</span></div>
        </div>
      </div>
      <div class="result-block">
        <div class="result-block-head">BREACH EXPOSURE (HIBP)</div>
        <div class="result-block-body">${breachHtml}</div>
      </div>
    `;
    setStatus(true, "CHECK COMPLETE");
    slamStamp("ACQUIRED");
    loadLedger();
  } catch (e) {
    setStatus(false, "NETWORK ERROR");
  } finally {
    btn.disabled = false;
  }
}

// ---- DOMAIN ----
async function runDomain() {
  const domain = document.getElementById("input-domain").value.trim();
  if (!domain) return;
  const shodanKey = document.getElementById("shodan-key").value.trim();
  setStatus(false, "RUNNING RECON...");
  const btn = document.getElementById("btn-run-domain");
  btn.disabled = true;
  try {
    const data = await postJSON("/api/run/domain", { domain, shodan_api_key: shodanKey, case_id: activeCaseId });
    const container = document.getElementById("results-domain");
    if (!data.ok) {
      container.innerHTML = `<div class="warn-line">${escapeHtml(data.error)}</div>`;
      setStatus(false, "RECON FAILED");
      return;
    }
    const r = data.result;
    const whoisHtml = r.whois.ok
      ? kvRows(r.whois, ["ok", "nameservers", "status"]) +
        (r.whois.nameservers?.length ? `<div class="kv-row"><span class="kv-key">Nameservers</span><span class="kv-val">${r.whois.nameservers.join(", ")}</span></div>` : "")
      : `<div class="manual-note">${escapeHtml(r.whois.error)}</div>`;

    let dnsHtml = "";
    if (r.dns.ok) {
      for (const [rtype, values] of Object.entries(r.dns.records)) {
        if (values.length) {
          dnsHtml += `<div class="kv-row"><span class="kv-key">${rtype}</span><span class="kv-val">${values.map(escapeHtml).join("<br>")}</span></div>`;
        }
      }
      if (!dnsHtml) dnsHtml = `<div class="manual-note">No DNS records resolved.</div>`;
    } else {
      dnsHtml = `<div class="manual-note">${escapeHtml(r.dns.error)}</div>`;
    }

    const subHtml = r.subdomains.ok
      ? (r.subdomains.subdomains.length
          ? `<div class="manual-note">${r.subdomains.total_found} found via certificate transparency logs (showing up to 200)</div>` +
            r.subdomains.subdomains.map((s) => `<div class="kv-row"><span class="kv-val" style="text-align:left;">${escapeHtml(s)}</span></div>`).join("")
          : `<div class="manual-note">No subdomains found in certificate transparency logs.</div>`)
      : `<div class="manual-note">${escapeHtml(r.subdomains.error)}</div>`;

    const geoHtml = r.geolocation.ok
      ? kvRows(r.geolocation)
      : `<div class="manual-note">${escapeHtml(r.geolocation.error)}</div>`;

    const shodanHtml = r.shodan
      ? (r.shodan.ok ? kvRows(r.shodan, ["ok", "ports", "vulns", "hostnames"]) +
          (r.shodan.ports?.length ? `<div class="kv-row"><span class="kv-key">Open ports</span><span class="kv-val">${r.shodan.ports.join(", ")}</span></div>` : "") +
          (r.shodan.vulns?.length ? `<div class="kv-row"><span class="kv-key">CVEs</span><span class="kv-val" style="color:var(--stamp-red)">${r.shodan.vulns.join(", ")}</span></div>` : "")
        : `<div class="manual-note">${escapeHtml(r.shodan.error)}</div>`)
      : `<div class="manual-note">No Shodan API key provided — skipping host lookup.</div>`;

    container.innerHTML = `
      <div class="result-block"><div class="result-block-head">WHOIS / RDAP</div><div class="result-block-body">${whoisHtml}</div></div>
      <div class="result-block"><div class="result-block-head">DNS RECORDS</div><div class="result-block-body">${dnsHtml}</div></div>
      <div class="result-block"><div class="result-block-head">SUBDOMAINS (CERT TRANSPARENCY)</div><div class="result-block-body">${subHtml}</div></div>
      <div class="result-block"><div class="result-block-head">GEOLOCATION</div><div class="result-block-body">${geoHtml}</div></div>
      <div class="result-block"><div class="result-block-head">SHODAN HOST DATA</div><div class="result-block-body">${shodanHtml}</div></div>
    `;
    setStatus(true, "RECON COMPLETE");
    slamStamp("ACQUIRED");
    loadLedger();
  } catch (e) {
    setStatus(false, "NETWORK ERROR");
  } finally {
    btn.disabled = false;
  }
}

// ---- FILE ----
async function runFile() {
  const input = document.getElementById("input-file");
  if (!input.files.length) return;
  setStatus(false, "EXTRACTING...");
  const btn = document.getElementById("btn-run-file");
  btn.disabled = true;
  try {
    const formData = new FormData();
    formData.append("file", input.files[0]);
    if (activeCaseId) formData.append("case_id", activeCaseId);

    const res = await fetch("/api/run/file", { method: "POST", body: formData });
    const data = await res.json();
    const container = document.getElementById("results-file");
    if (!data.ok) {
      container.innerHTML = `<div class="warn-line">${escapeHtml(data.error)}</div>`;
      setStatus(false, "EXTRACTION FAILED");
      return;
    }
    const r = data.result;
    let body = "";
    if (!r.ok) {
      body = `<div class="warn-line">${escapeHtml(r.error)}</div>`;
    } else {
      body += kvRows(r, ["ok", "exif", "hashes", "metadata", "warnings", "gps"]);
      if (r.hashes) {
        for (const [k, v] of Object.entries(r.hashes)) {
          body += `<div class="kv-row"><span class="kv-key">${k}</span><span class="kv-val" style="font-size:10px;">${v}</span></div>`;
        }
      }
      if (r.gps) {
        body += `<div class="kv-row"><span class="kv-key">GPS coordinates</span><span class="kv-val" style="color:var(--stamp-red)">${r.gps.lat.toFixed(6)}, ${r.gps.lon.toFixed(6)}</span></div>`;
        body += `<div class="kv-row"><span class="kv-key">Map link</span><span class="kv-val"><a href="https://www.openstreetmap.org/?mlat=${r.gps.lat}&mlon=${r.gps.lon}&zoom=15" target="_blank" style="color:var(--brass)">View on map</a></span></div>`;
      }
      if (r.exif && Object.keys(r.exif).length) {
        for (const [k, v] of Object.entries(r.exif)) {
          body += `<div class="kv-row"><span class="kv-key">${escapeHtml(k)}</span><span class="kv-val">${escapeHtml(v)}</span></div>`;
        }
      }
      if (r.metadata && Object.keys(r.metadata).length) {
        for (const [k, v] of Object.entries(r.metadata)) {
          body += `<div class="kv-row"><span class="kv-key">${escapeHtml(k)}</span><span class="kv-val">${escapeHtml(v)}</span></div>`;
        }
      }
      if (r.warnings && r.warnings.length) {
        body += r.warnings.map((w) => `<div class="manual-note">${escapeHtml(w)}</div>`).join("");
      }
    }
    container.innerHTML = `<div class="result-block"><div class="result-block-head">${escapeHtml(r.filename || "FILE")}</div><div class="result-block-body">${body}</div></div>`;
    setStatus(true, "EXTRACTION COMPLETE");
    slamStamp("ACQUIRED");
    loadLedger();
  } catch (e) {
    setStatus(false, "NETWORK ERROR");
  } finally {
    btn.disabled = false;
  }
}

// ---- PHONE ----
async function runPhone() {
  const phone = document.getElementById("input-phone").value.trim();
  if (!phone) return;
  const region = document.getElementById("input-phone-region").value.trim().toUpperCase() || "US";
  setStatus(false, "ANALYZING...");
  const btn = document.getElementById("btn-run-phone");
  btn.disabled = true;
  try {
    const data = await postJSON("/api/run/phone", { phone, region, case_id: activeCaseId });
    const container = document.getElementById("results-phone");
    if (!data.ok || !data.result.ok) {
      container.innerHTML = `<div class="warn-line">${escapeHtml((data.result && data.result.error) || data.error)}</div>`;
      setStatus(false, "ANALYSIS FAILED");
      return;
    }
    const r = data.result;
    container.innerHTML = `
      <div class="result-block">
        <div class="result-block-head">PHONE METADATA</div>
        <div class="result-block-body">
          ${kvRows(r, ["ok", "timezones"])}
          ${r.timezones.length ? `<div class="kv-row"><span class="kv-key">timezones</span><span class="kv-val">${r.timezones.join(", ")}</span></div>` : ""}
        </div>
      </div>
      <div class="manual-note">This is public numbering-plan metadata only — carrier/region/line-type, never an identity lookup.</div>
    `;
    setStatus(true, "ANALYSIS COMPLETE");
    slamStamp("ACQUIRED");
    loadLedger();
  } catch (e) {
    setStatus(false, "NETWORK ERROR");
  } finally {
    btn.disabled = false;
  }
}

// ---- DORKS ----
async function runDorks() {
  const subjectType = document.getElementById("input-dork-type").value;
  const value = document.getElementById("input-dork-value").value.trim();
  if (!value) return;
  setStatus(false, "BUILDING...");
  const btn = document.getElementById("btn-run-dorks");
  btn.disabled = true;
  try {
    const data = await postJSON("/api/run/dorks", { subject_type: subjectType, value, case_id: activeCaseId });
    const container = document.getElementById("results-dorks");
    if (!data.ok) {
      container.innerHTML = `<div class="warn-line">${escapeHtml(data.error)}</div>`;
      setStatus(false, "BUILD FAILED");
      return;
    }
    const rows = data.result
      .map(
        (d) => `<div class="dork-row">
          <div class="dork-engine">${escapeHtml(d.engine)}</div>
          ${d.query ? `<div class="dork-query">${escapeHtml(d.query)}</div>` : ""}
          <a class="dork-link" href="${d.url}" target="_blank" rel="noopener">Open &rsaquo;</a>
        </div>`
      )
      .join("");
    container.innerHTML = `<div class="result-block"><div class="result-block-head">SEARCH DIRECTIVES</div><div class="result-block-body">${rows}</div></div>`;
    setStatus(true, "DIRECTIVES READY");
    slamStamp("ACQUIRED");
    loadLedger();
  } catch (e) {
    setStatus(false, "NETWORK ERROR");
  } finally {
    btn.disabled = false;
  }
}

// ---- BATCH ----
async function runBatch() {
  const module = document.getElementById("input-batch-module").value;
  const raw = document.getElementById("input-batch-subjects").value;
  const subjects = raw.split("\n").map((s) => s.trim()).filter(Boolean);
  if (!subjects.length) return;
  if (subjects.length > 25) {
    document.getElementById("results-batch").innerHTML = `<div class="warn-line">Max 25 subjects per batch — trimming to the first 25.</div>`;
  }
  const shodanKey = document.getElementById("shodan-key").value.trim();
  const hibpKey = document.getElementById("hibp-key").value.trim();
  setStatus(false, `RUNNING BATCH (${subjects.length})...`);
  const btn = document.getElementById("btn-run-batch");
  btn.disabled = true;
  try {
    const data = await postJSON("/api/run/batch", {
      module, subjects, case_id: activeCaseId,
      shodan_api_key: shodanKey, hibp_api_key: hibpKey, region: "US",
    });
    const container = document.getElementById("results-batch");
    if (!data.ok) {
      container.innerHTML = `<div class="warn-line">${escapeHtml(data.error)}</div>`;
      setStatus(false, "BATCH FAILED");
      return;
    }
    const rows = data.rows
      .map(
        (r) => `<div class="batch-row">
          <span class="batch-subject">${escapeHtml(r.subject)}</span>
          <span class="batch-summary ${r.ok ? "" : "batch-fail"}">${escapeHtml(r.summary)}</span>
        </div>`
      )
      .join("");
    container.innerHTML = `<div class="result-block"><div class="result-block-head">${data.count} SUBJECTS PROCESSED</div><div class="result-block-body">${rows}</div></div>`;
    setStatus(true, "BATCH COMPLETE");
    slamStamp("ACQUIRED");
    loadLedger();
  } catch (e) {
    setStatus(false, "NETWORK ERROR");
  } finally {
    btn.disabled = false;
  }
}

// ---- REPORT ----
async function renderReportPreview() {
  const container = document.getElementById("results-report");
  if (!activeCaseId) {
    container.innerHTML = `<div class="manual-note">Open a case first.</div>`;
    return;
  }
  const res = await fetch(`/api/cases/${activeCaseId}/findings`);
  const findings = await res.json();
  if (!findings.length) {
    container.innerHTML = `<div class="manual-note">No findings logged to this case yet.</div>`;
    return;
  }
  container.innerHTML = findings
    .map((f) => `<div class="kv-row"><span class="kv-key">${escapeHtml(f.module)}</span><span class="kv-val">${escapeHtml(f.subject)}</span></div>`)
    .join("");
}

function exportReport(fmt) {
  if (!activeCaseId) {
    setStatus(false, "OPEN A CASE FIRST");
    return;
  }
  window.location = `/api/cases/${activeCaseId}/report/${fmt}`;
}
