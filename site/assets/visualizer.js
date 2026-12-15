// Play-driven visualizer for the Mixcloud player.
// Browsers do not let a page read audio from another site's player, so this does not
// analyse the sound: Mixcloud's widget API tells us when a mix plays, pauses and where it is,
// and the bars are animated to a tempo guessed from the mix's genre tags.
(() => {
  const canvas = document.getElementById("viz");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const css = getComputedStyle(document.documentElement);
  const A = css.getPropertyValue("--accent").trim() || "#ff3d7f";
  const B = css.getPropertyValue("--accent-2").trim() || "#33d6ff";

  let attempt = null, bpm = 124, playing = false, level = 0, pos = 0, posAt = 0, widget = null, raf = 0, last = 0;
  const N = 48;
  const bars = new Float32Array(N);
  const seed = Array.from({ length: N }, (_, i) => Math.sin(i * 12.9898) * 43758.5453 % 1);

  // tempo from the mix's tags: slow genres get a hip hop tempo, the rest a house tempo
  function tempoFor(tags) {
    const t = (tags || []).join(" ").toLowerCase();
    if (/hip ?hop|r&b|rnb|trap|reggae|dancehall|slow|chill|opm|wedding/.test(t)) return 96;
    if (/moombah|latin|reggaeton/.test(t)) return 104;
    if (/dubstep|drum|dnb/.test(t)) return 140;
    if (/electro|big room|festival|edm|progressive/.test(t)) return 128;
    return 124;
  }

  function size() {
    const r = canvas.getBoundingClientRect();
    const d = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.max(1, Math.round(r.width * d));
    canvas.height = Math.max(1, Math.round(r.height * d));
  }
  addEventListener("resize", size);

  function now() { return playing ? pos + (performance.now() - posAt) / 1000 : pos; }

  function frame(t) {
    raf = 0;
    const dt = Math.min(0.05, (t - last) / 1000 || 0.016);
    last = t;
    level += ((playing ? 1 : 0) - level) * Math.min(1, dt * (playing ? 4 : 2.5));
    const beat = (now() * bpm) / 60;
    const ph = beat % 1;
    const kick = Math.exp(-ph * 6);                       // every beat
    const hat = Math.exp(-((beat + 0.5) % 1) * 10);       // off-beats
    const bar = Math.floor(beat / 4);
    const swell = 0.75 + 0.25 * Math.sin(bar * 1.7);      // phrase-to-phrase variation
    const motion = calm.matches ? 0.25 : 1;

    for (let i = 0; i < N; i++) {
      const f = i / (N - 1);                              // 0 = bass (centre), 1 = treble (edges)
      const wob = 0.5 + 0.5 * Math.sin(beat * Math.PI * (0.5 + seed[i] * 1.5) + seed[i] * 9);
      let v = (1 - f) ** 1.6 * (0.35 + 0.65 * kick)      // bass follows the kick
        + f ** 1.2 * 0.55 * (0.4 + 0.6 * hat)             // highs follow the hats
        + 0.35 * wob * (0.6 + 0.4 * swell);               // mids move around
      v = Math.min(1, v * 0.8) * level * (0.35 + 0.65 * motion) + 0.04;
      bars[i] += (v - bars[i]) * Math.min(1, dt * (v > bars[i] ? 22 : 7));
    }
    draw(kick);
    if (level > 0.01 || playing) raf = requestAnimationFrame(frame);
  }

  function draw(kick) {
    const w = canvas.width, h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    const mid = w / 2, gap = Math.max(1, w / (N * 2) * 0.28), bw = w / (N * 2) - gap;
    const g = ctx.createLinearGradient(0, h, 0, 0);
    g.addColorStop(0, A); g.addColorStop(1, B);
    // soft glow on the kick
    const glow = ctx.createRadialGradient(mid, h, 0, mid, h, w * 0.45);
    glow.addColorStop(0, `rgba(255, 61, 127, ${0.22 * kick * level})`);
    glow.addColorStop(1, "rgba(255, 61, 127, 0)");
    ctx.fillStyle = glow; ctx.fillRect(0, 0, w, h);
    ctx.fillStyle = g;
    for (let i = 0; i < N; i++) {
      const bh = Math.max(2, bars[i] * h * 0.96);
      const x = i * (bw + gap);
      const r = Math.min(bw / 2, 4);
      round(mid + x + gap / 2, h - bh, bw, bh, r);
      round(mid - x - bw - gap / 2, h - bh, bw, bh, r);
    }
  }
  function round(x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x, y + h); ctx.lineTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.lineTo(x + w - r, y); ctx.quadraticCurveTo(x + w, y, x + w, y + r); ctx.lineTo(x + w, y + h);
    ctx.fill();
  }

  function kickoff() { if (!raf) { last = performance.now(); raf = requestAnimationFrame(frame); } }
  function setPlaying(on) {
    pos = now(); posAt = performance.now();
    playing = on;
    document.body.classList.toggle("is-playing", on);
    document.documentElement.style.setProperty("--beat", (60 / bpm).toFixed(3) + "s");
    kickoff();
  }

  // Mixcloud widget API (loaded once, on demand)
  let api;
  function loadApi() {
    api = api || new Promise((ok, fail) => {
      const s = document.createElement("script");
      s.src = "https://widget.mixcloud.com/media/js/widgetApi.js";
      s.onload = () => ok(window.Mixcloud);
      s.onerror = fail;
      document.head.appendChild(s);
    });
    return api;
  }

  window.DJViz = {
    get widget() { return widget; },   // the live Mixcloud widget (one per player iframe)
    attach(iframe, tags) {
      bpm = tempoFor(tags);
      playing = false; pos = 0; posAt = performance.now();
      document.body.classList.remove("is-playing");
      size(); kickoff();
      // The widget API talks to the player's own window, which exists only once the iframe has
      // loaded: connect on the iframe's load event (attach runs right after it is inserted).
      const token = { connected: false };
      attempt = token;
      const connect = (Mixcloud) => {
        const w = Mixcloud.PlayerWidget(iframe);
        return w.ready.then(() => {
          // ignore a player that a newer mix replaced, and any later answer once one has connected
          if (attempt !== token || !iframe.isConnected || token.connected) return;
          token.connected = true;
          widget = w;
          w.events.play.on(() => widget === w && setPlaying(true));
          w.events.pause.on(() => widget === w && setPlaying(false));
          w.events.ended.on(() => widget === w && setPlaying(false));
          w.events.buffering.on(() => widget === w && setPlaying(false));
          w.events.progress.on((p) => { if (widget === w) { pos = p; posAt = performance.now(); if (!playing) setPlaying(true); } });
          // Events can go missing when the handshake took several tries, so also ask the player
          // twice a second whether it is playing and where it is.
          const poll = () => {
            if (attempt !== token || !iframe.isConnected || widget !== w) return;
            const timeout = new Promise((r) => setTimeout(() => r([null, null]), 2000));
            Promise.race([Promise.all([w.getIsPaused(), w.getPosition()]), timeout]).then(([paused, p]) => {
              if (attempt !== token || paused === null) return;
              if (typeof p === "number") { pos = p; posAt = performance.now(); }
              if (paused === playing) setPlaying(!paused);
            }).catch(() => {}).finally(() => setTimeout(poll, 500));
          };
          poll();
        });
      };
      // The API asks the player once; if the player's app has not started yet the question is lost,
      // so ask again every second until it answers (up to 15 s).
      widget = null;
      const tryConnect = (Mixcloud, n) => {
        if (attempt !== token || !iframe.isConnected || n > 15) return;
        connect(Mixcloud);
        setTimeout(() => { if (!token.connected) tryConnect(Mixcloud, n + 1); }, 1000);
      };
      iframe.addEventListener("load", () => {
        loadApi().then((Mixcloud) => tryConnect(Mixcloud, 1)).catch(() => {});  // no API: bars rest
      }, { once: true });
    },
  };
  loadApi().catch(() => {});  // fetch early so the first player connects without a reload
  size(); draw(0);
})();
