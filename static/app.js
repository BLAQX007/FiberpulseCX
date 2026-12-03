const LED_OPTIONS = [
  ["off", "Off"],
  ["green_solid", "Solid green"],
  ["green_blink", "Blinking green"],
  ["red_solid", "Solid red"],
  ["red_blink", "Blinking red"],
  ["unknown", "Can't tell"],
];
const LIGHTS = ["power", "pon", "los", "lan"];

const $ = (id) => document.getElementById(id);

let lastDiagnosis = null;
let replies = null;
let activeTab = "phone";

async function post(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    let message = `Request failed (${res.status})`;
    if (Array.isArray(err.detail)) {
      message = err.detail.map((d) => d.msg).join("; ");
    } else if (typeof err.detail === "string") {
      message = err.detail;
    }
    throw new Error(message);
  }
  return res.json();
}

function showError(message) {
  const el = $("error");
  el.textContent = message;
  el.hidden = false;
}

function hideError() {
  $("error").hidden = true;
}

function readCase() {
  const payload = {};
  for (const light of LIGHTS) {
    payload[light] = $(`led-${light}`).value;
  }
  payload.affected_customers = parseInt($("affected").value || "1", 10);
  payload.isp = $("isp").value;
  payload.mood = document.querySelector("input[name=mood]:checked").value;
  payload.customer_name = $("customer-name").value.trim();
  payload.suburb = $("suburb").value.trim();
  payload.ont_serial = $("ont-serial").value.trim();
  payload.ticket_ref = $("ticket-ref").value.trim();
  payload.agent_name = $("agent-name").value.trim();
  payload.checks_done = [...document.querySelectorAll("#checks input[type=checkbox]:checked")]
    .map((box) => box.dataset.id);
  return payload;
}

function populateSelects(settings) {
  for (const light of LIGHTS) {
    const select = $(`led-${light}`);
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = "Choose...";
    select.appendChild(placeholder);
    for (const [value, label] of LED_OPTIONS) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      select.appendChild(option);
    }
  }

  const ispSelect = $("isp");
  for (const isp of settings.isps) {
    const option = document.createElement("option");
    option.value = isp.id;
    option.textContent = isp.name;
    ispSelect.appendChild(option);
  }
}

function renderDiagnosis(diag) {
  const badge = $("sev-badge");
  badge.textContent = diag.severity;
  badge.className = `sev sev-${diag.severity}`;
  $("fault").textContent = diag.fault;
  $("owner").textContent = diag.owner_label;
  $("summary").textContent = diag.summary;
  $("sla").textContent = `${diag.sla.label} (target: ${diag.sla.target})`;
}

function renderChecks(checks) {
  const list = $("checks");
  list.innerHTML = "";
  for (const check of checks) {
    const li = document.createElement("li");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.dataset.id = check.id;
    box.addEventListener("change", () => {
      li.classList.toggle("done", box.checked);
      refreshNote();
    });
    const text = document.createElement("span");
    text.textContent = check.text;
    li.appendChild(box);
    li.appendChild(text);
    list.appendChild(li);
  }
}

function renderReply(channel) {
  const current = replies[channel];
  const isEmail = channel === "email";
  $("subject-row").hidden = !isEmail;
  $("reply-subject").value = isEmail ? current.subject : "";
  $("reply-body").value = current.body;
}

async function refreshNote() {
  if (!lastDiagnosis) return;
  try {
    const res = await post("/api/note", readCase());
    $("note").value = res.note;
  } catch (err) {
    showError(err.message);
  }
}

function markStale() {
  if (lastDiagnosis) $("stale-banner").hidden = false;
}

async function diagnose() {
  hideError();
  const payload = readCase();
  const missing = LIGHTS.filter((light) => !payload[light]);
  if (missing.length) {
    showError(`Choose a reading for: ${missing.map((l) => l.toUpperCase()).join(", ")}.`);
    return;
  }

  $("diagnose-btn").disabled = true;
  try {
    const res = await post("/api/analyse", { ...payload, checks_done: [] });
    lastDiagnosis = res.diagnosis;
    replies = res.replies;

    renderDiagnosis(res.diagnosis);
    renderChecks(res.diagnosis.checks);
    renderReply(activeTab);
    $("results").hidden = false;
    $("stale-banner").hidden = true;
    await refreshNote();
  } catch (err) {
    showError(err.message);
  } finally {
    $("diagnose-btn").disabled = false;
  }
}

function setTab(channel) {
  activeTab = channel;
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === channel);
  });
  if (replies) renderReply(channel);
}

async function copyText(text, button) {
  const original = button.textContent;
  try {
    await navigator.clipboard.writeText(text);
    button.textContent = "Copied";
  } catch (err) {
    button.textContent = "Copy failed - select and copy";
  }
  setTimeout(() => (button.textContent = original), 1500);
}

async function init() {
  const res = await fetch("/api/config");
  const config = await res.json();
  populateSelects(config.settings);

  $("diagnose-btn").addEventListener("click", diagnose);

  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => setTab(btn.dataset.tab));
  });

  $("copy-reply").addEventListener("click", (e) => {
    const text = activeTab === "email"
      ? `Subject: ${$("reply-subject").value}\n\n${$("reply-body").value}`
      : $("reply-body").value;
    copyText(text, e.target);
  });

  $("copy-note").addEventListener("click", (e) => copyText($("note").value, e.target));

  // Changing inputs makes the current diagnosis out of date; the note refreshes on checklist changes.
  document.querySelectorAll("#case-card select, #case-card input").forEach((el) => {
    el.addEventListener("change", markStale);
  });
}

init().catch((err) => showError(`Could not load settings: ${err.message}`));
