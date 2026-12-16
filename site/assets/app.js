(() => {
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = (n) => n.toLocaleString("en-US");
  $("#year").textContent = new Date().getFullYear();

  const PAGE = 100;
  const state = { crate: null, q: "", min: null, max: null, sort: null, dir: 1, shown: PAGE };
  let LIB, ALL_IDS, PLAYLISTS = [];

  // ---------- playlists ----------
  fetch("assets/playlists.json")
    .then((r) => (r.ok ? r.json() : []))
    .catch(() => [])
    .then((list) => {
      PLAYLISTS = list;
      const grid = $("#playlist-grid");
      if (!list.length) {
        grid.innerHTML = '<p class="empty">Spotify and YouTube Music playlists are on the way.</p>';
        return;
      }
      // "DJ Jason Clark – 90s Pop" -> "90s Pop"; sort undated first, then by decade
      const short = (n) => n.replace(/^DJ Jason Clark\s*[–-]\s*/i, "");
      const decade = (n) => {
        const m = short(n).match(/^(\d0)s\b/);
        if (!m) return -1;
        const d = +m[1];
        return d >= 50 ? 1900 + d : 2000 + d;
      };
      // groups: curated sets first (in the order they were made), then the Pop and EDM crates
      const GROUPS = ["Curated", "Pop", "EDM"];
      const LABEL = { Curated: "Curated sets", Pop: "Pop crates", EDM: "EDM crates" };
      const group = (p) => p.group || (/\bEDM\b/i.test(p.name) ? "EDM" : "Pop");
      const level = (n) => { const m = short(n).match(/^Level (\d+)/i); return m ? +m[1] : 99; };
      const order = new Map(list.map((p, i) => [p, i]));
      list.sort((a, b) => GROUPS.indexOf(group(a)) - GROUPS.indexOf(group(b)) ||
        (group(a) === "Curated" ? order.get(a) - order.get(b) : 0) ||
        decade(a.name) - decade(b.name) || level(a.name) - level(b.name) || short(a.name).localeCompare(short(b.name)));
      let lastGroup = null;
      grid.innerHTML = list.map((p) => {
        const g = group(p);
        const head = g !== lastGroup ? `<h3 class="pl-group">${LABEL[g] || g}</h3>` : "";
        lastGroup = g;
        return head + card(p);
      }).join("");
      function card(p) {
        const href = p.youtube || p.spotify;
        const cover = p.cover
          ? `<img src="${esc(p.cover)}" alt="" loading="lazy">`
          : `<span class="pl-cover-fallback">${esc(short(p.name))}</span>`;
        const links = [
          p.youtube && `<a class="pl-btn yt" href="${esc(p.youtube)}" target="_blank" rel="noopener">YouTube Music</a>`,
          p.spotify && `<a class="pl-btn sp" href="${esc(p.spotify)}" target="_blank" rel="noopener">Spotify</a>`,
        ].filter(Boolean).join("");
        return `<article class="playlist-card">
          <a class="pl-cover" href="${esc(href)}" target="_blank" rel="noopener" aria-label="Open ${esc(short(p.name))}">${cover}<span class="pl-play" aria-hidden="true"></span></a>
          <h3>${esc(short(p.name))}</h3>
          <p class="pl-meta">${p.tracks ? fmt(p.tracks) + " songs" : ""}</p>
          ${p.desc ? `<p class="pl-desc">${esc(p.desc)}</p>` : ""}
          <div class="links">${links}</div>
        </article>`;
      }
    });

  // ---------- library ----------
  fetch("assets/library.json").then((r) => r.json()).then((lib) => {
    LIB = lib;
    ALL_IDS = lib.tracks.map((_, i) => i);
    renderHeroStats();
    renderCrates();
    renderCharts();
    render();
  }).catch(() => { $("#result-meta").textContent = "Couldn't load the library."; });

  function renderHeroStats() {
    const bpms = LIB.tracks.map((t) => t[2]).filter(Boolean).sort((a, b) => a - b);
    const years = LIB.tracks.map((t) => t[5]).filter(Boolean);
    const stats = [
      ["Tracks", fmt(LIB.tracks.length)],
      ["Crates", fmt(LIB.crates.length)],
      ["Median BPM", bpms.length ? bpms[bpms.length >> 1] : "–"],
      ["Decades", years.length ? `${Math.floor(Math.min(...years) / 10) * 10}s–now` : "70s–now"],
    ];
    $("#hero-stats").innerHTML = stats.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("");
  }

  function renderCrates() {
    const groups = new Map();
    LIB.crates.forEach((c, i) => {
      const parts = c.name.split(" / ");
      const top = parts[0].trim();
      if (!groups.has(top)) groups.set(top, []);
      groups.get(top).push({ i, label: parts.length > 1 ? parts.slice(1).join(" / ") : "All", n: c.ids.length });
    });
    const btn = (i, label, n) => `<button data-crate="${i}" aria-pressed="false"><span>${esc(label)}</span><small>${fmt(n)}</small></button>`;
    let html = `<button data-crate="" aria-pressed="true"><span>Everything</span><small>${fmt(LIB.tracks.length)}</small></button>`;
    const order = [...groups.keys()].sort((a, b) => {
      const da = /^\d0s$/.test(a), db = /^\d0s$/.test(b);
      if (da && db) return decadeYear(a) - decadeYear(b);
      if (da !== db) return da ? -1 : 1;
      return a.replace(/^[^a-z0-9]+/i, "").localeCompare(b.replace(/^[^a-z0-9]+/i, ""));
    });
    for (const top of order) {
      const items = groups.get(top);
      if (items.length === 1) { html += btn(items[0].i, top, items[0].n); continue; }
      html += `<details><summary>${esc(top === "--s" ? "Mixed eras" : top)}</summary>${items.map((x) => btn(x.i, x.label, x.n)).join("")}</details>`;
    }
    // Native picker for phones (same crates, grouped)
    const sel = $("#crate-select");
    sel.innerHTML = `<option value="">All crates (${fmt(LIB.tracks.length)})</option>` + order.map((top) => {
      const items = groups.get(top);
      const name = top === "--s" ? "Mixed eras" : top;
      if (items.length === 1) return `<option value="${items[0].i}">${esc(name)} (${fmt(items[0].n)})</option>`;
      return `<optgroup label="${esc(name)}">${items.map((x) => `<option value="${x.i}">${esc(x.label)} (${fmt(x.n)})</option>`).join("")}</optgroup>`;
    }).join("");
    sel.addEventListener("change", () => {
      const b = list.querySelector(`button[data-crate="${sel.value}"]`);
      if (b) b.click();
    });

    const list = $("#crate-list");
    list.innerHTML = html;
    list.addEventListener("click", (e) => {
      const b = e.target.closest("button[data-crate]");
      if (!b) return;
      list.querySelectorAll("button[aria-pressed]").forEach((x) => x.setAttribute("aria-pressed", "false"));
      b.setAttribute("aria-pressed", "true");
      state.crate = b.dataset.crate === "" ? null : +b.dataset.crate;
      $("#crate-select").value = b.dataset.crate;
      state.shown = PAGE;
      render();
    });
  }

  function decadeYear(d) { const n = +d.slice(0, 2); return n >= 50 ? 1900 + n : 2000 + n; }

  function current() {
    let ids = state.crate == null ? ALL_IDS : LIB.crates[state.crate].ids;
    const q = state.q.trim().toLowerCase();
    if (q || state.min || state.max) {
      const words = q.split(/\s+/).filter(Boolean);
      ids = ids.filter((i) => {
        const t = LIB.tracks[i];
        if (state.min && !(t[2] >= state.min)) return false;
        if (state.max && !(t[2] <= state.max)) return false;
        if (!words.length) return true;
        const hay = (t[0] + " " + t[1]).toLowerCase();
        return words.every((w) => hay.includes(w));
      });
    }
    if (state.sort != null) {
      const k = state.sort, d = state.dir;
      ids = [...ids].sort((a, b) => {
        const x = LIB.tracks[a][k], y = LIB.tracks[b][k];
        if (x == null || x === "") return 1;
        if (y == null || y === "") return -1;
        return (typeof x === "number" ? x - y : String(x).localeCompare(String(y))) * d;
      });
    }
    return ids;
  }

  function render() {
    const ids = current();
    const rows = ids.slice(0, state.shown).map((i) => {
      const [artist, title, bpm, key, , year] = LIB.tracks[i];
      return `<tr><td${artist ? "" : ' class="muted"'}>${esc(artist || "Unknown")}</td><td>${esc(title)}</td><td class="num">${bpm ?? ""}</td><td class="key">${esc(key)}</td><td class="num">${year ?? ""}</td></tr>`;
    }).join("");
    $("#rows").innerHTML = rows || '<tr><td colspan="5" class="muted">No tracks match.</td></tr>';
    const where = state.crate == null ? "the whole library" : LIB.crates[state.crate].name;
    $("#result-meta").textContent = `${fmt(ids.length)} ${ids.length === 1 ? "track" : "tracks"} in ${where}`;
    $("#more").hidden = ids.length <= state.shown;
  }

  let t;
  $("#q").addEventListener("input", (e) => { clearTimeout(t); t = setTimeout(() => { state.q = e.target.value; state.shown = PAGE; render(); }, 120); });
  $("#bpm-min").addEventListener("input", (e) => { state.min = +e.target.value || null; state.shown = PAGE; render(); });
  $("#bpm-max").addEventListener("input", (e) => { state.max = +e.target.value || null; state.shown = PAGE; render(); });
  $("#more").addEventListener("click", () => { state.shown += PAGE * 2; render(); });
  const COL = { artist: 0, title: 1, bpm: 2, key: 3, year: 5 };
  document.querySelectorAll("th[data-sort]").forEach((th) => th.addEventListener("click", () => {
    const k = COL[th.dataset.sort];
    state.dir = state.sort === k ? -state.dir : (k === 2 || k === 5 ? -1 : 1);
    state.sort = k;
    document.querySelectorAll("th[data-sort]").forEach((x) => x.removeAttribute("aria-sort"));
    th.setAttribute("aria-sort", state.dir === 1 ? "ascending" : "descending");
    render();
  }));

  // ---------- hooks for the site-wide search (search.js) ----------
  window.DJSite = {
    lib: () => LIB,
    playlists: () => PLAYLISTS,
    openCrate(i) {
      const b = $(`#crate-list button[data-crate="${i}"]`);
      if (b) b.click();
      $("#crates").scrollIntoView({ behavior: "smooth" });
    },
    searchTracks(q) {
      const all = $('#crate-list button[data-crate=""]');
      if (all) all.click();
      $("#q").value = q;
      state.q = q; state.shown = PAGE;
      if (LIB) render();
      $("#crates").scrollIntoView({ behavior: "smooth" });
    },
  };

  // ---------- bottom tab bar: highlight the section in view ----------
  const tabs = [...document.querySelectorAll(".tabbar a")];
  const setTab = (id) => tabs.forEach((a) => a.setAttribute("aria-current", a.dataset.tab === id ? "true" : "false"));
  setTab("top");
  const sections = ["mixes", "about", "live", "playlists", "crates", "stats"].map((id) => document.getElementById(id));
  const tabFor = { about: "mixes", live: "mixes", stats: "crates" };
  addEventListener("scroll", () => {
    const y = scrollY + innerHeight * 0.35;
    let cur = "top";
    for (const sec of sections) if (sec && sec.offsetTop <= y) cur = tabFor[sec.id] || sec.id;
    setTab(cur);
  }, { passive: true });

  // ---------- charts ----------
  function renderCharts() {
    // BPM histogram, 60-180 in 5-BPM bins
    const lo = 60, hi = 180, step = 5, bins = new Array((hi - lo) / step).fill(0);
    LIB.tracks.forEach((t) => { const b = t[2]; if (b >= lo && b < hi) bins[Math.floor((b - lo) / step)]++; });
    const mx = Math.max(...bins);
    $("#bpm-chart").innerHTML = bins.map((n, i) =>
      `<div style="height:${(n / mx) * 100}%" title="${lo + i * step}–${lo + i * step + step - 1} BPM: ${fmt(n)} tracks"></div>`).join("");
    $("#bpm-axis").innerHTML = [60, 90, 120, 150, 180].map((v) => `<span>${v}</span>`).join("");

    // decade crates
    const dec = new Map();
    LIB.crates.forEach((c) => {
      const top = c.name.split(" / ")[0];
      if (/^\d0s$/.test(top)) { if (!dec.has(top)) dec.set(top, new Set()); c.ids.forEach((i) => dec.get(top).add(i)); }
    });
    const decRows = [...dec.entries()].map(([k, s]) => [k, s.size]).sort((a, b) => decadeYear(a[0]) - decadeYear(b[0]));
    $("#decade-chart").innerHTML = bars(decRows);

    // genres (merge spelling variants)
    const g = new Map();
    LIB.tracks.forEach((t) => {
      let k = (t[4] || "").trim();
      if (!k) return;
      k = k.replace(/hip[\s-]?hop/i, "Hip Hop").replace(/^r\s*&\s*b$|^rnb$/i, "R&B");
      g.set(k, (g.get(k) || 0) + 1);
    });
    $("#genre-chart").innerHTML = bars([...g.entries()].sort((a, b) => b[1] - a[1]).slice(0, 8));
  }

  function bars(rows) {
    const mx = Math.max(1, ...rows.map((r) => r[1]));
    return rows.map(([k, n]) => `<div class="bar"><span title="${esc(k)}">${esc(k)}</span><i style="width:${(n / mx) * 100}%"></i><span>${fmt(n)}</span></div>`).join("");
  }
})();
