/**
 * Interactive Hybrid Song Browser Web App for Telegram (Cloudflare Worker).
 * Searches Apple Music (iTunes), Deezer, and Instagram /ig_audio.
 * Deployed separately from `insta-reel-cron` as `insta-reel-audio`.
 * Required Worker secrets:
 *   - META_ACCESS_TOKEN
 *   - IG_USER_ID
 *   - PICKER_SECRET
 */

const GRAPH_VERSION = "v22.0";

function hexFromBuffer(buf) {
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function constantTimeEqual(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) {
    diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  }
  return diff === 0;
}

async function verifySignature(expStr, sigStr, secret) {
  if (!secret || !expStr || !sigStr) return false;
  const expNum = Number(expStr);
  if (!Number.isFinite(expNum) || expNum < Math.floor(Date.now() / 1000)) {
    return false;
  }
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey(
    "raw",
    enc.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const sigBuf = await crypto.subtle.sign("HMAC", key, enc.encode(String(expStr)));
  const expectedHex = hexFromBuffer(sigBuf);
  return constantTimeEqual(expectedHex.toLowerCase(), String(sigStr).trim().toLowerCase());
}

function extractAudioId(rawQuery) {
  const q = String(rawQuery || "").trim();
  const urlMatch = q.match(/instagram\.com\/(?:reels?\/)?audio\/(\d{8,22})/i);
  if (urlMatch) return urlMatch[1];
  if (/^\d{10,22}$/.test(q)) return q;
  return null;
}

function mapTrackItem(item, fallbackType = "original_sound") {
  const audioId = String(item.audio_id || item.id || "").trim();
  if (!audioId || !item.download_url) return null;
  const durationMs = Number(item.duration_in_ms || 0);
  if (durationMs < 8000) return null;
  return {
    audio_id: audioId,
    title: String(item.title || "Untitled Track"),
    artist: String(item.display_artist || "Unknown"),
    duration_ms: durationMs,
    audio_type: String(item.audio_type || fallbackType),
    preview_link:
      String(item.on_platform_audio_preview_link || "").trim() ||
      `https://www.instagram.com/reels/audio/${audioId}/`,
  };
}

async function fetchMetaTrackById(audioId, env) {
  const url = new URL(`https://graph.facebook.com/${GRAPH_VERSION}/${audioId}`);
  url.searchParams.set("user_id", env.IG_USER_ID);
  url.searchParams.set("access_token", env.META_ACCESS_TOKEN);
  const resp = await fetch(url.toString());
  if (!resp.ok) {
    return { error: `Meta lookup failed (${resp.status})`, raw: null };
  }
  const data = await resp.json();
  return { error: null, raw: data };
}

function cleanCatalogQuery(rawQuery) {
  const raw = String(rawQuery || "").trim();
  if (!raw) return "";
  const cleaned = raw
    .replace(/\b(slowed|reverb|lofi|lo[\s-]*fi|edit|edits|audio|status|version|ringtone|reprise)\b/gi, " ")
    .replace(/[^a-zA-Z0-9\s'&-]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  return cleaned || raw;
}

async function searchItunesAudio(query, country = "IN", limit = 10) {
  const cleanQ = cleanCatalogQuery(query);
  if (!cleanQ) return [];
  const storeCode = String(country || "IN").toUpperCase();
  const countriesToTry = storeCode === "IN" ? ["IN", "US"] : [storeCode];
  for (const cCode of countriesToTry) {
    try {
      const url = new URL("https://itunes.apple.com/search");
      url.searchParams.set("term", cleanQ);
      url.searchParams.set("media", "music");
      url.searchParams.set("entity", "song");
      url.searchParams.set("country", cCode);
      url.searchParams.set("limit", String(limit));
      const resp = await fetch(url.toString(), {
        headers: {
          "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
          "Accept": "application/json",
        },
      });
      if (!resp.ok) continue;
      const payload = await resp.json();
      const out = [];
      for (const item of payload.results || []) {
        const tid = String(item.trackId || "").trim();
        const previewUrl = String(item.previewUrl || "").trim();
        if (!tid || !previewUrl) continue;
        out.push({
          audio_id: `itunes_${tid}`,
          title: String(item.trackName || "Untitled Track"),
          artist: String(item.artistName || "Unknown"),
          duration_ms: 30000,
          audio_type: "itunes",
          preview_link: String(item.trackViewUrl || "").trim() || "",
        });
      }
      if (out.length > 0) return out;
    } catch {
      // try next store
    }
  }
  return [];
}

async function fetchItunesTrackById(numericId, country = "IN") {
  const storeCode = String(country || "IN").toUpperCase();
  const storefronts = [...new Set([storeCode, "US", ""])];
  for (const sf of storefronts) {
    try {
      const url = new URL("https://itunes.apple.com/lookup");
      url.searchParams.set("id", numericId);
      if (sf) url.searchParams.set("country", sf);
      const resp = await fetch(url.toString(), {
        headers: {
          "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
          "Accept": "application/json",
        },
      });
      if (!resp.ok) continue;
      const payload = await resp.json();
      const item = (payload.results || []).find((r) => r && r.previewUrl);
      if (item && item.previewUrl) {
        return { previewUrl: String(item.previewUrl), contentType: "audio/mp4" };
      }
    } catch {
      // try next storefront
    }
  }
  return null;
}

async function searchDeezerAudio(query, limit = 8) {
  const cleanQ = cleanCatalogQuery(query);
  if (!cleanQ) return [];
  try {
    const url = new URL("https://api.deezer.com/search");
    url.searchParams.set("q", cleanQ);
    url.searchParams.set("limit", String(limit));
    const resp = await fetch(url.toString());
    if (!resp.ok) return [];
    const payload = await resp.json();
    const out = [];
    for (const item of payload.data || []) {
      const id = String(item.id || "").trim();
      const previewUrl = String(item.preview || "").trim();
      if (!id || !previewUrl) continue;
      const artistName = (item.artist && item.artist.name) ? String(item.artist.name) : "Unknown";
      out.push({
        audio_id: `deezer_${id}`,
        title: String(item.title || "Untitled Track"),
        artist: artistName,
        duration_ms: 30000,
        audio_type: "deezer",
        preview_link: String(item.link || "").trim() || "",
      });
    }
    return out;
  } catch {
    return [];
  }
}

async function fetchDeezerTrackById(numericId) {
  try {
    const resp = await fetch(`https://api.deezer.com/track/${encodeURIComponent(numericId)}`);
    if (!resp.ok) return null;
    const item = await resp.json();
    if (item && item.preview) {
      return { previewUrl: String(item.preview), contentType: "audio/mpeg" };
    }
  } catch {
    return null;
  }
  return null;
}

async function searchMetaAudio(query, env) {
  const directId = extractAudioId(query);
  if (directId) {
    const res = await fetchMetaTrackById(directId, env);
    if (res.raw) {
      const mapped = mapTrackItem(res.raw, "original_sound");
      return mapped ? [mapped] : [];
    }
    return [];
  }

  if (!env.META_ACCESS_TOKEN || !env.IG_USER_ID) {
    return [];
  }

  const byId = new Map();
  for (const audioType of ["original_sound", "music"]) {
    if (audioType === "music" && byId.size >= 6) break;
    const url = new URL(`https://graph.facebook.com/${GRAPH_VERSION}/ig_audio`);
    url.searchParams.set("audio_type", audioType);
    url.searchParams.set("search_query", query);
    url.searchParams.set("user_id", env.IG_USER_ID);
    url.searchParams.set("access_token", env.META_ACCESS_TOKEN);

    const resp = await fetch(url.toString());
    if (!resp.ok) continue;
    const payload = await resp.json();
    for (const item of payload.audio || []) {
      const mapped = mapTrackItem(item, audioType);
      if (mapped && !byId.has(mapped.audio_id)) {
        byId.set(mapped.audio_id, mapped);
      }
      if (byId.size >= 15) break;
    }
  }
  return [...byId.values()];
}

async function searchAllAudio(query, sourceFilter, env) {
  const directId = extractAudioId(query);
  if (directId) {
    return searchMetaAudio(query, env);
  }
  const src = String(sourceFilter || "all").toLowerCase();
  if (src === "itunes") {
    return [];
  }
  const tasks = [];
  if (src === "all" || src === "deezer") {
    tasks.push(searchDeezerAudio(query, src === "deezer" ? 12 : 10));
  } else {
    tasks.push(Promise.resolve([]));
  }
  if (src === "all" || src === "ig") {
    tasks.push(searchMetaAudio(query, env));
  } else {
    tasks.push(Promise.resolve([]));
  }

  const settled = await Promise.allSettled(tasks);
  const lists = settled.map((r) => (r.status === "fulfilled" && Array.isArray(r.value) ? r.value : []));
  const byId = new Map();
  const maxLen = Math.max(...lists.map((l) => l.length), 0);
  for (let i = 0; i < maxLen; i++) {
    for (const list of lists) {
      const item = list[i];
      if (item && !byId.has(item.audio_id)) {
        byId.set(item.audio_id, item);
      }
    }
  }
  return [...byId.values()].slice(0, 24);
}

function renderPickerHtml({ exp, sig, initialQuery, quoteText }) {
  const bootstrapJson = JSON.stringify({
    exp: String(exp || ""),
    sig: String(sig || ""),
    initialQuery: String(initialQuery || ""),
    quoteText: String(quoteText || ""),
  }).replace(/</g, "\\u003c");

  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no" />
<title>Song Browser (All Music)</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
  :root {
    --bg: #0c0e14;
    --card: #161a24;
    --border: #262c3d;
    --text: #f3f5f9;
    --muted: #98a2b8;
    --accent: #e1306c;
    --accent2: #f77737;
    --green: #22c55e;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    padding: 14px 14px 28px;
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }
  .header {
    background: linear-gradient(135deg, rgba(225,48,108,0.16), rgba(247,119,55,0.10));
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 12px 14px;
    margin-bottom: 12px;
  }
  .title { font-size: 16px; font-weight: 700; margin: 0 0 4px; }
  .quote-preview {
    font-size: 13px;
    color: #d6dce8;
    line-height: 1.35;
    margin: 0;
    opacity: 0.92;
  }
  .search-row {
    display: flex;
    gap: 8px;
    margin-bottom: 10px;
  }
  .search-input {
    flex: 1;
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    color: var(--text);
    padding: 11px 12px;
    font-size: 14px;
    outline: none;
  }
  .search-input:focus { border-color: var(--accent); }
  .search-btn {
    background: linear-gradient(135deg, var(--accent), var(--accent2));
    color: #fff;
    border: none;
    border-radius: 12px;
    padding: 0 16px;
    font-weight: 700;
    font-size: 14px;
    cursor: pointer;
  }
  .chips {
    display: flex;
    gap: 6px;
    overflow-x: auto;
    padding-bottom: 8px;
    margin-bottom: 10px;
    scrollbar-width: none;
  }
  .chips::-webkit-scrollbar { display: none; }
  .chip {
    white-space: nowrap;
    background: var(--card);
    border: 1px solid var(--border);
    color: #dbe2f0;
    border-radius: 999px;
    padding: 6px 12px;
    font-size: 12px;
    cursor: pointer;
  }
  .chip:active, .chip.active { border-color: var(--accent); color: #fff; background: rgba(225,48,108,0.18); }
  .src-tabs {
    display: flex;
    gap: 6px;
    margin-bottom: 10px;
  }
  .src-tab {
    background: var(--card);
    border: 1px solid var(--border);
    color: var(--muted);
    border-radius: 10px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }
  .src-tab.active {
    border-color: var(--accent);
    color: #fff;
    background: rgba(225,48,108,0.18);
  }
  .status {
    font-size: 13px;
    color: var(--muted);
    margin: 6px 2px 12px;
  }
  .track-list {
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 12px;
  }
  .card-top {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
  }
  .track-name { font-size: 14px; font-weight: 700; line-height: 1.3; }
  .track-meta { font-size: 12px; color: var(--muted); margin-top: 3px; }
  .badge {
    font-size: 10px;
    font-weight: 700;
    padding: 3px 7px;
    border-radius: 6px;
    background: rgba(255,255,255,0.08);
    color: #cbd5e1;
    white-space: nowrap;
  }
  .player-row {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-top: 10px;
  }
  .play-btn {
    width: 36px;
    height: 36px;
    border-radius: 50%;
    border: none;
    background: #283044;
    color: #fff;
    font-size: 14px;
    cursor: pointer;
    flex-shrink: 0;
  }
  .scrubber {
    flex: 1;
    accent-color: var(--accent);
  }
  .time-lbl {
    font-size: 11px;
    color: var(--muted);
    min-width: 68px;
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
  .actions {
    display: flex;
    gap: 8px;
    margin-top: 10px;
  }
  .use-btn {
    flex: 1;
    border: none;
    border-radius: 10px;
    padding: 9px 10px;
    font-weight: 700;
    font-size: 13px;
    cursor: pointer;
    background: var(--green);
    color: #07130b;
  }
  .use-ts-btn {
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 9px 11px;
    font-weight: 600;
    font-size: 12px;
    cursor: pointer;
    background: #202636;
    color: #f8fafc;
    display: none;
  }
</style>
</head>
<body>
  <div class="header">
    <div class="title">🎧 Song Browser (All Music)</div>
    <p id="quotePreview" class="quote-preview"></p>
  </div>

  <div class="search-row">
    <input id="searchInput" class="search-input" type="search" placeholder="Search ANY song, artist, or paste IG audio link..." />
    <button id="searchBtn" class="search-btn">Search</button>
  </div>

  <div id="sourceTabs" class="src-tabs">
    <button class="src-tab active" type="button" data-src="all">All</button>
    <button class="src-tab" type="button" data-src="itunes">🍎 Apple Music</button>
    <button class="src-tab" type="button" data-src="deezer">🎧 Deezer</button>
    <button class="src-tab" type="button" data-src="ig">✨ IG Audio</button>
  </div>

  <div id="chips" class="chips"></div>
  <div id="status" class="status">Search ANY song on Apple Music, Deezer &amp; IG, or tap a vibe chip below.</div>
  <div id="trackList" class="track-list"></div>

  <script>
    const BOOT = ${bootstrapJson};
    const tg = (window.Telegram && window.Telegram.WebApp) ? window.Telegram.WebApp : null;
    if (tg) {
      tg.ready();
      tg.expand();
    }

    const quoteEl = document.getElementById("quotePreview");
    quoteEl.textContent = BOOT.quoteText ? ('Quote: "' + BOOT.quoteText + '"') : "Pick any Instagram Reel track to send back to your bot.";

    const QUICK_CHIPS = [
      "Anuv Jain",
      "Aditya Rikhari",
      "Choo Lo",
      "Prateek Kuhad",
      "Safarnama slowed",
      "The Night We Met",
      "Cigarettes After Sex",
      "Shubh slowed"
    ];
    const chipsEl = document.getElementById("chips");
    QUICK_CHIPS.forEach((label) => {
      const btn = document.createElement("button");
      btn.className = "chip";
      btn.type = "button";
      btn.textContent = label;
      btn.addEventListener("click", () => {
        searchInput.value = label;
        runSearch(label);
      });
      chipsEl.appendChild(btn);
    });

    const searchInput = document.getElementById("searchInput");
    const searchBtn = document.getElementById("searchBtn");
    const statusEl = document.getElementById("status");
    const trackListEl = document.getElementById("trackList");

    let activeAudio = null;
    let activePlayBtn = null;
    let activeSource = "all";

    document.querySelectorAll("#sourceTabs .src-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("#sourceTabs .src-tab").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeSource = btn.getAttribute("data-src") || "all";
        if (searchInput.value.trim()) {
          runSearch(searchInput.value);
        }
      });
    });

    function fmtSec(sec) {
      const s = Math.max(0, Math.floor(sec || 0));
      const m = Math.floor(s / 60);
      const r = s % 60;
      return m + ":" + String(r).padStart(2, "0");
    }

    function sendSelection(track, startSec) {
      const payload = JSON.stringify({
        audio_id: track.audio_id,
        title: track.title,
        artist: track.artist,
        preview_url: track.direct_stream_url || "",
        start_sec: startSec
      });
      if (tg && tg.sendData) {
        tg.sendData(payload);
        return;
      }
      const igUrl = track.preview_link || ("https://www.instagram.com/reels/audio/" + track.audio_id + "/");
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(igUrl).catch(() => {});
      }
      statusEl.textContent = "Opened outside Telegram Mini App — copied link: " + igUrl;
    }

    function renderTracks(tracks) {
      trackListEl.innerHTML = "";
      if (!tracks.length) {
        statusEl.textContent = "No downloadable tracks found. Try another keyword or switch source tab.";
        return;
      }
      statusEl.textContent = "Found " + tracks.length + " tracks. Tap ▶ to listen, then choose Use Song.";

      tracks.forEach((track) => {
        const durSec = Math.max(8, Math.round((track.duration_ms || 0) / 1000));
        const card = document.createElement("div");
        card.className = "card";

        const top = document.createElement("div");
        top.className = "card-top";
        const info = document.createElement("div");
        const nameEl = document.createElement("div");
        nameEl.className = "track-name";
        nameEl.textContent = track.title;
        const metaEl = document.createElement("div");
        metaEl.className = "track-meta";
        metaEl.textContent = (track.artist || "Unknown") + " • " + fmtSec(durSec);
        info.appendChild(nameEl);
        info.appendChild(metaEl);

        const badgeEl = document.createElement("span");
        badgeEl.className = "badge";
        if (track.audio_type === "itunes") {
          badgeEl.textContent = "🍎 Apple Music";
        } else if (track.audio_type === "deezer") {
          badgeEl.textContent = "🎧 Deezer";
        } else if (track.audio_type === "music") {
          badgeEl.textContent = "IG Music";
        } else {
          badgeEl.textContent = "IG Original";
        }
        top.appendChild(info);
        top.appendChild(badgeEl);
        card.appendChild(top);

        const audio = document.createElement("audio");
        audio.preload = "none";
        audio.src = track.direct_stream_url
          ? track.direct_stream_url
          : (
              "/api/stream?id=" + encodeURIComponent(track.audio_id) +
              "&exp=" + encodeURIComponent(BOOT.exp) +
              "&sig=" + encodeURIComponent(BOOT.sig)
            );

        const playerRow = document.createElement("div");
        playerRow.className = "player-row";
        const playBtn = document.createElement("button");
        playBtn.className = "play-btn";
        playBtn.type = "button";
        playBtn.textContent = "▶";
        const scrubber = document.createElement("input");
        scrubber.className = "scrubber";
        scrubber.type = "range";
        scrubber.min = "0";
        scrubber.max = String(durSec);
        scrubber.value = "0";
        const timeLbl = document.createElement("span");
        timeLbl.className = "time-lbl";
        timeLbl.textContent = "0:00 / " + fmtSec(durSec);

        playerRow.appendChild(playBtn);
        playerRow.appendChild(scrubber);
        playerRow.appendChild(timeLbl);
        card.appendChild(playerRow);

        const actions = document.createElement("div");
        actions.className = "actions";
        const useBtn = document.createElement("button");
        useBtn.className = "use-btn";
        useBtn.type = "button";
        useBtn.textContent = "✓ Use Song (AI Chorus)";
        const useTsBtn = document.createElement("button");
        useTsBtn.className = "use-ts-btn";
        useTsBtn.type = "button";
        useTsBtn.textContent = "⏱ Use from 0s";

        useBtn.addEventListener("click", () => sendSelection(track, -1));
        useTsBtn.addEventListener("click", () => sendSelection(track, Math.floor(audio.currentTime || 0)));
        actions.appendChild(useBtn);
        actions.appendChild(useTsBtn);
        card.appendChild(actions);

        playBtn.addEventListener("click", () => {
          if (activeAudio && activeAudio !== audio) {
            activeAudio.pause();
            if (activePlayBtn) activePlayBtn.textContent = "▶";
          }
          if (audio.paused) {
            audio.play().then(() => {
              playBtn.textContent = "⏸";
              activeAudio = audio;
              activePlayBtn = playBtn;
            }).catch(() => {
              statusEl.textContent = "Tap play again or pick directly if stream is buffering.";
            });
          } else {
            audio.pause();
            playBtn.textContent = "▶";
          }
        });

        audio.addEventListener("loadedmetadata", () => {
          if (Number.isFinite(audio.duration) && audio.duration > 1) {
            scrubber.max = String(Math.floor(audio.duration));
            timeLbl.textContent = fmtSec(audio.currentTime) + " / " + fmtSec(audio.duration);
          }
        });

        audio.addEventListener("timeupdate", () => {
          const total = Number.isFinite(audio.duration) && audio.duration > 1 ? audio.duration : durSec;
          const cur = Math.floor(audio.currentTime || 0);
          scrubber.value = String(cur);
          timeLbl.textContent = fmtSec(cur) + " / " + fmtSec(total);
          if (cur >= 1) {
            useTsBtn.style.display = "inline-block";
            useTsBtn.textContent = "⏱ Use from " + cur + "s";
          }
        });

        audio.addEventListener("ended", () => {
          playBtn.textContent = "▶";
        });

        scrubber.addEventListener("input", () => {
          const target = Number(scrubber.value || 0);
          audio.currentTime = target;
          if (target >= 1) {
            useTsBtn.style.display = "inline-block";
            useTsBtn.textContent = "⏱ Use from " + Math.floor(target) + "s";
          }
        });

        trackListEl.appendChild(card);
      });
    }

    function cleanCatalogQueryClient(rawQuery) {
      const raw = String(rawQuery || "").trim();
      if (!raw) return "";
      const cleaned = raw
        .replace(/\\b(slowed|reverb|lofi|lo[\\s-]*fi|edit|edits|audio|status|version|ringtone|reprise)\\b/gi, " ")
        .replace(/[^a-zA-Z0-9\\s'&-]/g, " ")
        .replace(/\\s+/g, " ")
        .trim();
      return cleaned || raw;
    }

    async function clientSearchItunes(query) {
      const cleanQ = cleanCatalogQueryClient(query);
      if (!cleanQ) return [];
      for (const cCode of ["IN", "US"]) {
        try {
          const url = new URL("https://itunes.apple.com/search");
          url.searchParams.set("term", cleanQ);
          url.searchParams.set("media", "music");
          url.searchParams.set("entity", "song");
          url.searchParams.set("country", cCode);
          url.searchParams.set("limit", "10");
          const resp = await fetch(url.toString());
          if (!resp.ok) continue;
          const payload = await resp.json();
          const out = [];
          for (const item of payload.results || []) {
            const tid = String(item.trackId || "").trim();
            const previewUrl = String(item.previewUrl || "").trim();
            if (!tid || !previewUrl) continue;
            out.push({
              audio_id: "itunes_" + tid,
              title: String(item.trackName || "Untitled Track"),
              artist: String(item.artistName || "Unknown"),
              duration_ms: 30000,
              audio_type: "itunes",
              direct_stream_url: previewUrl,
              preview_link: String(item.trackViewUrl || "").trim() || "",
            });
          }
          if (out.length > 0) return out;
        } catch (err) {
          // try next country or fall back to server tracks
        }
      }
      return [];
    }

    function interleaveTracks(lists, limit) {
      const byId = new Map();
      const maxLen = Math.max(...lists.map((l) => l.length), 0);
      for (let i = 0; i < maxLen; i++) {
        for (const list of lists) {
          const item = list[i];
          if (item && !byId.has(item.audio_id)) {
            byId.set(item.audio_id, item);
            if (byId.size >= limit) return [...byId.values()];
          }
        }
      }
      return [...byId.values()];
    }

    async function runSearch(query) {
      const q = String(query || "").trim();
      if (!q) return;
      if (activeAudio) {
        activeAudio.pause();
        if (activePlayBtn) activePlayBtn.textContent = "▶";
      }
      statusEl.textContent = 'Searching Apple Music, Deezer & IG for "' + q + '"...';
      try {
        if (activeSource === "itunes") {
          const itTracks = await clientSearchItunes(q);
          renderTracks(itTracks);
          return;
        }
        const serverPromise = fetch(
          "/api/search?q=" + encodeURIComponent(q) +
          "&source=" + encodeURIComponent(activeSource) +
          "&exp=" + encodeURIComponent(BOOT.exp) +
          "&sig=" + encodeURIComponent(BOOT.sig)
        );
        if (activeSource === "all") {
          const [itSettled, srvSettled] = await Promise.allSettled([
            clientSearchItunes(q),
            serverPromise,
          ]);
          const itTracks = itSettled.status === "fulfilled" ? itSettled.value : [];
          let srvTracks = [];
          let srvStatus = 200;
          if (srvSettled.status === "fulfilled") {
            srvStatus = srvSettled.value.status;
            if (srvSettled.value.ok) {
              const data = await srvSettled.value.json();
              srvTracks = data.tracks || [];
            }
          }
          if (!itTracks.length && srvStatus === 403) {
            statusEl.textContent = "Session expired or search failed (" + srvStatus + "). Reopen from Telegram.";
            return;
          }
          renderTracks(interleaveTracks([itTracks, srvTracks], 24));
          return;
        }
        const res = await serverPromise;
        if (!res.ok) {
          statusEl.textContent = "Session expired or search failed (" + res.status + "). Reopen from Telegram.";
          return;
        }
        const data = await res.json();
        renderTracks(data.tracks || []);
      } catch (err) {
        statusEl.textContent = "Network error searching audio.";
      }
    }

    searchBtn.addEventListener("click", () => runSearch(searchInput.value));
    searchInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        runSearch(searchInput.value);
      }
    });

    if (BOOT.initialQuery) {
      searchInput.value = BOOT.initialQuery;
      runSearch(BOOT.initialQuery);
    }
  </script>
</body>
</html>`;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname;

    if (path === "/health" || path === "/") {
      return Response.json({ service: "insta-reel-audio", status: "ok" });
    }

    const exp = url.searchParams.get("exp") || "";
    const sig = url.searchParams.get("sig") || "";
    const valid = await verifySignature(exp, sig, env.PICKER_SECRET);
    if (!valid) {
      if (path === "/song-picker") {
        return new Response(
          "<html><body style='background:#0c0e14;color:#f3f5f9;font-family:sans-serif;padding:24px'><h3>Link Expired</h3><p>Please tap <b>Open IG Song Browser</b> again in Telegram.</p></body></html>",
          { status: 403, headers: { "content-type": "text/html; charset=utf-8" } }
        );
      }
      return Response.json({ error: "Invalid or expired signature" }, { status: 403 });
    }

    if (path === "/song-picker") {
      const html = renderPickerHtml({
        exp,
        sig,
        initialQuery: url.searchParams.get("q") || "",
        quoteText: url.searchParams.get("quote") || "",
      });
      return new Response(html, {
        status: 200,
        headers: {
          "content-type": "text/html; charset=utf-8",
          "cache-control": "no-store",
        },
      });
    }

    if (path === "/api/search") {
      const q = (url.searchParams.get("q") || "").trim();
      const source = (url.searchParams.get("source") || "all").trim();
      if (!q) {
        return Response.json({ tracks: [] });
      }
      const tracks = await searchAllAudio(q, source, env);
      return Response.json({ tracks }, { headers: { "cache-control": "no-store" } });
    }

    if (path === "/api/stream") {
      const id = (url.searchParams.get("id") || "").trim();
      let dlUrl = "";
      let defaultContentType = "audio/mp4";

      const itunesMatch = id.match(/^itunes_(\d+)$/);
      const deezerMatch = id.match(/^deezer_(\d+)$/);
      if (itunesMatch) {
        const resolved = await fetchItunesTrackById(itunesMatch[1], "IN");
        if (resolved) {
          dlUrl = resolved.previewUrl;
          defaultContentType = resolved.contentType;
        }
      } else if (deezerMatch) {
        const resolved = await fetchDeezerTrackById(deezerMatch[1]);
        if (resolved) {
          dlUrl = resolved.previewUrl;
          defaultContentType = resolved.contentType;
        }
      } else if (/^\d{8,22}$/.test(id)) {
        const metaRes = await fetchMetaTrackById(id, env);
        dlUrl = metaRes.raw && metaRes.raw.download_url ? String(metaRes.raw.download_url) : "";
      } else {
        return Response.json({ error: "Invalid audio id" }, { status: 400 });
      }

      if (!dlUrl) {
        return Response.json({ error: "Stream not available" }, { status: 404 });
      }
      const fwdHeaders = {};
      const rangeHeader = request.headers.get("range");
      if (rangeHeader) fwdHeaders.Range = rangeHeader;
      const audioResp = await fetch(dlUrl, { headers: fwdHeaders });
      const outHeaders = new Headers();
      outHeaders.set("content-type", audioResp.headers.get("content-type") || defaultContentType);
      const contentLen = audioResp.headers.get("content-length");
      if (contentLen) outHeaders.set("content-length", contentLen);
      const contentRange = audioResp.headers.get("content-range");
      if (contentRange) outHeaders.set("content-range", contentRange);
      outHeaders.set("accept-ranges", "bytes");
      outHeaders.set("cache-control", "private, max-age=300");
      return new Response(audioResp.body, {
        status: audioResp.status,
        headers: outHeaders,
      });
    }

    return Response.json({ error: "Not found" }, { status: 404 });
  },
};
