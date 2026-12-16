// Mixcloud mixes, loaded live from the public Mixcloud API.
(() => {
  const USER = "djjasonclark";
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const PAGE = 12;
  let mixes = [], tag = null, shown = PAGE, current = null;

  const tidy = (name) => name.trim().replace(/^DJ Jason Clark\s*(?:-|X|Live Set)?\s*/i, "").replace(/^@\s*/, "@ ") || name.trim();
  const date = (iso) => new Date(iso).toLocaleDateString("en-US", { month: "short", year: "numeric" });
  const normTag = (t) => t.replace(/^00's$/i, "00s").replace(/^top ?40$/i, "Top 40").replace(/^dance-?pop$/i, "Dance-pop")
    .replace(/^house music$/i, "House").replace(/^rnb\/hip hop$/i, "Hip Hop");

  async function load() {
    let url = `https://api.mixcloud.com/${USER}/cloudcasts/?limit=100`;
    for (let i = 0; url && i < 5; i++) {
      const r = await fetch(url);
      if (!r.ok) throw new Error(r.status);
      const d = await r.json();
      mixes.push(...d.data);
      url = d.paging && d.paging.next;
    }
    mixes.forEach((m) => { m.tagNames = [...new Set((m.tags || []).map((t) => normTag(t.name)))]; });
    const count = $("#about-stats dd");
    if (count) count.textContent = mixes.length;
  }

  const mobile = matchMedia("(max-width: 820px)");

  function play(m, autoplay) {
    current = m.key;
    const feed = encodeURIComponent(m.key);
    const mini = mobile.matches ? "&mini=1" : "";
    $("#player").innerHTML = `<iframe title="${esc(m.name)}" src="https://player-widget.mixcloud.com/widget/iframe/?hide_cover=1&light=0${mini}${autoplay ? "&autoplay=1" : ""}&feed=${feed}" allow="autoplay; encrypted-media"></iframe>`;
    document.body.classList.add("has-player");
    if (window.DJViz) window.DJViz.attach($("#player iframe"), m.tagNames || (m.tags || []).map((t) => t.name));
    document.querySelectorAll(".mix").forEach((b) => b.setAttribute("aria-current", b.dataset.key === current ? "true" : "false"));
  }

  function renderTags() {
    const counts = new Map();
    mixes.forEach((m) => m.tagNames.forEach((t) => counts.set(t, (counts.get(t) || 0) + 1)));
    const top = [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 10).map((x) => x[0]);
    $("#mix-tags").innerHTML = [`<button aria-pressed="true" data-tag="">All</button>`,
      ...top.map((t) => `<button aria-pressed="false" data-tag="${esc(t)}">${esc(t)}</button>`)].join("");
    $("#mix-tags").addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      document.querySelectorAll("#mix-tags button").forEach((x) => x.setAttribute("aria-pressed", "false"));
      b.setAttribute("aria-pressed", "true");
      tag = b.dataset.tag || null;
      shown = PAGE;
      renderGrid();
    });
  }

  function renderGrid() {
    const list = tag ? mixes.filter((m) => m.tagNames.includes(tag)) : mixes;
    $("#mix-grid").innerHTML = list.slice(0, shown).map((m) => `
      <button class="mix" data-key="${esc(m.key)}" aria-current="${m.key === current}">
        <img loading="lazy" alt="" src="${esc((m.pictures && (m.pictures.large || m.pictures.medium)) || "")}">
        <span class="meta"><strong>${esc(tidy(m.name))}</strong>
        <small>${date(m.created_time)}${m.play_count ? ` · ${m.play_count.toLocaleString("en-US")} plays` : ""}</small>
        <small>${esc(m.tagNames.slice(0, 3).join(" · "))}</small></span>
      </button>`).join("");
    $("#mix-more").hidden = list.length <= shown;
  }

  $("#mix-grid").addEventListener("click", (e) => {
    const b = e.target.closest(".mix");
    if (!b) return;
    const m = mixes.find((x) => x.key === b.dataset.key);
    if (!m) return;
    play(m, true);
    if (!mobile.matches) $("#player").scrollIntoView({ behavior: "smooth", block: "center" });
  });
  // Switch between the full and docked mini player when the screen size changes.
  mobile.addEventListener("change", () => { const m = mixes.find((x) => x.key === current); if (m) play(m, false); });
  $("#mix-more").addEventListener("click", () => { shown += PAGE; renderGrid(); });
  // hooks for the site-wide search (search.js)
  window.DJMixes = {
    list: () => mixes,
    tidy,
    play(key) {
      const m = mixes.find((x) => x.key === key);
      if (!m) return;
      play(m, true);
      $("#player").scrollIntoView({ behavior: "smooth", block: "center" });
    },
  };

  load().then(() => {
    if (!mixes.length) throw new Error("no mixes");
    play(mixes[0]);
    renderTags();
    renderGrid();
  }).catch(() => {
    $("#mix-grid").innerHTML = `<p class="empty">Listen on <a href="https://www.mixcloud.com/${USER}/" target="_blank" rel="noopener">Mixcloud</a>.</p>`;
  });
})();
