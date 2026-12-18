(() => {
  const $ = (id) => document.getElementById(id);
  const els = {
    profile: $("profile"), activity: $("activity"), safety: $("safety"),
    refresh: $("refresh"), retry: $("retry"), alert: $("alert"), alertText: $("alert-text"),
    hero: $("hero"), chart: $("chart"), tip: $("tip"), parks: $("parks"),
    topHours: $("top-hours"), asof: $("asof"),
  };
  const state = { profile: "normal", activity: "walk" };
  const ACTIVITY_LABELS = { hiit_sprint: "HIIT sprint", sit_park: "Sit in park", brisk_walk: "Brisk walk" };
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const COLORS = { ok: "#10B981", mid: "#F59E0B", bad: "#EF4444" };
  const svg = (cls, body) => `<svg class="${cls}" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;
  const ICON = {
    wind: svg("wind-ic", '<path d="M3 8h10a3 3 0 1 0-3-3"/><path d="M3 12h15a3 3 0 1 1-3 3"/><path d="M5 16h6"/>'),
    sun: svg("sun-ic", '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'),
    moon: svg("moon-ic", '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>'),
  };

  let requestId = 0;
  let forceRefresh = false;

  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pretty = (k) => ACTIVITY_LABELS[k] || (k.charAt(0).toUpperCase() + k.slice(1).replace(/_/g, " "));
  const fmt = (n) => Number(n).toFixed(1).replace(/\.0$/, "");
  const band = (score, ceiling) => (score > ceiling ? "bad" : score >= ceiling * 0.75 ? "mid" : "ok");

  function renderChips(container, items, selected, onPick) {
    container.innerHTML = items.map((it) => `
      <button type="button" class="chip" role="radio" aria-checked="${it.key === selected}" data-key="${esc(it.key)}">
        ${esc(it.label)}${it.extra ? ` <small>${esc(it.extra)}</small>` : ""}
      </button>`).join("");
    container.querySelectorAll(".chip").forEach((b) =>
      b.addEventListener("click", () => {
        if (b.getAttribute("aria-checked") === "true") return;
        container.querySelectorAll(".chip").forEach((x) => x.setAttribute("aria-checked", String(x === b)));
        onPick(b.dataset.key);
      }));
  }

  async function loadMeta() {
    const res = await fetch("/api/meta");
    if (!res.ok) throw new Error("Could not load options.");
    const meta = await res.json();
    renderChips(els.profile,
      Object.keys(meta.profiles).map((k) => ({ key: k, label: pretty(k) })),
      state.profile, (k) => { state.profile = k; loadPlan(); });
    renderChips(els.activity,
      meta.activities.map((k) => ({ key: k, label: pretty(k) })),
      state.activity, (k) => { state.activity = k; loadPlan(); });
  }

  function showError(msg) {
    els.alertText.textContent = msg;
    els.alert.hidden = false;
  }

  async function loadPlan() {
    const id = ++requestId;
    els.alert.hidden = true;
    document.body.classList.add("loading");
    els.refresh.classList.add("busy");
    const params = new URLSearchParams({
      profile: state.profile,
      activity: state.activity,
      safety_mode: els.safety.checked,
      refresh: forceRefresh,
    });
    forceRefresh = false;
    try {
      const res = await fetch(`/api/plan?${params}`);
      const data = await res.json().catch(() => ({}));
      if (id !== requestId) return;
      if (!res.ok) throw new Error(data.error || "Something went wrong. Please try again.");
      render(data);
    } catch (e) {
      if (id !== requestId) return;
      showError(e.message || "Could not reach the server. Check your connection and retry.");
    } finally {
      if (id === requestId) {
        document.body.classList.remove("loading");
        els.refresh.classList.remove("busy");
      }
    }
  }

  function liveLabel(d) {
    const ts = d.all_hours && d.all_hours[0] && d.all_hours[0].timestamp;
    const m = ts && /^(\d{4})-(\d{2})-(\d{2})T(\d{2}:\d{2})/.exec(ts);
    if (!m) return "Live data";
    return `Live data · ${+m[3]} ${MONTHS[+m[2] - 1]} ${m[1]}`;
  }

  function renderAsOf(d) {
    const m = d.as_of_ist && /^(\d{4})-(\d{2})-(\d{2})T(\d{2}:\d{2})/.exec(d.as_of_ist);
    if (!m) { els.asof.hidden = true; return; }
    els.asof.innerHTML = `As of <b>${+m[3]} ${MONTHS[+m[2] - 1]}, ${m[4]} IST</b>`;
    els.asof.hidden = false;
  }

  function renderHero(d) {
    const hasTop = Array.isArray(d.top_hours) && d.top_hours.length > 0;
    const h = hasTop ? d.top_hours[0] : (d.indoor_fallback ? d.least_bad_hour : d.safe_hours[0]);
    const ok = hasTop ? h.within_ceiling : !d.indoor_fallback;
    const kind = ok ? "ok" : d.indoor_fallback ? "warn" : "caution";
    els.hero.hidden = false;
    els.hero.className = "hero glass " + kind;
    const badge = ok ? "Safe to go outside" : d.indoor_fallback ? "Indoor recommended" : "Above your limit";
    const top = `
      <div class="hero-top">
        <span class="status-badge">${badge}</span>
        <span class="live-pill"><i class="live-dot"></i>${esc(liveLabel(d))}</span>
      </div>`;
    if (!h) {
      els.hero.innerHTML = `${top}<p class="hero-msg">${esc(d.message)}</p>`;
      return;
    }
    let note = "";
    if (!ok && !d.indoor_fallback) {
      note = `<p class="hero-note">No remaining hour today is within your limit of ${d.ceiling}. Earlier hours were safe but have passed, so this is the best slot left.</p>`;
    } else if (!ok && hasTop) {
      note = `<p class="hero-note">This is the least bad upcoming slot. It is still above your limit of ${d.ceiling}, so an indoor activity is the safer choice.</p>`;
    }
    els.hero.innerHTML = `${top}
      <div class="hero-main">
        <div class="hour-pill"><span>${ok ? "Best upcoming hour" : "Least bad upcoming hour"}</span><strong>${esc(h.time)}</strong></div>
        <p class="hero-msg">${esc(d.message)}</p>
      </div>
      ${note}
      <div class="chips-row">
        <div class="stat score"><span>Exposure Score</span><strong>${fmt(h.exposure_score)}</strong><small>limit ${d.ceiling}</small></div>
        <div class="stat aqi"><span>US AQI</span><strong>${fmt(h.us_aqi)}</strong></div>
        <div class="stat wind"><span>Wind</span><strong>${fmt(h.wind_kmh)}</strong><small>km/h</small></div>
        <div class="stat ${h.is_daylight ? "day" : "night"}"><span>Day / Night</span><strong>${h.is_daylight ? "Day" : "Night"}</strong></div>
      </div>`;
  }

  function renderTop(d) {
    const rows = d.top_hours || [];
    if (!rows.length) { els.topHours.innerHTML = ""; return; }
    els.topHours.innerHTML = rows.map((h, i) => {
      const cls = h.within_ceiling ? "safe" : h.exposure_score <= d.ceiling * 1.25 ? "near" : "over";
      const label = h.within_ceiling ? "Safe" : "Above Ceiling";
      return `
      <article class="glass hour-row">
        <span class="rank${i < 3 ? " r" + (i + 1) : ""}">#${i + 1}</span>
        <div class="hr-time">${esc(h.time)}<small>${h.is_daylight ? "Daytime" : "Night"}</small></div>
        <div class="hr-stat"><span>Exposure score</span><b>${fmt(h.exposure_score)}</b></div>
        <div class="hr-stat"><span>US AQI</span><b>${fmt(h.us_aqi)}</b></div>
        <div class="hr-stat icon">${ICON.wind}<span>${fmt(h.wind_kmh)} km/h</span></div>
        <div class="hr-stat icon">${h.is_daylight ? ICON.sun : ICON.moon}<span>${h.is_daylight ? "Day" : "Night"}</span></div>
        <span class="badge ${cls}">${label}</span>
      </article>`;
    }).join("");
  }

  function renderChart(d) {
    const hours = d.all_hours || [];
    if (!hours.length) { els.chart.innerHTML = ""; return; }
    const W = 960, H = 330, m = { t: 20, r: 16, b: 30, l: 44 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b;
    const maxV = Math.max(d.ceiling, ...hours.map((x) => x.exposure_score)) * 1.12;
    const y = (v) => m.t + ih - (v / maxV) * ih;
    const slot = iw / hours.length, bw = slot * 0.68;
    const bestTs = d.top_hours && d.top_hours[0] ? d.top_hours[0].timestamp
      : (!d.indoor_fallback && d.safe_hours[0] ? d.safe_hours[0].timestamp : null);

    const defs = `<defs>${Object.entries({
      ok: ["#34D399", "#059669"], mid: ["#FBBF24", "#D97706"], bad: ["#F87171", "#DC2626"],
    }).map(([k, [a, b]]) => `<linearGradient id="g-${k}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient>`).join("")}</defs>`;

    let grid = "";
    for (let i = 0; i <= 4; i++) {
      const v = (maxV / 4) * i;
      grid += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}" stroke="rgba(15,31,26,.07)"/>
               <text x="${m.l - 8}" y="${y(v) + 4}" text-anchor="end">${Math.round(v)}</text>`;
    }
    const bars = hours.map((h, i) => {
      const x = m.l + i * slot + (slot - bw) / 2;
      const b = band(h.exposure_score, d.ceiling);
      const bh = Math.max(ih - (y(h.exposure_score) - m.t), 2);
      const label = i % 2 === 0 ? `<text x="${x + bw / 2}" y="${H - 10}" text-anchor="middle">${esc(h.time.slice(0, 2))}</text>` : "";
      return `<rect class="bar${h.timestamp === bestTs ? " best" : ""}" data-i="${i}" tabindex="0"
        x="${x}" y="${y(h.exposure_score)}" width="${bw}" height="${bh}" rx="${Math.min(7, bw / 2)}" fill="url(#g-${b})"
        aria-label="${esc(h.time)}, exposure ${fmt(h.exposure_score)}, ${b === "bad" ? "over limit" : b === "mid" ? "near limit" : "well under limit"}"/>${label}`;
    }).join("");
    const cy = y(d.ceiling);
    const lw = 92;
    els.chart.innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Exposure score by hour with limit ${d.ceiling}">
        ${defs}${grid}${bars}
        <line x1="${m.l}" x2="${W - m.r}" y1="${cy}" y2="${cy}" stroke="#0F172A" stroke-width="1.6" stroke-dasharray="7 5"/>
        <rect x="${W - m.r - lw}" y="${cy - 22}" width="${lw}" height="18" rx="9" fill="#0F172A"/>
        <text class="ceil-label" x="${W - m.r - lw / 2}" y="${cy - 9}" text-anchor="middle">Limit ${d.ceiling}</text>
      </svg>`;

    const show = (rect) => {
      const h = hours[+rect.dataset.i];
      const b = band(h.exposure_score, d.ceiling);
      els.tip.innerHTML = `<strong><i style="background:${COLORS[b]}"></i>${esc(h.time)}</strong>
        Exposure score: <b>${fmt(h.exposure_score)}</b><br>US AQI: <b>${fmt(h.us_aqi)}</b><br>
        Wind: <b>${fmt(h.wind_kmh)} km/h</b><br>Rain: <b>${fmt(h.rain_mm)} mm</b>`;
      els.tip.hidden = false;
      const card = els.chart.parentElement.getBoundingClientRect();
      const r = rect.getBoundingClientRect();
      const tw = els.tip.offsetWidth, th = els.tip.offsetHeight;
      let left = r.left - card.left + r.width / 2 - tw / 2;
      left = Math.max(8, Math.min(left, card.width - tw - 8));
      let top = r.top - card.top - th - 10;
      if (top < 8) {
        // Not enough room above a tall bar: put the tooltip beside it, inside the card.
        left = r.right - card.left + 10;
        if (left + tw > card.width - 8) left = r.left - card.left - tw - 10;
        left = Math.max(8, left);
        top = r.top - card.top;
      }
      top = Math.max(8, Math.min(top, card.height - th - 8));
      els.tip.style.left = left + "px";
      els.tip.style.top = top + "px";
    };
    els.chart.querySelectorAll(".bar").forEach((r) => {
      r.addEventListener("mouseenter", () => show(r));
      r.addEventListener("focus", () => show(r));
      r.addEventListener("mouseleave", () => (els.tip.hidden = true));
      r.addEventListener("blur", () => (els.tip.hidden = true));
    });
  }

  function renderParks(d) {
    if (d.indoor_fallback) {
      els.parks.innerHTML = `<div class="glass empty"><strong>Park rankings are paused today</strong>
        Air quality is too poor for outdoor activity with this profile, so indoor activity is recommended.</div>`;
      return;
    }
    const bar = (cls, label, val) => `
      <div><div class="meter-row"><span>${label}</span><b>${esc(val)}/10</b></div>
      <div class="bar-bg"><div class="bar-fill ${cls}" style="width:${Math.max(0, Math.min(10, val)) * 10}%"></div></div></div>`;
    els.parks.innerHTML = d.ranked_spots.map((s, i) => {
      const buf = s.road_buffer_m >= 300 ? "good" : s.road_buffer_m >= 100 ? "mid" : "bad";
      return `
      <article class="glass park">
        <div class="park-top">
          <span class="rank${i < 3 ? " r" + (i + 1) : ""}">#${i + 1}</span>
          <span class="buffer ${buf}">${esc(s.road_buffer_m)}m buffer</span>
        </div>
        <h3>${esc(s.name)}</h3>
        <div class="park-score">${fmt(s.spot_score)}<small>spot score</small></div>
        <div class="meters">${bar("green", "Green", s.green_score)}${bar("meter-safety", "Safety", s.safety_score)}</div>
        <div class="tags">${(s.best_for || []).map((t, j) =>
          `<span class="tag ${t === state.activity ? "match" : "c" + (j % 4)}">${esc(pretty(t))}</span>`).join("")}</div>
      </article>`;
    }).join("");
  }

  function render(d) {
    renderAsOf(d);
    renderHero(d);
    renderTop(d);
    renderChart(d);
    renderParks(d);
  }

  els.safety.addEventListener("change", loadPlan);
  els.retry.addEventListener("click", loadPlan);
  els.refresh.addEventListener("click", () => { forceRefresh = true; loadPlan(); });

  loadMeta().then(loadPlan).catch((e) => showError(e.message));
})();
