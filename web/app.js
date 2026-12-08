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

// ---- plant database (v1.1.0) ----
// Loads web/plants.json (offline) and uses the live API when API_BASE is set.
let PLANTS = [];
const ID_WEIGHTS = { leaf_shape: 20, leaf_arrangement: 15, growth_habit: 15,
  flower_colour: 15, edible_part: 15, plant_height_cm: 10, season: 10 };
const SYSTEM_LABELS = { excellent: "★★", good: "★", fair: "~", poor: "✗", unsuitable: "—" };

function rangeStr(r) { return r ? r[0] + "–" + r[1] : "—"; }

async function loadPlants() {
  try {
    let data = null;
    if (API_BASE) {
      const r = await fetch(API_BASE + "/api/v1/plants?limit=500");
      if (r.ok) data = await r.json();
      if (data) PLANTS = data.plants;
    }
    if (!PLANTS.length) {
      const r = await fetch("plants.json");
      if (r.ok) { const j = await r.json(); PLANTS = j.plants || []; }
    }
  } catch (e) { /* offline without plants.json: table stays empty */ }
  const cats = [...new Set(PLANTS.map(function (p) { return p.category; }))].sort();
  document.getElementById("plant-category").innerHTML =
    '<option value="">All categories</option>' + cats.map(function (c) {
      return '<option value="' + c + '">' + c + '</option>';
    }).join("");
  document.getElementById("opt-crop").innerHTML = PLANTS.map(function (p) {
    return '<option value="' + p.slug + '">' + p.common_name + '</option>';
  }).join("");
  document.getElementById("opt-crop").value = "tomato";
  renderPlants();
}

function renderPlants() {
  const q = (document.getElementById("plant-search").value || "").toLowerCase();
  const cat = document.getElementById("plant-category").value;
  const sys = document.getElementById("plant-system").value;
  const list = PLANTS.filter(function (p) {
    if (cat && p.category !== cat) return false;
    if (sys && ["excellent", "good", "fair"].indexOf(p.systems[sys]) < 0) return false;
    if (q && (p.common_name + " " + p.scientific_name + " " + p.family + " " + p.category)
        .toLowerCase().indexOf(q) < 0) return false;
    return true;
  });
  document.getElementById("plant-count").textContent = list.length + " of " + PLANTS.length + " species";
  const tbody = document.querySelector("#plants-table tbody");
  tbody.innerHTML = list.slice(0, 100).map(function (p) {
    const sysTxt = Object.keys(p.systems).map(function (s) {
      return s + " " + SYSTEM_LABELS[p.systems[s]];
    }).join(" · ");
    return '<tr data-slug="' + p.slug + '"><td><a href="#" data-detail="' + p.slug + '">' +
      p.common_name + '</a></td><td><i>' + p.scientific_name + '</i></td><td>' + p.category +
      '</td><td>' + sysTxt + '</td><td>' + rangeStr(p.dli_mol_m2_day) +
      '</td><td>' + rangeStr(p.days_to_harvest) + '</td><td>' + p.confidence + '</td></tr>';
  }).join("") || '<tr><td colspan="7">No plants match.</td></tr>';
  tbody.querySelectorAll("[data-detail]").forEach(function (a) {
    a.addEventListener("click", function (e) { e.preventDefault(); showPlantDetail(a.dataset.detail); });
  });
}

function showPlantDetail(slug) {
  const p = PLANTS.find(function (x) { return x.slug === slug; });
  if (!p) return;
  const t = p.traits || {};
  document.getElementById("plant-detail").innerHTML =
    '<div class="recipe"><h3>' + p.common_name + ' <i>(' + p.scientific_name + ')</i></h3><dl>' +
    '<dt>Family / category</dt><dd>' + p.family + ' / ' + p.category + '</dd>' +
    '<dt>Edible part / habit / cycle</dt><dd>' + p.edible_part + ' / ' + p.growth_habit + ' / ' + p.life_cycle + '</dd>' +
    '<dt>DLI / photoperiod</dt><dd>' + rangeStr(p.dli_mol_m2_day) + ' mol/m²/d / ' + rangeStr(p.photoperiod_h) + ' h</dd>' +
    '<dt>Temp day / night</dt><dd>' + rangeStr(p.temp_day_c) + ' / ' + rangeStr(p.temp_night_c) + ' °C</dd>' +
    '<dt>RH / VPD target</dt><dd>' + rangeStr(p.rh_pct) + '% / ' + p.vpd_kpa_target + ' kPa</dd>' +
    '<dt>EC / pH</dt><dd>' + rangeStr(p.ec_ds_m) + ' dS/m / ' + rangeStr(p.ph) + '</dd>' +
    '<dt>Germination / harvest</dt><dd>' + rangeStr(p.days_to_germination) + ' d / ' + rangeStr(p.days_to_harvest) + ' d</dd>' +
    '<dt>Spacing / yield</dt><dd>' + rangeStr(p.spacing_cm) + ' cm / ' +
      (p.expected_yield_g_per_plant ? rangeStr(p.expected_yield_g_per_plant) + ' g/plant (estimate)' : '—') + '</dd>' +
    '<dt>Water use</dt><dd>' + p.water_use + '</dd>' +
    '<dt>Pests / diseases</dt><dd>' + p.common_pests.join(", ") + ' / ' + p.common_diseases.join(", ") + '</dd>' +
    '<dt>Companions</dt><dd>' + p.companions.join(", ") + ' — avoid planting after ' + p.avoid_after_family + '</dd>' +
    '<dt>Traits</dt><dd>leaf ' + (t.leaf_shape || "—") + ', ' + (t.leaf_arrangement || "—") +
      '; flower ' + (t.flower_colour || "—") + '; height ' + rangeStr(t.height_cm) +
      ' cm; season ' + (t.season || []).join(", ") + '</dd>' +
    '<dt>Confidence</dt><dd>' + p.confidence + (p.has_recipe ? ' · has a Verterra recipe' : '') + '</dd>' +
    '</dl><p class="hint">' + p.notes + '</p></div>';
  document.getElementById("plant-detail").scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function traitMatch(key, value, plant) {
  const t = plant.traits || {};
  if (key === "plant_height_cm") {
    const h = Number(value), r = t.height_cm || [];
    if (!r.length) return [false, "height: no reference"];
    if (h >= r[0] && h <= r[1]) return [true, "height " + h + " cm within " + r[0] + "–" + r[1] + " cm"];
    return [false, "height " + h + " cm outside " + r[0] + "–" + r[1] + " cm"];
  }
  if (key === "season") {
    const ok = (t.season || []).indexOf(value) >= 0;
    return [ok, "season " + value + (ok ? " matches" : " does not match")];
  }
  if (key === "growth_habit") return [plant.growth_habit === value, "growth_habit " + value];
  if (key === "edible_part") return [plant.edible_part === value, "edible_part " + value];
  return [(t[key] || "") === value, key + " " + value];
}

function identifyLocal(traits) {
  const keys = Object.keys(traits).filter(function (k) { return traits[k] !== "" && traits[k] != null; });
  if (!keys.length) return [];
  const total = keys.reduce(function (s, k) { return s + ID_WEIGHTS[k]; }, 0);
  return PLANTS.map(function (p) {
    let earned = 0; const matched = [], mismatched = [];
    keys.forEach(function (k) {
      const m = traitMatch(k, traits[k], p);
      if (m[0]) { earned += ID_WEIGHTS[k]; matched.push(m[1]); } else mismatched.push(m[1]);
    });
    return { plant: p, score: Math.round(100 * earned / total * 10) / 10,
      matched_traits: matched, mismatched_traits: mismatched };
  }).filter(function (r) { return r.score >= 30; })
    .sort(function (a, b) { return b.score - a.score || a.plant.common_name.localeCompare(b.plant.common_name); })
    .slice(0, 5);
}

function gapLocal(plant, m) {
  const checks = [
    ["temp_day_c", m.temp_day_c, plant.temp_day_c, "day temperature", "°C"],
    ["temp_night_c", m.temp_night_c, plant.temp_night_c, "night temperature", "°C"],
    ["rh_pct", m.rh_pct, plant.rh_pct, "relative humidity", "%"],
    ["ec_ds_m", m.ec_ds_m, plant.ec_ds_m, "EC", " dS/m"],
    ["ph", m.ph, plant.ph, "pH", ""],
    ["dli_mol_m2_day", m.dli_mol_m2_day, plant.dli_mol_m2_day, "DLI", " mol/m²/d"],
    ["photoperiod_h", m.photoperiod_h, plant.photoperiod_h, "photoperiod", " h"]];
  const recs = [];
  checks.forEach(function (c) {
    const key = c[0], val = c[1], rng = c[2];
    if (val == null || !rng) return;
    if (val < rng[0]) recs.push({ parameter: key, action: "raise " + c[3] + " to " + rng[0] + c[4],
      change: Math.round((rng[0] - val) * 10) / 10, priority: val < rng[0] - 2 ? "high" : "medium" });
    else if (val > rng[1]) recs.push({ parameter: key, action: "lower " + c[3] + " to " + rng[1] + c[4],
      change: Math.round((rng[1] - val) * 10) / 10, priority: val > rng[1] + 2 ? "high" : "medium" });
  });
  return recs;
}

document.getElementById("plant-search").addEventListener("input", renderPlants);
document.getElementById("plant-category").addEventListener("change", renderPlants);
document.getElementById("plant-system").addEventListener("change", renderPlants);

document.getElementById("id-form").addEventListener("submit", async function (e) {
  e.preventDefault();
  const traits = {
    leaf_shape: document.getElementById("id-leaf-shape").value,
    leaf_arrangement: document.getElementById("id-leaf-arr").value,
    growth_habit: document.getElementById("id-habit").value,
    flower_colour: document.getElementById("id-flower").value,
    edible_part: document.getElementById("id-edible").value,
    plant_height_cm: document.getElementById("id-height").value || null,
    season: document.getElementById("id-season").value
  };
  let candidates = null;
  if (API_BASE) {
    try {
      const r = await fetch(API_BASE + "/api/v1/identify", { method: "POST",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify(traits) });
      if (r.ok) candidates = (await r.json()).candidates;
    } catch (err) { /* fall through to local */ }
  }
  if (!candidates) candidates = identifyLocal(traits);
  document.getElementById("id-results").innerHTML = candidates.length ? candidates.map(function (c) {
    return '<div class="recipe"><h3>' + c.plant.common_name + ' — ' + c.score + '%</h3>' +
      '<p>Matched: ' + (c.matched_traits.join("; ") || "none") + '</p>' +
      '<p>Mismatched: ' + (c.mismatched_traits.join("; ") || "none") + '</p>' +
      '<p><a href="#" data-detail="' + c.plant.slug + '">View plant</a></p></div>';
  }).join("") : "<p>No candidate scored ≥30% — traits do not match any catalog plant. " +
    "Check the traits and try again; do not guess an ID.</p>";
  document.querySelectorAll("#id-results [data-detail]").forEach(function (a) {
    a.addEventListener("click", function (ev) { ev.preventDefault(); showPlantDetail(a.dataset.detail); });
  });
});

document.getElementById("opt-form").addEventListener("submit", async function (e) {
  e.preventDefault();
  const slug = document.getElementById("opt-crop").value;
  const plant = PLANTS.find(function (p) { return p.slug === slug; });
  const body = { crop: slug,
    temp_day_c: Number(document.getElementById("opt-temp").value),
    temp_night_c: Number(document.getElementById("opt-night").value),
    rh_pct: Number(document.getElementById("opt-rh").value),
    ec_ds_m: Number(document.getElementById("opt-ec").value),
    ph: Number(document.getElementById("opt-ph").value),
    dli_mol_m2_day: Number(document.getElementById("opt-dli").value),
    photoperiod_h: Number(document.getElementById("opt-photo").value) };
  let recs = null;
  if (API_BASE) {
    try {
      const r = await fetch(API_BASE + "/api/v1/optimize/crop", { method: "POST",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      if (r.ok) recs = (await r.json()).recommendations;
    } catch (err) { /* fall through to local */ }
  }
  if (!recs && plant) recs = gapLocal(plant, body);
  document.getElementById("opt-results").innerHTML = recs && recs.length ? "<ul>" + recs.map(function (r) {
    return "<li><b>[" + r.priority + "]</b> " + r.action + " (change " + r.change + ")</li>";
  }).join("") + "</ul>" : "<p>All checked parameters are in range for " + (plant ? plant.common_name : slug) + ".</p>";
});

document.getElementById("zone-form").addEventListener("submit", async function (e) {
  e.preventDefault();
  const crops = document.getElementById("zone-crops").value.split(",").map(function (s) { return s.trim(); }).filter(Boolean);
  let out = null;
  if (API_BASE) {
    try {
      const r = await fetch(API_BASE + "/api/v1/optimize/zone", { method: "POST",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify({ crops: crops }) });
      if (r.ok) out = await r.json();
    } catch (err) { /* fall through */ }
  }
  if (!out) {
    const plants = crops.map(function (s) { return PLANTS.find(function (p) { return p.slug === s; }); }).filter(Boolean);
    if (plants.length < 2) { document.getElementById("zone-results").innerHTML = "<p>Need at least two known crops.</p>"; return; }
    const keys = ["temp_day_c", "ec_ds_m", "dli_mol_m2_day", "ph"];
    let score = 0; const conflicts = []; const setpoints = {};
    keys.forEach(function (k) {
      const lo = Math.max.apply(null, plants.map(function (p) { return p[k][0]; }));
      const hi = Math.min.apply(null, plants.map(function (p) { return p[k][1]; }));
      const ulo = Math.min.apply(null, plants.map(function (p) { return p[k][0]; }));
      const uhi = Math.max.apply(null, plants.map(function (p) { return p[k][1]; }));
      if (lo <= hi) { score += (hi - lo) / (uhi - ulo); setpoints[k] = Math.round((lo + hi) / 2 * 10) / 10; }
      else conflicts.push(k + " ranges do not overlap");
    });
    out = { compatibility_score: Math.round(100 * score / keys.length * 10) / 10,
      setpoints: setpoints, conflicts: conflicts, verdict: "local estimate" };
  }
  document.getElementById("zone-results").innerHTML =
    "<p><b>Compatibility: " + out.compatibility_score + "/100</b> — " + (out.verdict || "") + "</p>" +
    "<p>Compromise setpoints: " + JSON.stringify(out.setpoints) + "</p>" +
    (out.conflicts && out.conflicts.length ? "<p>Conflicts: " + out.conflicts.map(function (c) {
      return typeof c === "string" ? c : c.message; }).join("; ") + "</p>" : "<p>No conflicts.</p>");
});

loadPlants();

renderVariant();
renderRecipes("");
renderBatches();
renderTasks();
renderTelemetry();
setInterval(function () { stepTwin(); renderTelemetry(); }, 1000);
