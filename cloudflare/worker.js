/**
 * Free Cloudflare Worker Cron Trigger + Interactive Telegram Command Hub for Autonomous Reels & YouTube.
 * Uses 2 Cloudflare cron triggers (`7,17,37,47 * * * *` and `41 17 * * SUN`) to dispatch exact IST times:
 *   RealSarcastic (`auto_reels.yml`, 5x daily: 3 Funny/Sarcastic 2D + 2 Emotional/Moral 2D + Sun Insights):
 *     - 02:47 UTC -> 08:17 IST (slot_morning    -> 2D Funny/Sarcastic #1)
 *     - 07:07 UTC -> 12:37 IST (slot_afternoon  -> 2D Emotional/Moral #1)
 *     - 11:37 UTC -> 17:07 IST (slot_evening    -> 2D Funny/Sarcastic #2)
 *     - 15:07 UTC -> 20:37 IST (slot_night      -> 2D Emotional/Moral #2)
 *     - 17:07 UTC -> 22:37 IST (slot_late_night -> 2D Funny/Sarcastic #3)
 *     - 17:41 UTC SUN -> Sun 23:11 IST (insights)
 *   Education Reels (`education_reels.yml`, 5x daily round-robin across all categories; replaced Cars/Bikes):
 *     - 04:17 UTC -> 09:47 IST (Education Reel #1)
 *     - 08:17 UTC -> 13:47 IST (Education Reel #2)
 *     - 10:47 UTC -> 16:17 IST (Education Reel #3)
 *     - 14:17 UTC -> 19:47 IST (Education Reel #4)
 *     - 16:37 UTC -> 22:07 IST (Education Reel #5)
 *   Katha Noir (`stories_reels.yml`, 4x daily: 3 Biographies + 1 Documentary from Real Stories):
 *     - 05:07 UTC -> 10:37 IST (Biography #1)
 *     - 09:47 UTC -> 15:17 IST (Biography #2)
 *     - 12:37 UTC -> 18:07 IST (Documentary #1)
 *     - 16:07 UTC -> 21:37 IST (Biography #3)
 *   Untold Real YouTube (`youtube_upload.yml`, 4x daily within free 10k API quota):
 *     - 05:37 UTC -> 11:07 IST (Short #1 — Real Stories)
 *     - 09:07 UTC -> 14:37 IST (Biopic #1 — 1080p Long-Form)
 *     - 13:17 UTC -> 18:47 IST (Alternates starting 2026-12-29: Documentary on doc days, Short #2 on non-doc days!)
 *     - 15:47 UTC -> 21:17 IST (Biopic #2 — 1080p Long-Form)
 * Also listens on POST /telegram-webhook for interactive menus (`hi`, `hello`, `/menu`, `/start`),
 * account-specific uploads/edits/timings/status, direct commands, and edit rating callbacks.
 */

const IST_OFFSET_MS = 330 * 60 * 1000;
const DAY_NAMES = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

const WORKFLOW_CATALOG = [
  { file: "auto_reels.yml", label: "😏 RealSarcastic", key: "realsarcastic" },
  { file: "education_reels.yml", label: "📚 Education Reels", key: "education" },
  { file: "youtube_upload.yml", label: "📺 Untold Real YT", key: "youtube" },
  { file: "stories_reels.yml", label: "👻 Katha Noir", key: "katha" },
  { file: "story2d_reel.yml", label: "🎨 2D Story Reel", key: "story2d" },
];

const STORY2D_CATEGORY_LABELS = {
  relatable_funny: "😂 Relatable Funny",
  sarcasm: "😏 Sarcasm",
  emotional: "💔 Emotional",
  moral: "📖 Moral / Lesson",
  corporate: "💼 Corporate / Office",
  nostalgia: "🌅 Nostalgia",
  surprise: "🎲 Surprise Viral Mix",
};

function buildStory2dDurationView(categoryKey = "relatable_funny") {
  const catKey = STORY2D_CATEGORY_LABELS[categoryKey] ? categoryKey : "relatable_funny";
  const catLabel = STORY2D_CATEGORY_LABELS[catKey];
  return {
    text:
      `🎨 2D Animated Story Reel\n` +
      `Category: ${catLabel}\n\n` +
      `How long should this Reel be?`,
    reply_markup: {
      inline_keyboard: [
        [
          { text: "⚡ 30s (Quick Viral)", callback_data: `run:story2d:auto:${catKey}:30` },
          { text: "🎯 45s (Sweet Spot)", callback_data: `run:story2d:auto:${catKey}:45` },
        ],
        [
          { text: "📖 60s (Full Story)", callback_data: `run:story2d:auto:${catKey}:60` },
        ],
        [
          { text: "⬅️ Categories", callback_data: "s2d:auto_cat" },
          { text: "🏠 Main Menu", callback_data: "menu:home" },
        ],
      ],
    },
  };
}

function isAlternatingDay(utcDateStr, startDateStr) {
  const cur = Date.parse(`${utcDateStr}T00:00:00Z`);
  const start = Date.parse(`${startDateStr}T00:00:00Z`);
  if (Number.isNaN(cur) || Number.isNaN(start) || cur < start) return false;
  const diffDays = Math.round((cur - start) / 86400000);
  return diffDays % 2 === 0;
}

const UTC_SCHEDULE_TABLE = [
  // RealSarcastic — 5 Reels/day (3 Funny/Sarcastic 2D + 2 Emotional/Moral 2D, no Quote Reels) + Sun Insights
  { hour: 2, minute: 47, day: null, workflow: "auto_reels.yml", label: "08:17 IST RealSarcastic 2D Funny/Sarcastic #1", inputs: { action: "slot_morning", account: "hi" } },
  { hour: 7, minute: 7, day: null, workflow: "auto_reels.yml", label: "12:37 IST RealSarcastic 2D Emotional/Moral #1", inputs: { action: "slot_afternoon", account: "hi" } },
  { hour: 11, minute: 37, day: null, workflow: "auto_reels.yml", label: "17:07 IST RealSarcastic 2D Funny/Sarcastic #2", inputs: { action: "slot_evening", account: "hi" }, dateInputOverrides: { "2026-12-30": { folder: "New_Year_Ke_6_Types" } } },
  { hour: 15, minute: 7, day: null, workflow: "auto_reels.yml", label: "20:37 IST RealSarcastic 2D Emotional/Moral #2", inputs: { action: "slot_night", account: "hi" } },
  { hour: 17, minute: 7, day: null, workflow: "auto_reels.yml", label: "22:37 IST RealSarcastic 2D Funny/Sarcastic #3", inputs: { action: "slot_late_night", account: "hi" } },
  { hour: 17, minute: 41, day: 0, workflow: "auto_reels.yml", label: "Sun 23:11 IST RealSarcastic insights", inputs: { action: "insights", account: "hi" } },
  // Education Reels — 5 Reels/day (strict round-robin across all categories; Cars/Bikes stopped)
  { hour: 4, minute: 17, day: null, workflow: "education_reels.yml", label: "09:47 IST Education Reel #1", inputs: {} },
  { hour: 8, minute: 17, day: null, workflow: "education_reels.yml", label: "13:47 IST Education Reel #2", inputs: {}, dateInputOverrides: { "2027-01-01": { category: "news", folder: "Kinnaur_Scorpio_Black_Ice_Safety" } } },
  { hour: 10, minute: 47, day: null, workflow: "education_reels.yml", label: "16:17 IST Education Reel #3", inputs: {}, dateInputOverrides: { "2027-01-01": { category: "tech", folder: "OpenAI_EIM1_Daughter_Agent" } } },
  { hour: 14, minute: 17, day: null, workflow: "education_reels.yml", label: "19:47 IST Education Reel #4", inputs: {}, dateInputOverrides: { "2027-01-01": { category: "news", folder: "Kashmir_Snow_Car_CO_Safety" } } },
  { hour: 16, minute: 37, day: null, workflow: "education_reels.yml", label: "22:07 IST Education Reel #5", inputs: {} },
  // Katha Noir — 3 Biographies + 1 Documentary/day from Real Stories (skips already-uploaded & TEST folders)
  { hour: 5, minute: 7, day: null, workflow: "stories_reels.yml", label: "10:37 IST Katha Noir Biography #1", inputs: { content_type: "biography" } },
  { hour: 9, minute: 47, day: null, workflow: "stories_reels.yml", label: "15:17 IST Katha Noir Biography #2", inputs: { content_type: "biography" } },
  { hour: 12, minute: 37, day: null, workflow: "stories_reels.yml", label: "18:07 IST Katha Noir Documentary #1", inputs: { content_type: "documentary" } },
  { hour: 16, minute: 7, day: null, workflow: "stories_reels.yml", label: "21:37 IST Katha Noir Biography #3", inputs: { content_type: "biography" } },
  // Untold Real (YouTube) — 4 Videos/day (Documentary replaces Short #2 every 2nd day starting 2026-12-29)
  { hour: 5, minute: 37, day: null, workflow: "youtube_upload.yml", label: "11:07 IST Untold Real Short #1", inputs: { mode: "short" } },
  { hour: 9, minute: 7, day: null, skipDate: "2026-12-28", workflow: "youtube_upload.yml", label: "14:37 IST Untold Real Biopic #1", inputs: { mode: "biopic" } },
  { hour: 13, minute: 17, day: null, docDayStart: "2026-12-29", onlyOnDocDay: true, workflow: "youtube_upload.yml", label: "18:47 IST Untold Real Documentary (alt days)", inputs: { mode: "documentary" } },
  { hour: 13, minute: 17, day: null, docDayStart: "2026-12-29", onlyOnDocDay: false, workflow: "youtube_upload.yml", label: "18:47 IST Untold Real Short #2 (non-doc days)", inputs: { mode: "short" } },
  { hour: 15, minute: 47, day: null, workflow: "youtube_upload.yml", label: "21:17 IST Untold Real Biopic #2", inputs: { mode: "biopic" } },
];

function constantTimeEqual(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) {
    diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  }
  return diff === 0;
}

function formatUtcToIst12h(utcHour, utcMinute) {
  const totalMin = (utcHour * 60 + utcMinute + 330) % 1440;
  const h24 = Math.floor(totalMin / 60);
  const m = totalMin % 60;
  const period = h24 >= 12 ? "PM" : "AM";
  const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
  return `${h12}:${String(m).padStart(2, "0")} ${period} IST`;
}

function formatCountdown(ms) {
  const totalMin = Math.max(1, Math.round(ms / 60000));
  const days = Math.floor(totalMin / 1440);
  const hrs = Math.floor((totalMin % 1440) / 60);
  const mins = totalMin % 60;
  if (days > 0) return `in ${days}d ${hrs}h`;
  if (hrs > 0) return `in ${hrs}h ${mins}m`;
  return `in ${mins}m`;
}

function formatRelativeAgo(isoStr, nowMs = Date.now()) {
  if (!isoStr) return "";
  const t = Date.parse(isoStr);
  if (Number.isNaN(t)) return "";
  const mins = Math.max(0, Math.round((nowMs - t) / 60000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ${mins % 60}m ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

function scheduleEntryMatchesDate(entry, utcDateStr, utcDay) {
  if (entry.day !== null && entry.day !== utcDay) return false;
  if (entry.skipDate && entry.skipDate === utcDateStr) return false;
  if (entry.docDayStart && typeof entry.onlyOnDocDay === "boolean") {
    const isDocDay = isAlternatingDay(utcDateStr, entry.docDayStart);
    if (entry.onlyOnDocDay !== isDocDay) return false;
  }
  return true;
}

function computeNextSlotSummary(entries, nowDate = new Date()) {
  const nowMs = nowDate.getTime();
  const istNow = new Date(nowMs + IST_OFFSET_MS);
  const todayIstKey = istNow.toISOString().slice(0, 10);
  const tomorrowIstKey = new Date(nowMs + IST_OFFSET_MS + 86400000).toISOString().slice(0, 10);

  let best = null;
  for (let dayOffset = 0; dayOffset <= 7; dayOffset++) {
    const dayRef = new Date(Date.UTC(nowDate.getUTCFullYear(), nowDate.getUTCMonth(), nowDate.getUTCDate() + dayOffset));
    const utcDateStr = dayRef.toISOString().slice(0, 10);
    const utcDay = dayRef.getUTCDay();
    for (const entry of entries) {
      if (!scheduleEntryMatchesDate(entry, utcDateStr, utcDay)) continue;
      const fireMs = Date.UTC(dayRef.getUTCFullYear(), dayRef.getUTCMonth(), dayRef.getUTCDate(), entry.hour, entry.minute, 0);
      if (fireMs <= nowMs) continue;
      if (!best || fireMs < best.fireMs) {
        best = { entry, fireMs };
      }
    }
    if (best && dayOffset >= 1) break;
  }

  if (!best) return "None scheduled";
  const istFire = new Date(best.fireMs + IST_OFFSET_MS);
  const fireIstKey = istFire.toISOString().slice(0, 10);
  const dayTag =
    fireIstKey === todayIstKey
      ? "Today"
      : fireIstKey === tomorrowIstKey
      ? "Tomorrow"
      : DAY_NAMES[istFire.getUTCDay()];
  const shortLabel = best.entry.label.replace(/^\S+\s+\d{2}:\d{2}\s+IST\s+|^\d{2}:\d{2}\s+IST\s+/, "");
  return `${dayTag} ${formatUtcToIst12h(best.entry.hour, best.entry.minute)} (${formatCountdown(best.fireMs - nowMs)})\n   ↳ ${shortLabel}`;
}

function buildTimingsView(accountKey = "all", nowDate = new Date()) {
  const utcToday = nowDate.toISOString().slice(0, 10);
  const isDocToday = isAlternatingDay(utcToday, "2026-12-29");
  const isDocTomorrow = isAlternatingDay(
    new Date(Date.UTC(nowDate.getUTCFullYear(), nowDate.getUTCMonth(), nowDate.getUTCDate() + 1))
      .toISOString()
      .slice(0, 10),
    "2026-12-29"
  );

  const navRow = [
    { text: "⬅️ Other Accounts", callback_data: "menu:timings" },
    { text: "🏠 Main Menu", callback_data: "menu:home" },
  ];

  if (accountKey === "realsarcastic") {
    const entries = UTC_SCHEDULE_TABLE.filter((s) => s.workflow === "auto_reels.yml");
    const nextStr = computeNextSlotSummary(entries, nowDate);
    const pinnedLines = entries
      .map((s) => {
        const ov = s.dateInputOverrides && s.dateInputOverrides[utcToday];
        if (!ov || !ov.folder) return "";
        return `📌 Today ${formatUtcToIst12h(s.hour, s.minute)} pinned: ${ov.folder}`;
      })
      .filter(Boolean);
    const pinnedNote = pinnedLines.length ? `\n${pinnedLines.join("\n")}\n` : "";
    return {
      text:
        "⏰ RealSarcastic Timings (IST)\n" +
        "━━━━━━━━━━━━━━━━━━━━\n" +
        `• Slot 1 (😏 2D Funny/Sarcastic #1): ${formatUtcToIst12h(2, 47)}\n` +
        `• Slot 2 (💔 2D Emotional/Moral #1): ${formatUtcToIst12h(7, 7)}\n` +
        `• Slot 3 (😏 2D Funny/Sarcastic #2): ${formatUtcToIst12h(11, 37)}\n` +
        `• Slot 4 (💔 2D Emotional/Moral #2): ${formatUtcToIst12h(15, 7)}\n` +
        `• Slot 5 (😏 2D Funny/Sarcastic #3): ${formatUtcToIst12h(17, 7)}\n` +
        `• Weekly Insights: Sun ${formatUtcToIst12h(17, 41)}\n` +
        pinnedNote +
        `\n⏭️ Next Post: ${nextStr}`,
      reply_markup: {
        inline_keyboard: [
          [{ text: "📤 Upload RealSarcastic Reel Now", callback_data: "acct:upload:realsarcastic" }],
          navRow,
        ],
      },
    };
  }

  if (accountKey === "education" || accountKey === "apex") {
    const entries = UTC_SCHEDULE_TABLE.filter((s) => s.workflow === "education_reels.yml");
    const nextStr = computeNextSlotSummary(entries, nowDate);
    const pinnedLines = entries
      .map((s) => {
        const ov = s.dateInputOverrides && s.dateInputOverrides[utcToday];
        if (!ov || !ov.folder) return "";
        const catTag = ov.category ? ` (${ov.category})` : "";
        return `📌 Today ${formatUtcToIst12h(s.hour, s.minute)} pinned: ${ov.folder}${catTag}`;
      })
      .filter(Boolean);
    const pinnedNote = pinnedLines.length ? `\n${pinnedLines.join("\n")}\n` : "";
    return {
      text:
        "⏰ Education Reels Timings (IST)\n" +
        "━━━━━━━━━━━━━━━━━━━━\n" +
        `• Slot 1: ${formatUtcToIst12h(4, 17)} (next category)\n` +
        `• Slot 2: ${formatUtcToIst12h(8, 17)} (next category)\n` +
        `• Slot 3: ${formatUtcToIst12h(10, 47)} (next category)\n` +
        `• Slot 4: ${formatUtcToIst12h(14, 17)} (next category)\n` +
        `• Slot 5: ${formatUtcToIst12h(16, 37)} (next category)\n` +
        pinnedNote +
        `\n🔁 Rotates through ALL categories before repeating.\n` +
        `⏭️ Next Post: ${nextStr}`,
      reply_markup: {
        inline_keyboard: [
          [{ text: "📚 Publish Next Education Reel Now", callback_data: "acct:upload:education" }],
          navRow,
        ],
      },
    };
  }

  if (accountKey === "youtube") {
    const entries = UTC_SCHEDULE_TABLE.filter((s) => s.workflow === "youtube_upload.yml");
    const nextStr = computeNextSlotSummary(entries, nowDate);
    const todayAlt = isDocToday ? "🏔️ Documentary Day" : "⚡ Short #2 Day";
    const tmrwAlt = isDocTomorrow ? "🏔️ Documentary Day" : "⚡ Short #2 Day";
    return {
      text:
        "⏰ Untold Real YouTube Timings (IST)\n" +
        "━━━━━━━━━━━━━━━━━━━━\n" +
        `• ⚡ Short #1: ${formatUtcToIst12h(5, 37)} (daily)\n` +
        `• 🎬 Biopic #1: ${formatUtcToIst12h(9, 7)} (daily)\n` +
        `• 🔁 Slot 3: ${formatUtcToIst12h(13, 17)} (alternates)\n` +
        `   Today: ${todayAlt} · Tomorrow: ${tmrwAlt}\n` +
        `• 🎬 Biopic #2: ${formatUtcToIst12h(15, 47)} (daily)\n\n` +
        `⏭️ Next Upload: ${nextStr}`,
      reply_markup: {
        inline_keyboard: [
          [{ text: "📺 Open YouTube Actions", callback_data: "menu:youtube" }],
          navRow,
        ],
      },
    };
  }

  if (accountKey === "katha") {
    const entries = UTC_SCHEDULE_TABLE.filter((s) => s.workflow === "stories_reels.yml");
    const nextStr = computeNextSlotSummary(entries, nowDate);
    return {
      text:
        "⏰ Katha Noir Timings (IST)\n" +
        "━━━━━━━━━━━━━━━━━━━━\n" +
        `• Slot 1 (Biography #1): ${formatUtcToIst12h(5, 7)}\n` +
        `• Slot 2 (Biography #2): ${formatUtcToIst12h(9, 47)}\n` +
        `• Slot 3 (Documentary #1): ${formatUtcToIst12h(12, 37)}\n` +
        `• Slot 4 (Biography #3): ${formatUtcToIst12h(16, 7)}\n\n` +
        "📖 Pulls from `Real Stories/Biography/` & `Real Stories/Real Documentaries/` (zero re-uploads).\n" +
        `⏭️ Next Post: ${nextStr}`,
      reply_markup: {
        inline_keyboard: [
          [{ text: "👻 Publish Bio / Documentary Now", callback_data: "acct:upload:katha" }],
          navRow,
        ],
      },
    };
  }

  // Overview across all channels
  const rsNext = computeNextSlotSummary(UTC_SCHEDULE_TABLE.filter((s) => s.workflow === "auto_reels.yml"), nowDate);
  const eduNext = computeNextSlotSummary(UTC_SCHEDULE_TABLE.filter((s) => s.workflow === "education_reels.yml"), nowDate);
  const kathaNext = computeNextSlotSummary(UTC_SCHEDULE_TABLE.filter((s) => s.workflow === "stories_reels.yml"), nowDate);
  const ytNext = computeNextSlotSummary(UTC_SCHEDULE_TABLE.filter((s) => s.workflow === "youtube_upload.yml"), nowDate);
  const overallNext = computeNextSlotSummary(UTC_SCHEDULE_TABLE, nowDate);
  return {
    text:
      "⏰ All Accounts Schedule Overview (IST)\n" +
      "━━━━━━━━━━━━━━━━━━━━\n" +
      `🚀 NEXT OVERALL:\n   ${overallNext}\n\n` +
      `😏 RealSarcastic (5/day): 8:17 AM · 12:37 PM · 5:07 PM · 8:37 PM · 10:37 PM\n` +
      `   Next: ${rsNext.split("\n")[0]}\n\n` +
      `📚 Education Reels (5/day): 9:47 AM · 1:47 PM · 4:17 PM · 7:47 PM · 10:07 PM\n` +
      `   Next: ${eduNext.split("\n")[0]}\n\n` +
      `👻 Katha Noir (3 Bio + 1 Doc/day): 10:37 AM · 3:17 PM · 6:07 PM (Doc) · 9:37 PM\n` +
      `   Next: ${kathaNext.split("\n")[0]}\n\n` +
      `📺 Untold Real YT (4/day): 11:07 AM · 2:37 PM · 6:47 PM · 9:17 PM\n` +
      `   Today 6:47 PM: ${isDocToday ? "🏔️ Documentary" : "⚡ Short #2"}\n` +
      `   Next: ${ytNext.split("\n")[0]}`,
    reply_markup: {
      inline_keyboard: [
        [
          { text: "😏 RealSarcastic", callback_data: "time:realsarcastic" },
          { text: "📚 Education Reels", callback_data: "time:education" },
        ],
        [
          { text: "📺 Untold Real YT", callback_data: "time:youtube" },
          { text: "👻 Katha Noir", callback_data: "time:katha" },
        ],
        [{ text: "🏠 Main Menu", callback_data: "menu:home" }],
      ],
    },
  };
}

function buildMenuView(viewKey, nowDate = new Date()) {
  if (viewKey === "menu:upload") {
    return {
      text:
        "📤 Upload / Publish a Reel\n\n" +
        "Which account do you want to upload to?",
      reply_markup: {
        inline_keyboard: [
          [{ text: "😏 RealSarcastic (2D Sarcastic & Emotional)", callback_data: "acct:upload:realsarcastic" }],
          [{ text: "📚 Education Reels (Round-Robin)", callback_data: "acct:upload:education" }],
          [{ text: "👻 Katha Noir (3 Bio + 1 Doc/day)", callback_data: "acct:upload:katha" }],
          [{ text: "📺 Untold Real (YouTube)", callback_data: "menu:youtube" }],
          [{ text: "⬆️ Upload My Own Video File to IG", callback_data: "trigger:on_demand_upload:hi" }],
          [{ text: "⬅️ Back to Menu", callback_data: "menu:home" }],
        ],
      },
    };
  }

  if (viewKey === "acct:upload:realsarcastic") {
    return {
      text:
        "😏 RealSarcastic — Choose Action\n\n" +
        "Pick a daily 2D Animated Drive slot to publish (3 Funny/Sarcastic + 2 Emotional/Moral), generate a new 2D Story Reel, or upload your own video file:",
      reply_markup: {
        inline_keyboard: [
          [
            { text: "😏 2D Funny/Sarcastic #1", callback_data: "run:auto_reels:slot_morning:hi" },
            { text: "💔 2D Emotional/Moral #1", callback_data: "run:auto_reels:slot_afternoon:hi" },
          ],
          [
            { text: "😏 2D Funny/Sarcastic #2", callback_data: "run:auto_reels:slot_evening:hi" },
            { text: "💔 2D Emotional/Moral #2", callback_data: "run:auto_reels:slot_night:hi" },
          ],
          [{ text: "🌙 2D Funny/Sarcastic #3 (10:37 PM)", callback_data: "run:auto_reels:slot_late_night:hi" }],
          [{ text: "🎨 Create 2D Animated Story Reel", callback_data: "menu:story2d" }],
          [{ text: "⬆️ Upload My Own Video File", callback_data: "trigger:on_demand_upload:hi" }],
          [
            { text: "⬅️ Accounts", callback_data: "menu:upload" },
            { text: "🏠 Main Menu", callback_data: "menu:home" },
          ],
        ],
      },
    };
  }

  if (viewKey === "acct:upload:education" || viewKey === "acct:upload:apex") {
    return {
      text:
        "📚 Education Reels — Round-Robin\n\n" +
        "Picks the next uncovered category from Drive `education reels/` and preserves original narration + clean captions:",
      reply_markup: {
        inline_keyboard: [
          [{ text: "📚 Publish Next Education Reel", callback_data: "run:education:false" }],
          [{ text: "🧪 Dry-Run (Verify Only)", callback_data: "run:education:true" }],
          [
            { text: "⬅️ Accounts", callback_data: "menu:upload" },
            { text: "🏠 Main Menu", callback_data: "menu:home" },
          ],
        ],
      },
    };
  }

  if (viewKey === "acct:upload:katha") {
    return {
      text:
        "👻 Katha Noir — Real Stories (3 Bio + 1 Doc/day)\n\n" +
        "Picks the next unuploaded Reel from `Real Stories/Biography/` (10:37 AM · 3:17 PM · 9:37 PM IST) or `Real Stories/Real Documentaries/` (6:07 PM IST), skips already-uploaded & TEST folders, and preserves original audio:",
      reply_markup: {
        inline_keyboard: [
          [{ text: "👻 Publish Next Biography", callback_data: "run:stories:biography:false" }],
          [{ text: "🎥 Publish Next Documentary", callback_data: "run:stories:documentary:false" }],
          [
            { text: "🧪 Dry-Run Bio", callback_data: "run:stories:biography:true" },
            { text: "🧪 Dry-Run Doc", callback_data: "run:stories:documentary:true" },
          ],
          [
            { text: "⬅️ Accounts", callback_data: "menu:upload" },
            { text: "🏠 Main Menu", callback_data: "menu:home" },
          ],
        ],
      },
    };
  }

  if (viewKey === "menu:create") {
    return {
      text:
        "🎬 Create a Reel\n\n" +
        "Pick what you want to create:",
      reply_markup: {
        inline_keyboard: [
          [{ text: "🎨 Create 2D Animated Story Reel", callback_data: "menu:story2d" }],
          [{ text: "😏 RealSarcastic — Direct IG Upload", callback_data: "trigger:on_demand_publish:hi" }],
          [{ text: "😏 RealSarcastic — Telegram Chat Only", callback_data: "trigger:on_demand_dry_run:hi" }],
          [{ text: "📚 Education Reel (Next Category)", callback_data: "run:education:false" }],
          [
            { text: "👻 Katha Noir — Bio", callback_data: "run:stories:biography:false" },
            { text: "🎥 Katha Noir — Doc", callback_data: "run:stories:documentary:false" },
          ],
          [{ text: "⬅️ Back to Menu", callback_data: "menu:home" }],
        ],
      },
    };
  }

  if (viewKey === "menu:story2d") {
    return {
      text:
        "🎨 Create 2D Animated Story Reel\n\n" +
        "Choose how you want the story created:\n" +
        "• ✍️ Type Script / Topic Prompt — paste your script OR just type an idea; I'll write the script & show it for your approval first!\n" +
        "• ✨ Auto-Generate Story — pick a category + duration and I'll handle everything automatically!",
      reply_markup: {
        inline_keyboard: [
          [{ text: "✍️ Type Script / Topic Prompt", callback_data: "s2d:custom_dur" }],
          [{ text: "✨ Auto-Generate Story", callback_data: "s2d:auto_cat" }],
          [
            { text: "⬅️ Create Reel", callback_data: "menu:create" },
            { text: "🏠 Main Menu", callback_data: "menu:home" },
          ],
        ],
      },
    };
  }

  if (viewKey === "s2d:auto_cat") {
    return {
      text:
        "✨ Auto-Generate 2D Story Reel\n\n" +
        "Pick the category / vibe for your story:",
      reply_markup: {
        inline_keyboard: [
          [
            { text: "😂 Relatable Funny", callback_data: "s2d:cat:relatable_funny" },
            { text: "😏 Sarcasm", callback_data: "s2d:cat:sarcasm" },
          ],
          [
            { text: "💔 Emotional", callback_data: "s2d:cat:emotional" },
            { text: "📖 Moral / Lesson", callback_data: "s2d:cat:moral" },
          ],
          [
            { text: "💼 Corporate / Office", callback_data: "s2d:cat:corporate" },
            { text: "🌅 Nostalgia", callback_data: "s2d:cat:nostalgia" },
          ],
          [
            { text: "🎲 Surprise Viral Mix", callback_data: "s2d:cat:surprise" },
          ],
          [
            { text: "⬅️ Back", callback_data: "menu:story2d" },
            { text: "🏠 Main Menu", callback_data: "menu:home" },
          ],
        ],
      },
    };
  }

  if (viewKey === "s2d:custom_dur") {
    return {
      text:
        "✍️ Custom Script / Topic Prompt\n\n" +
        "First, pick the target Reel timing (next you'll send your full script OR just a topic idea for AI to write & show for approval):",
      reply_markup: {
        inline_keyboard: [
          [
            { text: "⚡ 30s (Quick Viral)", callback_data: "run:story2d:custom:custom:30" },
            { text: "🎯 45s (Sweet Spot)", callback_data: "run:story2d:custom:custom:45" },
          ],
          [
            { text: "📖 60s (Full Story)", callback_data: "run:story2d:custom:custom:60" },
          ],
          [
            { text: "⬅️ Back", callback_data: "menu:story2d" },
            { text: "🏠 Main Menu", callback_data: "menu:home" },
          ],
        ],
      },
    };
  }

  if (viewKey === "menu:create_rs") {
    return {
      text:
        "🎬 Create a RealSarcastic Quote Reel\n\n" +
        "Choose how you want this Reel delivered:\n" +
        "• 📤 Direct Upload to Instagram — picks music & publishes\n" +
        "• 💬 Telegram Chat Only — no music unless you ask",
      reply_markup: {
        inline_keyboard: [
          [{ text: "📤 Direct Upload to Instagram", callback_data: "trigger:on_demand_publish:hi" }],
          [{ text: "💬 Send in Telegram Chat Only", callback_data: "trigger:on_demand_dry_run:hi" }],
          [
            { text: "⬅️ RealSarcastic", callback_data: "acct:upload:realsarcastic" },
            { text: "🏠 Main Menu", callback_data: "menu:home" },
          ],
        ],
      },
    };
  }

  if (viewKey === "menu:edit") {
    return {
      text:
        "✂️ Edit a Reel / Video\n\n" +
        "Send your own clips/photos to the AI Video Editor (Cars/Bikes auto-edits are paused):",
      reply_markup: {
        inline_keyboard: [
          [{ text: "🎥 AI Video / Reel Editor (My Clips)", callback_data: "trigger:on_demand_editor:hi" }],
          [{ text: "📚 Publish Next Education Reel", callback_data: "run:education:false" }],
          [{ text: "⬅️ Back to Menu", callback_data: "menu:home" }],
        ],
      },
    };
  }

  if (viewKey === "menu:youtube") {
    const utcToday = nowDate.toISOString().slice(0, 10);
    const isDocToday = isAlternatingDay(utcToday, "2026-12-29");
    return {
      text:
        "📺 Untold Real — YouTube Studio\n\n" +
        `Today's 6:47 PM IST slot: ${isDocToday ? "🏔️ Documentary Day" : "⚡ Short #2 Day"}\n` +
        "Pick an upload to trigger right now:",
      reply_markup: {
        inline_keyboard: [
          [{ text: "⚡ Upload Next Short (Real Stories)", callback_data: "run:youtube:short" }],
          [{ text: "🎬 Build & Upload Next Biopic", callback_data: "run:youtube:biopic" }],
          [{ text: "🏔️ Build & Upload Next Documentary", callback_data: "run:youtube:documentary" }],
          [
            { text: "⏰ YouTube Timings", callback_data: "time:youtube" },
            { text: "🏠 Main Menu", callback_data: "menu:home" },
          ],
        ],
      },
    };
  }

  if (viewKey === "menu:timings") {
    return {
      text:
        "⏰ Check Posting Timings (IST)\n\n" +
        "Pick an account (or view all accounts together):",
      reply_markup: {
        inline_keyboard: [
          [{ text: "📋 All Accounts Overview", callback_data: "time:all" }],
          [
            { text: "😏 RealSarcastic", callback_data: "time:realsarcastic" },
            { text: "📚 Education Reels", callback_data: "time:education" },
          ],
          [
            { text: "📺 Untold Real YT", callback_data: "time:youtube" },
            { text: "👻 Katha Noir", callback_data: "time:katha" },
          ],
          [{ text: "⬅️ Back to Menu", callback_data: "menu:home" }],
        ],
      },
    };
  }

  // Default: menu:home
  return {
    text:
      "👋 Hey! Welcome to your Reel & YouTube Hub\n\n" +
      "Tap an option below — you can also type shortcuts like upload, edit, timing, youtube, status, or cancel anytime:",
    reply_markup: {
      inline_keyboard: [
        [
          { text: "📤 Upload Reel", callback_data: "menu:upload" },
          { text: "🎬 Create Reel", callback_data: "menu:create" },
        ],
        [
          { text: "✂️ Edit a Reel", callback_data: "menu:edit" },
          { text: "📺 YouTube", callback_data: "menu:youtube" },
        ],
        [
          { text: "⏰ Check Timings", callback_data: "menu:timings" },
          { text: "📊 Live Status", callback_data: "menu:status" },
        ],
        [
          { text: "📈 Insights", callback_data: "run:auto_reels:insights:hi" },
          { text: "🛑 Stop Active Run", callback_data: "menu:cancel" },
        ],
      ],
    },
  };
}

async function dispatchNamedWorkflow(env, workflowFile, inputs) {
  const repo = env.GH_REPO || "Robin-Sarwara/insta-reel-agent";
  const resp = await fetch(
    `https://api.github.com/repos/${repo}/actions/workflows/${workflowFile}/dispatches`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GH_TOKEN}`,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "insta-reel-cron-worker",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        ref: "main",
        inputs,
      }),
    }
  );
  if (!resp.ok) {
    const body = await resp.text();
    throw new Error(`GitHub workflow_dispatch failed for ${workflowFile} ${JSON.stringify(inputs)}: ${resp.status} ${body}`);
  }
  return repo;
}

async function dispatchWorkflow(env, action, account) {
  return dispatchNamedWorkflow(env, "auto_reels.yml", { action, account });
}

async function getWorkflowRunStatus(env, workflowFile) {
  const repo = env.GH_REPO || "Robin-Sarwara/insta-reel-agent";
  try {
    const resp = await fetch(
      `https://api.github.com/repos/${repo}/actions/workflows/${workflowFile}/runs?per_page=5`,
      {
        headers: {
          Authorization: `Bearer ${env.GH_TOKEN}`,
          Accept: "application/vnd.github+json",
          "X-GitHub-Api-Version": "2022-11-28",
          "User-Agent": "insta-reel-cron-worker",
        },
      }
    );
    if (!resp.ok) return { activeRun: null, latestRun: null };
    const data = await resp.json();
    const runs = Array.isArray(data.workflow_runs) ? data.workflow_runs : [];
    const activeRun =
      runs.find((r) => r.status === "in_progress" || r.status === "queued" || r.status === "waiting") || null;
    const latestRun = runs[0] || null;
    return { activeRun, latestRun };
  } catch {
    return { activeRun: null, latestRun: null };
  }
}

async function getActiveWorkflowRun(env) {
  return getWorkflowRunStatus(env, "auto_reels.yml");
}

async function getAllWorkflowStatuses(env) {
  return Promise.all(
    WORKFLOW_CATALOG.map(async (wf) => ({
      ...wf,
      ...(await getWorkflowRunStatus(env, wf.file)),
    }))
  );
}

function formatStatusDashboard(statuses) {
  const nowMs = Date.now();
  const lines = ["📊 Live Status Dashboard", "━━━━━━━━━━━━━━━━━━━━"];
  for (const item of statuses) {
    const run = item.activeRun || item.latestRun;
    if (!run) {
      lines.push(`• ${item.label}: No recent runs`);
      continue;
    }
    const ago = formatRelativeAgo(run.updated_at || run.created_at, nowMs);
    if (item.activeRun) {
      lines.push(`• ${item.label}: 🟡 ${run.status} (${ago})`);
      if (run.html_url) lines.push(`  ${run.html_url}`);
    } else if (run.conclusion === "success") {
      lines.push(`• ${item.label}: ✅ Success (${ago})`);
    } else if (run.conclusion === "cancelled") {
      lines.push(`• ${item.label}: ⚪ Cancelled (${ago})`);
    } else {
      lines.push(`• ${item.label}: ❌ ${run.conclusion || run.status} (${ago})`);
      if (run.html_url) lines.push(`  ${run.html_url}`);
    }
  }
  return lines.join("\n");
}

async function cancelWorkflowRun(env, runId) {
  const repo = env.GH_REPO || "Robin-Sarwara/insta-reel-agent";
  const resp = await fetch(
    `https://api.github.com/repos/${repo}/actions/runs/${runId}/cancel`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GH_TOKEN}`,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "insta-reel-cron-worker",
      },
    }
  );
  return resp.ok;
}

async function sendTelegramReply(env, chatId, text, replyMarkup = null) {
  if (!env.TELEGRAM_BOT_TOKEN || !chatId) return;
  const payload = {
    chat_id: chatId,
    text: String(text || "").slice(0, 4000),
    disable_web_page_preview: true,
  };
  if (replyMarkup) {
    payload.reply_markup = replyMarkup;
  }
  await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

async function editTelegramMessage(env, chatId, messageId, text, replyMarkup = null) {
  if (!env.TELEGRAM_BOT_TOKEN || !chatId) return;
  if (!messageId) {
    await sendTelegramReply(env, chatId, text, replyMarkup);
    return;
  }
  const payload = {
    chat_id: chatId,
    message_id: messageId,
    text: String(text || "").slice(0, 4000),
    disable_web_page_preview: true,
  };
  if (replyMarkup) {
    payload.reply_markup = replyMarkup;
  }
  try {
    const resp = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/editMessageText`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resp.ok) {
      const errBody = await resp.text().catch(() => "");
      if (!errBody.toLowerCase().includes("message is not modified")) {
        await sendTelegramReply(env, chatId, text, replyMarkup);
      }
    }
  } catch {
    await sendTelegramReply(env, chatId, text, replyMarkup);
  }
}

async function showMenu(env, chatId, messageId, view) {
  if (messageId) {
    await editTelegramMessage(env, chatId, messageId, view.text, view.reply_markup);
  } else {
    await sendTelegramReply(env, chatId, view.text, view.reply_markup);
  }
}

async function answerCallbackQuery(env, cbId, text = "") {
  if (!env.TELEGRAM_BOT_TOKEN || !cbId) return;
  await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/answerCallbackQuery`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ callback_query_id: cbId, text }),
  }).catch(() => {});
}

async function editInlineKeyboard(env, chatId, messageId, replyMarkup) {
  if (!env.TELEGRAM_BOT_TOKEN || !chatId || !messageId) return;
  await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/editMessageReplyMarkup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      chat_id: chatId,
      message_id: messageId,
      reply_markup: replyMarkup,
    }),
  }).catch(() => {});
}

async function clearInlineKeyboard(env, chatId, messageId) {
  await editInlineKeyboard(env, chatId, messageId, { inline_keyboard: [] });
}

function parseTelegramTrigger(rawText) {
  const cleaned = String(rawText || "")
    .trim()
    .toLowerCase()
    .replace(/@[a-z0-9_]+$/i, "")
    .replace(/[!?.]+$/g, "")
    .replace(/\s+/g, " ")
    .trim();
  if (!cleaned) return null;

  const greetingTriggers = new Set([
    "hi",
    "hii",
    "hiii",
    "hey",
    "heyy",
    "hello",
    "hola",
    "yo",
    "namaste",
    "/start",
    "start",
    "/menu",
    "menu",
    "/help",
    "help",
    "options",
    "commands",
    "good morning",
    "good afternoon",
    "good evening",
  ]);
  if (greetingTriggers.has(cleaned)) {
    return { kind: "menu", account: null };
  }

  const timingTriggers = new Set([
    "timing",
    "timings",
    "/timing",
    "/timings",
    "schedule",
    "schedules",
    "/schedule",
    "/schedules",
    "next reel",
    "next video",
    "time",
    "post time",
    "posting time",
  ]);
  if (timingTriggers.has(cleaned)) {
    return { kind: "timings", account: null };
  }

  if (["/status", "status"].includes(cleaned)) {
    return { kind: "status", account: null };
  }
  if (["/cancel", "cancel", "/stop", "stop", "cancel reel", "stop reel", "abort", "/abort"].includes(cleaned)) {
    return { kind: "cancel", account: null };
  }

  let account = null;
  let base = cleaned;
  const acctMatch = cleaned.match(/^(.+?)\s+(hi|en)$/);
  if (acctMatch) {
    base = acctMatch[1].trim();
    account = acctMatch[2];
  }

  const dryTriggers = new Set(["/dryrun", "dry run", "dry-run", "test reel", "preview reel", "create dry run"]);
  if (dryTriggers.has(base)) {
    return { kind: "trigger", action: "on_demand_dry_run", account };
  }

  const editTriggers = new Set([
    "/edit",
    "edit",
    "edit reel",
    "edit video",
    "editor",
    "video editor",
    "reel editor",
    "ai editor",
    "/editor",
    "studio",
    "/studio",
    "ai studio",
  ]);
  if (editTriggers.has(base)) {
    return account
      ? { kind: "trigger", action: "on_demand_editor", account }
      : { kind: "menu_edit", account: null };
  }

  const uploadTriggers = new Set([
    "/upload",
    "upload",
    "upload reel",
    "uplaod",
    "uplaod reel",
    "upload video",
    "post video",
    "publish reel",
    "upload to insta",
    "upload insta",
  ]);
  if (uploadTriggers.has(base)) {
    return account
      ? { kind: "trigger", action: "on_demand_upload", account }
      : { kind: "menu_upload", account: null };
  }

  const ytDocTriggers = new Set(["/documentary", "documentary", "/doc", "doc", "upload documentary", "youtube documentary", "yt doc"]);
  if (ytDocTriggers.has(base)) {
    return { kind: "youtube_documentary" };
  }

  const ytBiopicTriggers = new Set(["/biopic", "biopic", "upload biopic", "youtube biopic", "yt biopic"]);
  if (ytBiopicTriggers.has(base)) {
    return { kind: "youtube_biopic" };
  }

  const ytTriggers = new Set(["/youtube", "youtube", "yt", "/yt", "upload youtube", "youtube upload"]);
  if (ytTriggers.has(base)) {
    return { kind: "menu_youtube" };
  }

  const story2dTriggers = new Set([
    "2d reel",
    "2d story",
    "create 2d reel",
    "story2d",
    "/story2d",
    "3d reel",
    "create 3d reel",
    "animated reel",
    "cartoon reel",
  ]);
  if (story2dTriggers.has(base)) {
    return { kind: "menu_story2d" };
  }

  const publishTriggers = new Set([
    "/reel",
    "reel",
    "create",
    "create reel",
    "make reel",
    "new reel",
    "generate reel",
    "start reel",
    "post reel",
    "/create",
  ]);
  if (publishTriggers.has(base)) {
    return account
      ? { kind: "ask_delivery", account }
      : { kind: "menu_create", account: null };
  }

  return null;
}

async function handleTriggerAction(env, chatId, action, requestedAccount) {
  const defaultAccount = env.DEFAULT_ACCOUNT || "hi";
  const account = requestedAccount || defaultAccount;
  const modeLabel =
    action === "on_demand_dry_run"
      ? "💬 Telegram Chat Only (No Music unless asked)"
      : action === "on_demand_editor"
      ? "✂️ AI Video / Reel Editor"
      : action === "on_demand_upload"
      ? "⬆️ Upload Reel to Instagram"
      : "📤 Direct Upload to Instagram";

  const { activeRun } = await getActiveWorkflowRun(env);
  if (activeRun) {
    const runUrl = activeRun.html_url ? `\n${activeRun.html_url}` : "";
    await sendTelegramReply(
      env,
      chatId,
      `⏳ A Reel Agent run is already ${activeRun.status}! Please wait for its Telegram picker buttons or let it finish first.${runUrl}`,
      { inline_keyboard: [[{ text: "🏠 Main Menu", callback_data: "menu:home" }]] }
    );
    return;
  }

  await dispatchWorkflow(env, action, account);
  const waitHint =
    action === "on_demand_editor"
      ? "Wait ~30–60s, then upload your videos/photos and send a voice note or text describing your edit!"
      : action === "on_demand_upload"
      ? "Wait ~30–60s, then send your ready Reel video and I'll write the best caption + hashtags and upload it to Instagram!"
      : "Wait ~30–60s for the Language picker buttons...";
  await sendTelegramReply(
    env,
    chatId,
    `🚀 AI Reel Agent triggered (${modeLabel} · ${account.toUpperCase()})!\n${waitHint}`
  );
}

async function handleNamedDispatch(env, chatId, messageId, workflowFile, inputs, label, etaHint) {
  const { activeRun } = await getWorkflowRunStatus(env, workflowFile);
  if (activeRun) {
    const runUrl = activeRun.html_url ? `\n${activeRun.html_url}` : "";
    await showMenu(env, chatId, messageId, {
      text: `⏳ ${label} is already ${activeRun.status}! Please wait for it to finish or tap Stop Active Run.${runUrl}`,
      reply_markup: {
        inline_keyboard: [
          [{ text: "📊 Live Status", callback_data: "menu:status" }, { text: "🛑 Stop", callback_data: "menu:cancel" }],
          [{ text: "🏠 Main Menu", callback_data: "menu:home" }],
        ],
      },
    });
    return;
  }

  await dispatchNamedWorkflow(env, workflowFile, inputs);
  await showMenu(env, chatId, messageId, {
    text: `🚀 Triggered: ${label}\n${etaHint}`,
    reply_markup: {
      inline_keyboard: [
        [{ text: "📊 Live Status", callback_data: "menu:status" }, { text: "🏠 Main Menu", callback_data: "menu:home" }],
      ],
    },
  });
}

async function handleAskDelivery(env, chatId, requestedAccount) {
  const defaultAccount = env.DEFAULT_ACCOUNT || "hi";
  const account = requestedAccount || defaultAccount;

  const { activeRun } = await getActiveWorkflowRun(env);
  if (activeRun) {
    const runUrl = activeRun.html_url ? `\n${activeRun.html_url}` : "";
    await sendTelegramReply(
      env,
      chatId,
      `⏳ A Reel Agent run is already ${activeRun.status}! Please wait for its Telegram picker buttons, or send 'cancel' to stop it.${runUrl}`
    );
    return;
  }

  await sendTelegramReply(
    env,
    chatId,
    `🎬 Ready to create a Reel (${account.toUpperCase()})!\n\nChoose how you want this Reel delivered:\n• 📤 Direct Upload to Instagram — picks music & publishes straight to IG\n• 💬 Send in Telegram Chat Only — no music added unless you ask (perfect for adding any official IG song in the app)`,
    {
      inline_keyboard: [
        [{ text: "📤 Direct Upload to Instagram", callback_data: `trigger:on_demand_publish:${account}` }],
        [{ text: "💬 Send in Telegram Chat Only", callback_data: `trigger:on_demand_dry_run:${account}` }],
        [{ text: "❌ Cancel", callback_data: "trigger:dismiss" }],
      ],
    }
  );
}

async function handleCancelAction(env, chatId) {
  const statuses = await getAllWorkflowStatuses(env);
  const activeItems = statuses.filter((s) => s.activeRun);
  if (!activeItems.length) {
    await sendTelegramReply(env, chatId, "ℹ️ No agent runs are currently running.", {
      inline_keyboard: [[{ text: "🏠 Main Menu", callback_data: "menu:home" }]],
    });
    return;
  }
  const cancelledLabels = [];
  const failedLabels = [];
  for (const item of activeItems) {
    const ok = await cancelWorkflowRun(env, item.activeRun.id);
    if (ok) {
      cancelledLabels.push(`${item.label} (#${item.activeRun.run_number || item.activeRun.id})`);
    } else {
      failedLabels.push(item.label);
    }
  }
  const parts = [];
  if (cancelledLabels.length) parts.push(`🛑 Cancelled:\n• ${cancelledLabels.join("\n• ")}`);
  if (failedLabels.length) parts.push(`⚠️ Could not cancel: ${failedLabels.join(", ")} (check GH_TOKEN permissions)`);
  await sendTelegramReply(env, chatId, parts.join("\n\n"), {
    inline_keyboard: [[{ text: "📊 Live Status", callback_data: "menu:status" }, { text: "🏠 Main Menu", callback_data: "menu:home" }]],
  });
}

async function showStatusDashboard(env, chatId, messageId) {
  const statuses = await getAllWorkflowStatuses(env);
  const text = formatStatusDashboard(statuses);
  await showMenu(env, chatId, messageId, {
    text,
    reply_markup: {
      inline_keyboard: [
        [
          { text: "🔄 Refresh", callback_data: "menu:status" },
          { text: "🛑 Stop Active", callback_data: "menu:cancel" },
        ],
        [{ text: "🏠 Main Menu", callback_data: "menu:home" }],
      ],
    },
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname;

    if (request.method === "GET" && (path === "/" || path === "/health")) {
      return Response.json({
        service: "insta-reel-cron",
        status: "ok",
        schedules: UTC_SCHEDULE_TABLE.map((s) => ({
          utc: `${String(s.hour).padStart(2, "0")}:${String(s.minute).padStart(2, "0")}${s.day === 0 ? " SUN" : ""}`,
          label: s.label,
          workflow: s.workflow,
          inputs: s.inputs,
          ...(s.dateInputOverrides ? { dateInputOverrides: s.dateInputOverrides } : {}),
        })),
        telegram_webhook: Boolean(env.TELEGRAM_BOT_TOKEN && env.TELEGRAM_CHAT_ID),
      });
    }

    if (
      request.method === "POST" &&
      (path === "/telegram-webhook" || path.startsWith("/telegram-webhook/"))
    ) {
      const configuredSecret = String(env.TELEGRAM_WEBHOOK_SECRET || "").trim();
      if (configuredSecret) {
        const headerSecret = String(request.headers.get("X-Telegram-Bot-Api-Secret-Token") || "").trim();
        const pathSecret = path.startsWith("/telegram-webhook/")
          ? path.slice("/telegram-webhook/".length).trim()
          : "";
        if (!constantTimeEqual(headerSecret, configuredSecret) && !constantTimeEqual(pathSecret, configuredSecret)) {
          return Response.json({ error: "Forbidden" }, { status: 403 });
        }
      }

      let update = null;
      try {
        update = await request.json();
      } catch {
        return Response.json({ ok: true });
      }

      const ownerChatId = String(env.TELEGRAM_CHAT_ID || "").trim();
      const cb = update && update.callback_query ? update.callback_query : null;
      const msg = update && update.message ? update.message : null;
      const chatId = String(
        (cb && ((cb.message && cb.message.chat && cb.message.chat.id) || (cb.from && cb.from.id))) ||
          (msg && msg.chat && msg.chat.id) ||
          ""
      ).trim();

      if (!ownerChatId || !chatId || chatId !== ownerChatId) {
        return Response.json({ ok: true, ignored: true });
      }

      if (cb) {
        const cbData = String(cb.data || "");
        const cbMessageId = cb.message ? cb.message.message_id : null;

        // In-place menu navigation
        if (
          [
            "menu:home",
            "menu:upload",
            "menu:create",
            "menu:create_rs",
            "menu:story2d",
            "s2d:auto_cat",
            "s2d:custom_dur",
            "menu:edit",
            "menu:youtube",
            "menu:timings",
            "acct:upload:realsarcastic",
            "acct:upload:education",
            "acct:upload:apex",
            "acct:upload:katha",
          ].includes(cbData)
        ) {
          await answerCallbackQuery(env, cb.id, "");
          await showMenu(env, chatId, cbMessageId, buildMenuView(cbData, new Date()));
          return Response.json({ ok: true });
        }

        // 2D Story Reel category -> duration picker
        if (cbData.startsWith("s2d:cat:")) {
          const catKey = cbData.slice("s2d:cat:".length) || "relatable_funny";
          await answerCallbackQuery(env, cb.id, "");
          await showMenu(env, chatId, cbMessageId, buildStory2dDurationView(catKey));
          return Response.json({ ok: true });
        }

        // 2D Story Reel workflow dispatch
        if (cbData.startsWith("run:story2d:")) {
          const [, , mode, catKey, durStr] = cbData.split(":");
          const effMode = mode === "custom" ? "custom" : "auto";
          const effCat = catKey || "relatable_funny";
          const effDur = ["30", "45", "60"].includes(durStr) ? durStr : "45";
          const label =
            effMode === "custom"
              ? `2D Story Reel (${effDur}s · Script/Prompt)`
              : `2D Story Reel (${STORY2D_CATEGORY_LABELS[effCat] || effCat} · ${effDur}s)`;
          const hint =
            effMode === "custom"
              ? "Wait ~30–60s, then send your full script OR a topic idea! I'll show the script for your approval before rendering, then ask whether to keep in Telegram or upload to IG."
              : "Generating a fresh script, animating with emotional Hindi narration, sending it here (~2–5 min), and asking whether to keep in Telegram or upload to IG!";
          await answerCallbackQuery(env, cb.id, `Starting ${label}...`);
          await handleNamedDispatch(
            env,
            chatId,
            cbMessageId,
            "story2d_reel.yml",
            { mode: effMode, category: effCat, duration_sec: effDur, art_mode: "pro" },
            label,
            hint
          );
          return Response.json({ ok: true });
        }

        // Account-specific timings with live countdowns
        if (cbData.startsWith("time:")) {
          const acctKey = cbData.slice("time:".length) || "all";
          await answerCallbackQuery(env, cb.id, "");
          await showMenu(env, chatId, cbMessageId, buildTimingsView(acctKey, new Date()));
          return Response.json({ ok: true });
        }

        // Live multi-workflow status dashboard
        if (cbData === "menu:status" || cbData === "trigger:status") {
          await answerCallbackQuery(env, cb.id, "Checking status...");
          await showStatusDashboard(env, chatId, cbMessageId);
          return Response.json({ ok: true });
        }

        // Cancel all active workflows
        if (cbData === "menu:cancel" || cbData === "trigger:cancel") {
          await answerCallbackQuery(env, cb.id, "Stopping active runs...");
          await handleCancelAction(env, chatId);
          return Response.json({ ok: true });
        }

        // Direct account workflow dispatch buttons
        if (cbData.startsWith("run:auto_reels:")) {
          const [, , action, acct] = cbData.split(":");
          const labelMap = {
            slot_morning: "RealSarcastic 2D Funny/Sarcastic #1",
            slot_afternoon: "RealSarcastic 2D Emotional/Moral #1",
            slot_evening: "RealSarcastic 2D Funny/Sarcastic #2",
            slot_night: "RealSarcastic 2D Emotional/Moral #2",
            slot_late_night: "RealSarcastic 2D Funny/Sarcastic #3",
            insights: "RealSarcastic Weekly Insights",
          };
          const label = labelMap[action] || `RealSarcastic (${action})`;
          await answerCallbackQuery(env, cb.id, `Starting ${label}...`);
          await handleNamedDispatch(
            env,
            chatId,
            cbMessageId,
            "auto_reels.yml",
            { action, account: acct || "hi" },
            label,
            action === "insights"
              ? "Fetching latest IG insights and sending summary (~30–60s)."
              : "Downloading next unuploaded 2D Animated Reel with its original voiceover + reel_info caption and publishing (~1–2 min)."
          );
          return Response.json({ ok: true });
        }

        if (cbData.startsWith("run:education:")) {
          const [, , dryFlag] = cbData.split(":");
          const isDry = dryFlag === "true";
          const label = `Education Reel${isDry ? " (Dry-Run)" : ""}`;
          await answerCallbackQuery(env, cb.id, `Starting ${label}...`);
          await handleNamedDispatch(
            env,
            chatId,
            cbMessageId,
            "education_reels.yml",
            { dry_run: isDry },
            label,
            isDry
              ? "Picking next uncovered category from Drive and verifying locally (~1 min)."
              : "Picking next uncovered category from Drive, keeping original narration, and publishing (~1–2 min)."
          );
          return Response.json({ ok: true });
        }

        if (cbData.startsWith("run:machines:")) {
          const [, , category, dryFlag] = cbData.split(":");
          const isDry = dryFlag === "true";
          const label = `Apex Editss ${category}${isDry ? " (Dry-Run)" : ""}`;
          await answerCallbackQuery(env, cb.id, `Starting ${label}...`);
          await handleNamedDispatch(
            env,
            chatId,
            cbMessageId,
            "machines_reels.yml",
            { category, dry_run: isDry },
            label,
            isDry
              ? "Picking fresh Drive clips and rendering a preview (~2–4 min)."
              : "Picking fresh Drive clips, applying Smart Vision edits, and publishing (~2–4 min)."
          );
          return Response.json({ ok: true });
        }

        if (cbData.startsWith("run:stories:")) {
          const parts = cbData.split(":");
          // Supports both new `run:stories:<type>:<dry>` and legacy `run:stories:<dry>`
          const hasType = parts.length >= 4;
          const contentType = hasType && parts[2] === "documentary" ? "documentary" : "biography";
          const isDry = (hasType ? parts[3] : parts[2]) === "true";
          const typeLabel = contentType === "documentary" ? "Documentary" : "Biography";
          const folderHint =
            contentType === "documentary"
              ? "Real Stories/Real Documentaries/"
              : "Real Stories/Biography/";
          const label = `Katha Noir ${typeLabel}${isDry ? " (Dry-Run)" : ""}`;
          await answerCallbackQuery(env, cb.id, `Starting ${label}...`);
          await handleNamedDispatch(
            env,
            chatId,
            cbMessageId,
            "stories_reels.yml",
            { content_type: contentType, dry_run: isDry },
            label,
            isDry
              ? `Picking next unuploaded ${contentType} from ${folderHint} and verifying locally (~1 min).`
              : `Picking next unuploaded ${contentType} from ${folderHint}, preserving original audio, and publishing to @katha.noir79 (~1–2 min).`
          );
          return Response.json({ ok: true });
        }

        if (cbData.startsWith("run:youtube:")) {
          const [, , mode] = cbData.split(":");
          const infoMap = {
            short: ["Untold Real YouTube Short", "Checking Real Stories in Drive and uploading with SEO tags (~1–2 min)."],
            biopic: ["Untold Real YouTube Biopic", "Checking youtube content/biopics/ in Drive, rendering 1080p, and publishing (~6–10 min)."],
            documentary: ["Untold Real YouTube Documentary", "Checking youtube content/documentry/ in Drive, rendering 1080p, and publishing (~12–20 min)."],
          };
          const [label, hint] = infoMap[mode] || [`Untold Real (${mode})`, "Starting YouTube workflow..."];
          await answerCallbackQuery(env, cb.id, `Starting ${label}...`);
          await handleNamedDispatch(env, chatId, cbMessageId, "youtube_upload.yml", { mode }, label, hint);
          return Response.json({ ok: true });
        }

        if (cbData === "trigger:dismiss") {
          await answerCallbackQuery(env, cb.id, "Cancelled!");
          await clearInlineKeyboard(env, chatId, cbMessageId);
          await sendTelegramReply(env, chatId, "🛑 Reel creation cancelled.");
        } else if (
          cbData.startsWith("trigger:on_demand_publish") ||
          cbData.startsWith("trigger:on_demand_dry_run") ||
          cbData.startsWith("trigger:on_demand_editor") ||
          cbData.startsWith("trigger:on_demand_upload")
        ) {
          const parts = cbData.split(":");
          const action = parts[1];
          const acct = parts[2] || null;
          await answerCallbackQuery(
            env,
            cb.id,
            action === "on_demand_dry_run"
              ? "Starting (Telegram chat only)..."
              : action === "on_demand_editor"
              ? "Starting AI Reel Editor..."
              : action === "on_demand_upload"
              ? "Starting Direct Reel Uploader..."
              : "Starting (Instagram upload)..."
          );
          await clearInlineKeyboard(env, chatId, cbMessageId);
          await handleTriggerAction(env, chatId, action, acct);
        } else if (cbData.startsWith("editrate:")) {
          const parts = cbData.split(":");
          const acct = (parts[1] || "machines").trim().toLowerCase();
          const patternId = String(parts[2] || "").trim();
          const action = (parts[3] || "").trim().toLowerCase();
          if (!/^\d+$/.test(patternId)) {
            await answerCallbackQuery(env, cb.id, "Invalid edit ID.");
          } else if (action === "review") {
            await answerCallbackQuery(env, cb.id, "Reply with your review!");
            await sendTelegramReply(
              env,
              chatId,
              `✍️ [review:${acct}:${patternId}] Reply to this message with your review for Edit #${patternId} (what you liked or disliked — e.g. 'motion blur looks bad, remove split panel on luxury cars'):`,
              { force_reply: true, selective: true, input_field_placeholder: "Write your feedback..." }
            );
          } else if (["excellent", "good", "average", "worst"].includes(action)) {
            const badges = {
              excellent: "🌟 Excellent",
              good: "👍 Good",
              average: "😐 Average",
              worst: "👎 Worst (Blocked)",
            };
            await answerCallbackQuery(env, cb.id, `Saved: ${badges[action]}`);
            await editInlineKeyboard(env, chatId, cbMessageId, {
              inline_keyboard: [
                [{ text: `✅ Rated: ${badges[action]}`, callback_data: "trigger:noop" }],
                [{ text: "✍️ Add Written Review", callback_data: `editrate:${acct}:${patternId}:review` }],
              ],
            });
            await dispatchNamedWorkflow(env, "record_edit_rating.yml", {
              account: acct,
              pattern_id: patternId,
              rating: action,
              review_text: "",
            });
            await sendTelegramReply(
              env,
              chatId,
              `✍️ [review:${acct}:${patternId}] Rated Edit #${patternId} as ${badges[action]}! Updating Smart Vision now (~30s).\n\nWant to tell me WHY? Simply reply to this message with your feedback (or ignore if done).`,
              { force_reply: true, selective: true, input_field_placeholder: "Optional: tell me what to fix..." }
            );
          } else {
            await answerCallbackQuery(env, cb.id, "");
          }
        } else if (cbData.startsWith("musicrate:")) {
          const parts = cbData.split(":");
          const acct = (parts[1] || "hi").trim().toLowerCase();
          const feedbackId = String(parts[2] || "").trim();
          const action = (parts[3] || "").trim().toLowerCase();
          if (!/^\d+$/.test(feedbackId)) {
            await answerCallbackQuery(env, cb.id, "Invalid music feedback ID.");
          } else if (action === "suggest") {
            await answerCallbackQuery(env, cb.id, "Reply with the better song!");
            await sendTelegramReply(
              env,
              chatId,
              `🎵 [musicsong:${acct}:${feedbackId}] Reply to this message with the BEST song name + artist for Reel #${feedbackId} (e.g. 'Softly Karan Aujla — upbeat sarcastic vibe'):`,
              { force_reply: true, selective: true, input_field_placeholder: "Song name + artist..." }
            );
          } else if (action === "review") {
            await answerCallbackQuery(env, cb.id, "Reply with your music review!");
            await sendTelegramReply(
              env,
              chatId,
              `✍️ [musicreview:${acct}:${feedbackId}] Reply to this message with why this song worked or didn't for Reel #${feedbackId}:`,
              { force_reply: true, selective: true, input_field_placeholder: "Write your music feedback..." }
            );
          } else if (["excellent", "good", "average", "worst", "block_all"].includes(action)) {
            const badges = {
              excellent: "🌟 Excellent",
              good: "👍 Good",
              average: "😐 Average",
              worst: "👎 Worst (Blocked for Mood)",
              block_all: "🚫 Blocked (All Reels)",
            };
            await answerCallbackQuery(env, cb.id, `Saved: ${badges[action]}`);
            await editInlineKeyboard(env, chatId, cbMessageId, {
              inline_keyboard: [
                [{ text: `✅ Rated: ${badges[action]}`, callback_data: "trigger:noop" }],
                [
                  { text: "🎵 Suggest Better Song", callback_data: `musicrate:${acct}:${feedbackId}:suggest` },
                  { text: "✍️ Write Review", callback_data: `musicrate:${acct}:${feedbackId}:review` },
                ],
              ],
            });
            await dispatchNamedWorkflow(env, "record_music_rating.yml", {
              account: acct,
              feedback_id: feedbackId,
              rating: action,
              review_text: "",
              suggested_song: "",
            });
            if (["average", "worst", "block_all"].includes(action)) {
              await sendTelegramReply(
                env,
                chatId,
                `🎵 [musicsong:${acct}:${feedbackId}] Rated Music #${feedbackId} as ${badges[action]}! Training now (~30s).\n\nWhich song would have been BEST for this Reel instead? Reply with Song Name + Artist (or ignore if done).`,
                { force_reply: true, selective: true, input_field_placeholder: "Optional: better song + artist..." }
              );
            } else {
              await sendTelegramReply(
                env,
                chatId,
                `✍️ [musicreview:${acct}:${feedbackId}] Rated Music #${feedbackId} as ${badges[action]}! Training now (~30s).\n\nWant to share WHY this song matched well? Reply to this message (or ignore if done).`,
                { force_reply: true, selective: true, input_field_placeholder: "Optional: why it fit well..." }
              );
            }
          } else {
            await answerCallbackQuery(env, cb.id, "");
          }
        } else if (cbData === "trigger:noop") {
          await answerCallbackQuery(env, cb.id, "Already saved!");
        }
        return Response.json({ ok: true });
      }

      // Capture stateless written review replies for `[review:<account>:<pattern_id>]`
      const replyText = msg && msg.reply_to_message ? String(msg.reply_to_message.text || "") : "";
      const revMatch = replyText.match(/\[review:([a-z]+):(\d+)\]/i);
      if (revMatch && msg && typeof msg.text === "string" && msg.text.trim()) {
        const revAcct = revMatch[1].toLowerCase();
        const revPid = revMatch[2];
        const reviewBody = msg.text.trim().slice(0, 600);
        await dispatchNamedWorkflow(env, "record_edit_rating.yml", {
          account: revAcct,
          pattern_id: revPid,
          rating: "",
          review_text: reviewBody,
        });
        await sendTelegramReply(
          env,
          chatId,
          `🧠 Got your review for Edit #${revPid}! Distilling your rule & training Smart Vision now (~30s)...`
        );
        return Response.json({ ok: true });
      }

      // Capture stateless suggested-song replies for `[musicsong:<account>:<feedback_id>]`
      const songMatch = replyText.match(/\[musicsong:([a-z]+):(\d+)\]/i);
      if (songMatch && msg && typeof msg.text === "string" && msg.text.trim()) {
        const songAcct = songMatch[1].toLowerCase();
        const fbId = songMatch[2];
        const songBody = msg.text.trim().slice(0, 300);
        await dispatchNamedWorkflow(env, "record_music_rating.yml", {
          account: songAcct,
          feedback_id: fbId,
          rating: "",
          review_text: "",
          suggested_song: songBody,
        });
        await sendTelegramReply(
          env,
          chatId,
          `🎵 Got your better song for Music #${fbId} ("${songBody}")! Learning this vibe rule now (~30s)...`
        );
        return Response.json({ ok: true });
      }

      // Capture stateless written music review replies for `[musicreview:<account>:<feedback_id>]`
      const mRevMatch = replyText.match(/\[musicreview:([a-z]+):(\d+)\]/i);
      if (mRevMatch && msg && typeof msg.text === "string" && msg.text.trim()) {
        const mRevAcct = mRevMatch[1].toLowerCase();
        const fbId = mRevMatch[2];
        const mRevBody = msg.text.trim().slice(0, 600);
        await dispatchNamedWorkflow(env, "record_music_rating.yml", {
          account: mRevAcct,
          feedback_id: fbId,
          rating: "",
          review_text: mRevBody,
          suggested_song: "",
        });
        await sendTelegramReply(
          env,
          chatId,
          `🧠 Got your music review for #${fbId}! Distilling your taste rule now (~30s)...`
        );
        return Response.json({ ok: true });
      }

      const parsed = parseTelegramTrigger(msg ? msg.text : "");
      if (!parsed) {
        return Response.json({ ok: true });
      }

      if (parsed.kind === "menu") {
        await showMenu(env, chatId, null, buildMenuView("menu:home", new Date()));
        return Response.json({ ok: true });
      }

      if (parsed.kind === "menu_upload") {
        await showMenu(env, chatId, null, buildMenuView("menu:upload", new Date()));
        return Response.json({ ok: true });
      }

      if (parsed.kind === "menu_create") {
        await showMenu(env, chatId, null, buildMenuView("menu:create", new Date()));
        return Response.json({ ok: true });
      }

      if (parsed.kind === "menu_story2d") {
        await showMenu(env, chatId, null, buildMenuView("menu:story2d", new Date()));
        return Response.json({ ok: true });
      }

      if (parsed.kind === "menu_edit") {
        await showMenu(env, chatId, null, buildMenuView("menu:edit", new Date()));
        return Response.json({ ok: true });
      }

      if (parsed.kind === "menu_youtube") {
        await showMenu(env, chatId, null, buildMenuView("menu:youtube", new Date()));
        return Response.json({ ok: true });
      }

      if (parsed.kind === "timings") {
        await showMenu(env, chatId, null, buildMenuView("menu:timings", new Date()));
        return Response.json({ ok: true });
      }

      if (parsed.kind === "ask_delivery") {
        await handleAskDelivery(env, chatId, parsed.account);
        return Response.json({ ok: true });
      }

      if (parsed.kind === "status") {
        await showStatusDashboard(env, chatId, null);
        return Response.json({ ok: true });
      }

      if (parsed.kind === "youtube_documentary") {
        await handleNamedDispatch(
          env,
          chatId,
          null,
          "youtube_upload.yml",
          { mode: "documentary" },
          "Untold Real YouTube Documentary",
          "Checking youtube content/documentry/ in Drive, rendering 1080p, and publishing (~12–20 min)."
        );
        return Response.json({ ok: true });
      }

      if (parsed.kind === "youtube_biopic") {
        await handleNamedDispatch(
          env,
          chatId,
          null,
          "youtube_upload.yml",
          { mode: "biopic" },
          "Untold Real YouTube Biopic",
          "Checking youtube content/biopics/ in Drive, rendering 1080p, and publishing (~6–10 min)."
        );
        return Response.json({ ok: true });
      }

      if (parsed.kind === "cancel") {
        await handleCancelAction(env, chatId);
        return Response.json({ ok: true });
      }

      await handleTriggerAction(env, chatId, parsed.action, parsed.account);
      return Response.json({ ok: true });
    }

    return Response.json({ error: "Not found" }, { status: 404 });
  },

  async scheduled(event, env) {
    const now = new Date(event.scheduledTime || Date.now());
    const utcHour = now.getUTCHours();
    const utcMinute = now.getUTCMinutes();
    const utcDay = now.getUTCDay();
    const utcDate = now.toISOString().slice(0, 10);
    const timeMatches = UTC_SCHEDULE_TABLE.filter(
      (s) => s.hour === utcHour && s.minute === utcMinute && (s.day === null || s.day === utcDay)
    );
    const matches = timeMatches.filter((s) => {
      if (s.skipDate && s.skipDate === utcDate) {
        console.log(`Skipping ${s.label} on ${utcDate} (one-time skipDate guard)`);
        return false;
      }
      if (s.docDayStart && typeof s.onlyOnDocDay === "boolean") {
        const isDocDay = isAlternatingDay(utcDate, s.docDayStart);
        if (s.onlyOnDocDay !== isDocDay) {
          return false;
        }
      }
      return true;
    });
    if (!matches.length) {
      return;
    }
    const defaultAccount = env.DEFAULT_ACCOUNT || "hi";
    for (const job of matches) {
      const dateExtra = (job.dateInputOverrides && job.dateInputOverrides[utcDate]) || {};
      const inputs = job.workflow === "auto_reels.yml"
        ? { ...job.inputs, ...dateExtra, account: dateExtra.account || job.inputs.account || defaultAccount }
        : { ...job.inputs, ...dateExtra };
      const repo = await dispatchNamedWorkflow(env, job.workflow, inputs);
      console.log(`Dispatched ${repo} ${job.workflow} (${job.label}) inputs=${JSON.stringify(inputs)}`);
    }
  },
};

export {
  parseTelegramTrigger,
  formatUtcToIst12h,
  computeNextSlotSummary,
  buildTimingsView,
  buildMenuView,
  formatStatusDashboard,
};
