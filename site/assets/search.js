// Site-wide search: playlists, mixes, crates and tracks in one box.
// Opens from the header button, "/" or Cmd/Ctrl+K. Uses data the other scripts already loaded
// (window.DJSite from app.js, window.DJMixes from mixes.js).
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = (n) => n.toLocaleString("en-US");
  const norm = (s) => String(s ?? "").normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const short = (n) => n.replace(/^DJ Jason Clark\s*[–-]\s*/i, "");

  const dlg = $("#search");
  const input = $("#search-q");
  const out = $("#search-results");
  if (!dlg || !input || !out) return;

  let items = [];   // the clickable results currently shown
  let active = -1;

  function open(q) {
    if (typeof q === "string") input.value = q;
    if (!dlg.open) dlg.showModal();
    input.select();
    run();
  }
  function close() { if (dlg.open) dlg.close(); }

  // header button, hero field and quick-search chips (data-q fills in the search)
  document.querySelectorAll("[data-open-search]").forEach((b) => b.addEventListener("click", () => open(b.dataset.q)));
  addEventListener("keydown", (e) => {
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || "");
    if ((e.key === "k" && (e.metaKey || e.ctrlKey)) || (e.key === "/" && !typing && !dlg.open)) {
      e.preventDefault();
      open();
    }
  });
  dlg.addEventListener("click", (e) => { if (e.target === dlg) close(); });   // click the backdrop
  $("#search-close").addEventListener("click", close);

  // every word must appear somewhere in the text
  const matches = (hay, words) => words.every((w) => hay.includes(w));

  function run() {
    const q = input.value.trim();
    const words = norm(q).split(/\s+/).filter(Boolean);
    items = [];
    active = -1;
    if (!words.length) {
      out.innerHTML = `<p class="s-hint">Search playlists, mixes, crates and ${fmt(window.DJSite?.lib()?.tracks.length || 11000)} tracks.<br>Try “house”, “wedding”, “Bruno Mars” or “90s”.</p>`;
      return;
    }
    const groups = [];

    // playlists
    // playlists whose name matches come before ones that only match in their description
    const nameRank = (p) => (matches(norm(short(p.name)), words) ? (norm(short(p.name)) === norm(q) ? 0 : 1) : 2);
    const pl = (window.DJSite?.playlists() || [])
      .filter((p) => matches(norm(short(p.name) + " " + (p.desc || "") + " " + (p.group || "")), words))
      .map((p, i) => [p, nameRank(p), i]).sort((a, b) => a[1] - b[1] || a[2] - b[2]).map((x) => x[0]).slice(0, 6);
    if (pl.length) groups.push(["Playlists", pl.map((p) => ({
      title: short(p.name),
      sub: [p.tracks ? fmt(p.tracks) + " songs" : "", p.spotify ? "YouTube Music · Spotify" : "YouTube Music"].filter(Boolean).join(" · "),
      img: p.cover,
      go: () => window.open(p.youtube || p.spotify, "_blank", "noopener"),
      ext: true,
    }))]);

    // mixes
    const mx = (window.DJMixes?.list() || [])
      .filter((m) => matches(norm(m.name + " " + (m.tagNames || []).join(" ")), words)).slice(0, 6);
    if (mx.length) groups.push(["Mixes", mx.map((m) => ({
      title: window.DJMixes.tidy(m.name),
      sub: (m.tagNames || []).slice(0, 3).join(" · ") || "Mixcloud",
      img: m.pictures && (m.pictures.medium || m.pictures.small),
      go: () => window.DJMixes.play(m.key),
    }))]);

    const lib = window.DJSite?.lib();
    if (lib) {
      // crates
      const cr = lib.crates.map((c, i) => ({ c, i }))
        .filter(({ c }) => matches(norm(c.name.replace(/^--s/, "Mixed eras")), words)).slice(0, 5);
      if (cr.length) groups.push(["Crates", cr.map(({ c, i }) => ({
        title: c.name.replace(/^--s/, "Mixed eras").split(" / ").join(" › "),
        sub: fmt(c.ids.length) + " tracks",
        go: () => window.DJSite.openCrate(i),
      }))]);

      // tracks
      const hits = [];
      let total = 0;
      for (const t of lib.tracks) {
        if (matches(norm(t[0] + " " + t[1]), words)) { total++; if (hits.length < 8) hits.push(t); }
      }
      if (hits.length) {
        const rows = hits.map((t) => ({
          title: t[1],
          sub: [t[0] || "Unknown artist", t[2] ? t[2] + " BPM" : "", t[3]].filter(Boolean).join(" · "),
          go: () => window.DJSite.searchTracks(`${t[0]} ${t[1]}`.trim()),
        }));
        if (total > hits.length) rows.push({ title: `See all ${fmt(total)} tracks`, sub: "in Crates", more: true, go: () => window.DJSite.searchTracks(q) });
        groups.push([`Tracks · ${fmt(total)}`, rows]);
      }
    }

    if (!groups.length) {
      out.innerHTML = `<p class="s-hint">Nothing matches “${esc(q)}”.</p>`;
      return;
    }
    out.innerHTML = groups.map(([label, rows]) => `<section><h3>${esc(label)}</h3>${rows.map((r) => {
      const i = items.push(r) - 1;
      const thumb = r.img ? `<img src="${esc(r.img)}" alt="" loading="lazy">` : `<span class="s-ico" aria-hidden="true"></span>`;
      return `<button type="button" class="s-item${r.more ? " s-more" : ""}" data-i="${i}" role="option">${r.more ? "" : thumb}
        <span class="s-text"><strong>${esc(r.title)}</strong><small>${esc(r.sub)}</small></span>${r.ext ? '<span class="s-ext" aria-hidden="true">↗</span>' : ""}</button>`;
    }).join("")}</section>`).join("");
  }

  function choose(i) {
    const r = items[i];
    if (!r) return;
    close();
    r.go();
  }
  function highlight(i) {
    const btns = out.querySelectorAll(".s-item");
    if (!btns.length) return;
    active = (i + btns.length) % btns.length;
    btns.forEach((b, k) => b.setAttribute("aria-selected", k === active ? "true" : "false"));
    btns[active].scrollIntoView({ block: "nearest" });
  }

  let timer;
  input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(run, 90); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); highlight(active + 1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); highlight(active - 1); }
    else if (e.key === "Enter") { e.preventDefault(); choose(active >= 0 ? active : 0); }
  });
  out.addEventListener("click", (e) => { const b = e.target.closest(".s-item"); if (b) choose(+b.dataset.i); });
})();
