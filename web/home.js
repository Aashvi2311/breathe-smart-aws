(() => {
  document.documentElement.classList.add("js");
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Rising air motes
  const motes = document.getElementById("motes");
  if (motes && !reduce) {
    for (let i = 0; i < 22; i++) {
      const s = document.createElement("span");
      const size = 4 + Math.random() * 10;
      s.style.cssText = `left:${Math.random() * 100}%;width:${size}px;height:${size}px;` +
        `animation-duration:${14 + Math.random() * 18}s;animation-delay:${-Math.random() * 30}s;opacity:${0.25 + Math.random() * 0.35}`;
      motes.appendChild(s);
    }
  }

  // Scroll reveal
  const targets = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && !reduce) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } });
    }, { threshold: 0.15 });
    targets.forEach((t) => io.observe(t));
  } else {
    targets.forEach((t) => t.classList.add("in"));
  }

  // Live snapshot (silently skipped if the API is unavailable)
  fetch("/api/plan?profile=normal&activity=walk&safety_mode=true")
    .then((r) => (r.ok ? r.json() : Promise.reject()))
    .then((d) => {
      const hours = d.all_hours || [];
      const m = d.as_of_ist && /^(\d{4}-\d{2}-\d{2})T(\d{2})/.exec(d.as_of_ist);
      const now = (m && hours.find((h) => h.timestamp.startsWith(`${m[1]}T${m[2]}`)))
        || (d.top_hours && d.top_hours[0]) || hours[0];
      if (!now) return;
      const aqi = Math.round(now.us_aqi);
      const marker = document.getElementById("scale-marker");
      marker.style.left = Math.min(aqi, 320) / 320 * 100 + "%";
      document.getElementById("scale-marker-label").textContent = `Now: ${aqi}`;
      marker.hidden = false;
    })
    .catch(() => {});
})();
