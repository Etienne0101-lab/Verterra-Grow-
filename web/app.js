/* Verterra dashboard — dependency-free, static.
   Telemetry is SIMULATED in-browser (digital twin) until a backend/gateway
   is configured. Set API_BASE to your backend URL to use live data. */
"use strict";

const API_BASE = ""; // e.g. "http://localhost:8000" — leave empty for in-browser simulation

const VARIANTS = {
  home: { name: "Verterra Home", desc: "1–4 stackable grow towers for apartments and homes. 0.5–2 m\u00b2 grow area, 24–96 plants, ~150–400 W. Whisper-quiet, app-controlled, apartment-safe.",
    zones: 1, plants: "24–96", power: "150–400 W", water: "Closed-loop, ~80% recapture (target)" },
  farm: { name: "Verterra Farm", desc: "20-ft container / small warehouse. 40–120 m\u00b2 grow area, 2,000–8,000 plants, NFT + aeroponic racks, robotic scout, ~8–25 kW.",
    zones: 4, plants: "2,000–8,000", power: "8–25 kW", water: "Central nutrient plant, ~85% recapture (target)" },
  plant: { name: "Verterra Plant", desc: "Multi-zone industrial hall. 1,000+ m\u00b2, 50,000+ plants, multi-cell orchestration, central nutrient plant, CO\u2082 + heat recovery, ~150–500 kW, ERP/traceability integration.",
    zones: 12, plants: "50,000+", power: "150–500 kW", water: "Industrial recapture + condensate recovery (target)" }
};

const RECIPES = [
  { slug:"butterhead-lettuce", crop:"Butterhead Lettuce", type:"leafy", dli:14, photo:16, tempDay:22, tempNight:18, rh:65, vpd:0.9, ec:1.4, ph:6.0, days:35, weight:180 },
  { slug:"basil", crop:"Basil", type:"herb", dli:16, photo:16, tempDay:25, tempNight:21, rh:65, vpd:1.0, ec:1.8, ph:6.0, days:28, weight:60 },
  { slug:"kale", crop:"Kale", type:"leafy", dli:15, photo:16, tempDay:21, tempNight:17, rh:65, vpd:0.9, ec:1.8, ph:6.0, days:40, weight:220 },
  { slug:"spinach", crop:"Spinach", type:"leafy", dli:13, photo:14, tempDay:20, tempNight:16, rh:65, vpd:0.9, ec:1.6, ph:6.2, days:30, weight:120 },
  { slug:"tomato", crop:"Tomato", type:"fruiting", dli:22, photo:16, tempDay:24, tempNight:19, rh:65, vpd:1.0, ec:2.4, ph:5.8, days:75, weight:2500 },
  { slug:"cucumber", crop:"Cucumber", type:"fruiting", dli:20, photo:16, tempDay:25, tempNight:20, rh:70, vpd:0.9, ec:2.0, ph:5.8, days:55, weight:1800 },
  { slug:"sweet-pepper", crop:"Sweet Pepper", type:"fruiting", dli:20, photo:16, tempDay:24, tempNight:19, rh:65, vpd:1.0, ec:2.2, ph:6.0, days:80, weight:1200 },
  { slug:"strawberry", crop:"Strawberry", type:"fruiting", dli:18, photo:16, tempDay:22, tempNight:17, rh:65, vpd:0.9, ec:1.6, ph:6.0, days:70, weight:350 },
  { slug:"cilantro", crop:"Cilantro", type:"herb", dli:13, photo:14, tempDay:21, tempNight:17, rh:65, vpd:0.9, ec:1.4, ph:6.0, days:28, weight:45 },
  { slug:"mint", crop:"Mint", type:"herb", dli:14, photo:16, tempDay:22, tempNight:18, rh:65, vpd:0.9, ec:1.6, ph:6.2, days:35, weight:90 },
  { slug:"arugula", crop:"Arugula", type:"leafy", dli:12, photo:14, tempDay:20, tempNight:16, rh:65, vpd:0.9, ec:1.4, ph:6.0, days:25, weight:80 },
  { slug:"swiss-chard", crop:"Swiss Chard", type:"leafy", dli:14, photo:16, tempDay:21, tempNight:17, rh:65, vpd:0.9, ec:1.8, ph:6.2, days:45, weight:250 }
];

const STAGES = [
  ["germination", 0, 4], ["seedling", 5, 12], ["vegetative", 13, 30], ["harvest_ready", 31, 35]
];

function stageForDay(recipe, day) {
  // Generic stage estimate from the recipe's harvest window; exact stage
  // boundaries come from the backend recipe file.
  if (day <= 4) return "germination";
  if (day <= 12) return "seedling";
  if (day <= Math.floor(recipe.days * 0.6)) return "vegetative";
  if (recipe.type === "fruiting" && day <= Math.floor(recipe.days * 0.85)) return "flowering";
  return "harvest_ready";
}

// ---- simulated twin state ----
const state = { temp: 22.0, rh: 65, co2: 800, ec: 1.8, ph: 6.0, lights: false, fan: 30, setpoint: 22, tick: 0 };
const history = { temp: [], rh: [] };
let variant = "home";
const batches = [];
const tasks = [];

function vpd(tempC, rh) {
  const svp = 0.6108 * Math.exp(17.27 * tempC / (tempC + 237.3));
  return svp * (1 - rh / 100);
}

function stepTwin() {
  state.tick++;
  const target = state.setpoint + (state.lights ? 1.5 : 0);
  state.temp += (target - state.temp) * 0.02 + (18 - state.temp) * 0.002;
  state.rh += (state.lights ? 1.2 : 0.3) * 0.02 + (55 - state.rh) * (state.fan / 100) * 0.05;
  state.rh = Math.max(30, Math.min(98, state.rh));
  state.co2 += ((state.lights ? 1000 : 420) - state.co2) * 0.01;
  state.ec = Math.max(0.5, state.ec - 0.00003);
  state.ph = Math.min(7.2, state.ph + 0.000015);
  history.temp.push(state.temp);
  history.rh.push(state.rh);
  if (history.temp.length > 120) { history.temp.shift(); history.rh.shift(); }
}

function renderTelemetry() {
  const v = vpd(state.temp, state.rh);
  const metrics = [
    ["Temp", state.temp.toFixed(1) + " \u00b0C"], ["RH", state.rh.toFixed(0) + " %"],
    ["VPD", v.toFixed(2) + " kPa"], ["CO\u2082", Math.round(state.co2) + " ppm"],
    ["EC", state.ec.toFixed(2) + " dS/m"], ["pH", state.ph.toFixed(2)],
    ["Lights", state.lights ? "ON" : "OFF"], ["Fan", state.fan + " %"]
  ];
  document.getElementById("telemetry").innerHTML = metrics.map(function (m) {
    return '<div class="metric"><b>' + m[1] + '</b><span>' + m[0] + '</span></div>';
  }).join("");
  const alerts = [];
  if (state.temp > 35) alerts.push(["critical", "OVER_TEMP — safe state: lights off, vents open"]);
  if (state.ec > 4) alerts.push(["critical", "EC_HIGH — dosing locked out"]);
  if (state.rh > 95) alerts.push(["warning", "HIGH_HUMIDITY — increase ventilation"]);
  if (state.ph < 5 || state.ph > 7.5) alerts.push(["warning", "pH out of range 5.0–7.5"]);
  const el = document.getElementById("alerts");
  el.innerHTML = alerts.length ? alerts.map(function (a) {
    return '<li class="' + a[0] + '">' + a[1] + '</li>';
  }).join("") : '<li class="ok">All clear — no interlocks active.</li>';
  drawChart();
}

function drawChart() {
  const canvas = document.getElementById("chart");
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.strokeStyle = "#2c4636";
  ctx.beginPath(); ctx.moveTo(0, h / 2); ctx.lineTo(w, h / 2); ctx.stroke();
  function plot(series, min, max, color) {
    if (series.length < 2) return;
    ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.beginPath();
    series.forEach(function (val, i) {
      const x = (i / (series.length - 1)) * (w - 10) + 5;
      const y = h - 5 - ((val - min) / (max - min)) * (h - 10);
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.stroke();
  }
  plot(history.temp, 15, 30, "#7bc47f");
  plot(history.rh, 0, 100, "#6fa8dc");
  ctx.fillStyle = "#9db8a4"; ctx.font = "12px sans-serif";
  ctx.fillText("— temp 15–30 \u00b0C", 8, 14);
  ctx.fillText("— RH 0–100 %", 130, 14);
}

function renderVariant() {
  const v = VARIANTS[variant];
  document.getElementById("variant-info").innerHTML =
    '<div class="card"><h2>' + v.name + '</h2><p>' + v.desc + '</p>' +
    '<p><b>Zones:</b> ' + v.zones + ' &nbsp; <b>Plants:</b> ' + v.plants +
    ' &nbsp; <b>Power:</b> ' + v.power + ' &nbsp; <b>Water:</b> ' + v.water + '</p></div>';
  document.querySelectorAll(".variants button").forEach(function (b) {
    b.classList.toggle("active", b.dataset.variant === variant);
  });
}

function renderRecipes(filter) {
  const q = (filter || "").toLowerCase();
  const list = RECIPES.filter(function (r) {
    return !q || r.crop.toLowerCase().includes(q) || r.type.includes(q);
  });
  document.getElementById("recipes").innerHTML = list.map(function (r) {
    return '<div class="recipe"><h3>' + r.crop + '</h3><dl>' +
      '<dt>Type</dt><dd>' + r.type + '</dd>' +
      '<dt>DLI</dt><dd>' + r.dli + ' mol/m\u00b2/d</dd>' +
      '<dt>Photoperiod</dt><dd>' + r.photo + ' h</dd>' +
      '<dt>Temp day/night</dt><dd>' + r.tempDay + ' / ' + r.tempNight + ' \u00b0C</dd>' +
      '<dt>RH / VPD</dt><dd>' + r.rh + '% / ' + r.vpd.toFixed(1) + ' kPa</dd>' +
      '<dt>EC / pH</dt><dd>' + r.ec.toFixed(1) + ' dS/m / ' + r.ph.toFixed(1) + '</dd>' +
      '<dt>Days to harvest</dt><dd>' + r.days + '</dd>' +
      '<dt>Nominal yield</dt><dd>' + r.weight + ' g/plant</dd></dl></div>';
  }).join("") || "<p>No recipes match.</p>";
}

function renderBatches() {
  const tbody = document.querySelector("#batches tbody");
  tbody.innerHTML = batches.map(function (b, i) {
    return "<tr><td>" + b.id + "</td><td>" + b.crop + "</td><td>" + b.day + "</td><td>" +
      b.stage + "</td><td>" + b.weight + "</td><td><button data-advance='" + i + "'>+1 day</button></td></tr>";
  }).join("");
  tbody.querySelectorAll("[data-advance]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const b = batches[Number(btn.dataset.advance)];
      b.day++;
      const recipe = RECIPES.find(function (r) { return r.crop === b.crop; });
      b.stage = stageForDay(recipe, b.day);
    });
  });
}

function renderTasks() {
  document.getElementById("tasks").innerHTML = tasks.map(function (t) {
    return "<li><b>" + t.kind + "</b> — " + t.detail + " <i>(" + t.status + ")</i></li>";
  }).join("");
}

// ---- wiring ----
document.querySelectorAll(".variants button").forEach(function (b) {
  b.addEventListener("click", function () { variant = b.dataset.variant; renderVariant(); });
});

document.getElementById("btn-lights").addEventListener("click", function () {
  state.lights = !state.lights;
  this.textContent = state.lights ? "Turn off" : "Turn on";
  renderTelemetry();
});
document.getElementById("fan").addEventListener("input", function () {
  state.fan = Number(this.value);
  document.getElementById("fan-val").textContent = this.value + "%";
});
document.getElementById("setpoint").addEventListener("input", function () {
  state.setpoint = Number(this.value);
});
document.getElementById("recipe-search").addEventListener("input", function () {
  renderRecipes(this.value);
});
document.getElementById("task-form").addEventListener("submit", function (e) {
  e.preventDefault();
  const kind = document.getElementById("task-kind").value;
  const detail = document.getElementById("task-detail").value.trim() || "Zone 1";
  tasks.push({ kind: kind, detail: detail, status: "queued" });
  document.getElementById("task-detail").value = "";
  renderTasks();
});
const batchSelect = document.getElementById("batch-crop");
batchSelect.innerHTML = RECIPES.map(function (r) {
  return '<option value="' + r.slug + '">' + r.crop + '</option>';
}).join("");
document.getElementById("batch-form").addEventListener("submit", function (e) {
  e.preventDefault();
  const recipe = RECIPES.find(function (r) { return r.slug === batchSelect.value; });
  const id = "VT-" + new Date().toISOString().slice(0, 10).replace(/-/g, "") + "-" +
    Math.random().toString(36).slice(2, 8).toUpperCase();
  batches.push({ id: id, crop: recipe.crop, day: 0, stage: "germination", weight: recipe.weight });
  renderBatches();
});

renderVariant();
renderRecipes("");
renderBatches();
renderTasks();
renderTelemetry();
setInterval(function () { stepTwin(); renderTelemetry(); }, 1000);
