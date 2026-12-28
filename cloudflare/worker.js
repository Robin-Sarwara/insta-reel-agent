/**
 * Free Cloudflare Worker Cron Trigger + On-Demand Telegram Webhook for Autonomous Instagram Reels.
 * Uses 2 Cloudflare cron triggers (`7,17,37,47 * * * *` and `41 17 * * SUN`) to dispatch exact IST times:
 *   RealSarcastic (`auto_reels.yml`, 4x daily + Sun Insights):
 *     - 02:47 UTC -> 08:17 IST (slot_morning   -> reel-1)
 *     - 07:07 UTC -> 12:37 IST (slot_afternoon -> reel-2)
 *     - 11:37 UTC -> 17:07 IST (slot_evening   -> reel-3)
 *     - 15:07 UTC -> 20:37 IST (slot_night     -> reel-4)
 *     - 17:41 UTC SUN -> Sun 23:11 IST (insights)
 *   Apex Editss (`machines_reels.yml`, 4x daily: 2 Cars + 2 Bikes):
 *     - 04:17 UTC -> 09:47 IST (Cars #1)
 *     - 08:17 UTC -> 13:47 IST (Bikes #1)
 *     - 12:47 UTC -> 18:17 IST (Cars #2)
 *     - 16:17 UTC -> 21:47 IST (Bikes #2)
 *   Untold Real YouTube (`youtube_upload.yml`, 4x daily within free 10k API quota):
 *     - 05:37 UTC -> 11:07 IST (Short #1 — Real Stories)
 *     - 09:07 UTC -> 14:37 IST (Biopic #1 — 1080p Long-Form)
 *     - 13:17 UTC -> 18:47 IST (Alternates starting 2026-12-29: Documentary on doc days, Short #2 on non-doc days!)
 *     - 15:47 UTC -> 21:17 IST (Biopic #2 — 1080p Long-Form)
 * Also listens on POST /telegram-webhook for owner commands (`create reel`, `reel`, `/reel`, `/dryrun`, `youtube`, `biopic`, `documentary`).
 */

function isAlternatingDay(utcDateStr, startDateStr) {
  const cur = Date.parse(`${utcDateStr}T00:00:00Z`);
  const start = Date.parse(`${startDateStr}T00:00:00Z`);
  if (Number.isNaN(cur) || Number.isNaN(start) || cur < start) return false;
  const diffDays = Math.round((cur - start) / 86400000);
  return diffDays % 2 === 0;
}

const UTC_SCHEDULE_TABLE = [
  // RealSarcastic (hindiquotes) — 4 Reels/day + Sun Insights
  { hour: 2, minute: 47, day: null, workflow: "auto_reels.yml", label: "08:17 IST RealSarcastic reel-1", inputs: { action: "slot_morning", account: "hi" } },
  { hour: 7, minute: 7, day: null, workflow: "auto_reels.yml", label: "12:37 IST RealSarcastic reel-2", inputs: { action: "slot_afternoon", account: "hi" } },
  { hour: 11, minute: 37, day: null, workflow: "auto_reels.yml", label: "17:07 IST RealSarcastic reel-3", inputs: { action: "slot_evening", account: "hi" } },
  { hour: 15, minute: 7, day: null, workflow: "auto_reels.yml", label: "20:37 IST RealSarcastic reel-4", inputs: { action: "slot_night", account: "hi" } },
  { hour: 17, minute: 41, day: 0, workflow: "auto_reels.yml", label: "Sun 23:11 IST RealSarcastic insights", inputs: { action: "insights", account: "hi" } },
  // Apex Editss — 4 Reels/day (2 Cars + 2 Bikes alternating)
  { hour: 4, minute: 17, day: null, workflow: "machines_reels.yml", label: "09:47 IST Apex Editss Cars #1", inputs: { category: "Cars" } },
  { hour: 8, minute: 17, day: null, workflow: "machines_reels.yml", label: "13:47 IST Apex Editss Bikes #1", inputs: { category: "Bikes" } },
  { hour: 12, minute: 47, day: null, workflow: "machines_reels.yml", label: "18:17 IST Apex Editss Cars #2", inputs: { category: "Cars" } },
  { hour: 16, minute: 17, day: null, workflow: "machines_reels.yml", label: "21:47 IST Apex Editss Bikes #2", inputs: { category: "Bikes" } },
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

async function getActiveWorkflowRun(env) {
  const repo = env.GH_REPO || "Robin-Sarwara/insta-reel-agent";
  try {
    const resp = await fetch(
      `https://api.github.com/repos/${repo}/actions/workflows/auto_reels.yml/runs?per_page=5`,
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
    .replace(/\s+/g, " ");
  if (!cleaned) return null;

  if (["/start", "/help", "help", "menu"].includes(cleaned)) {
    return { kind: "menu", account: null };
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
    return { kind: "trigger", action: "on_demand_editor", account };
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
    return { kind: "trigger", action: "on_demand_upload", account };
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
    return { kind: "youtube_upload" };
  }

  const publishTriggers = new Set([
    "/reel",
    "reel",
    "create reel",
    "make reel",
    "new reel",
    "generate reel",
    "start reel",
    "post reel",
    "/create",
  ]);
  if (publishTriggers.has(base)) {
    return { kind: "ask_delivery", account };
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
      `⏳ A Reel Agent run is already ${activeRun.status}! Please wait for its Telegram picker buttons or let it finish first.${runUrl}`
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
  const { activeRun } = await getActiveWorkflowRun(env);
  if (!activeRun) {
    await sendTelegramReply(env, chatId, "ℹ️ No AI Reel Agent run is currently running.");
    return;
  }
  const cancelled = await cancelWorkflowRun(env, activeRun.id);
  if (cancelled) {
    const label = activeRun.run_number || activeRun.id;
    await sendTelegramReply(env, chatId, `🛑 Cancelled active AI Reel Agent run (#${label}).`);
    return;
  }
  await sendTelegramReply(
    env,
    chatId,
    "⚠️ Could not cancel the workflow via GitHub API (check GH_TOKEN Actions write permission), or tap ❌ Cancel on the active Telegram buttons."
  );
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
        } else if (cbData === "trigger:noop") {
          await answerCallbackQuery(env, cb.id, "Already saved!");
        } else if (cbData === "trigger:status") {
          await answerCallbackQuery(env, cb.id, "Checking status...");
          const { activeRun, latestRun } = await getActiveWorkflowRun(env);
          const refRun = activeRun || latestRun;
          const summary = refRun
            ? `📊 Latest Reel Agent run: ${refRun.status}${refRun.conclusion ? ` (${refRun.conclusion})` : ""}\n${refRun.html_url || ""}`.trim()
            : "📊 No recent Reel Agent runs found.";
          await sendTelegramReply(env, chatId, summary);
        } else if (cbData === "trigger:cancel") {
          await answerCallbackQuery(env, cb.id, "Stopping Reel Agent...");
          await handleCancelAction(env, chatId);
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

      const parsed = parseTelegramTrigger(msg ? msg.text : "");
      if (!parsed) {
        return Response.json({ ok: true });
      }

      if (parsed.kind === "menu") {
        await sendTelegramReply(
          env,
          chatId,
          "🎬 Insta Reel Agent On-Demand Trigger\n\nSend any of these anytime (scheduled 4x/day runs upload straight to Instagram):\n• create reel or reel or /reel — Ask Direct IG Upload vs Telegram Chat Only\n• dry run or /dryrun — Create for Telegram Chat Only (silent unless you ask for music)\n• edit or edit reel or /edit — Open AI Video/Reel Editor (upload media + voice/text)\n• upload or upload reel or /upload — Send a finished Reel to auto-write caption/tags & publish to IG\n• cancel or /cancel — Stop any running Reel session\n• /status — Check running workflow status\n\nOr tap a quick button below:",
          {
            inline_keyboard: [
              [{ text: "📤 Direct Upload to Instagram", callback_data: "trigger:on_demand_publish" }],
              [{ text: "💬 Send in Telegram Chat Only", callback_data: "trigger:on_demand_dry_run" }],
              [{ text: "✂️ AI Video / Reel Editor", callback_data: "trigger:on_demand_editor" }],
              [{ text: "⬆️ Upload My Reel to Instagram", callback_data: "trigger:on_demand_upload" }],
              [{ text: "🛑 Cancel Running Reel", callback_data: "trigger:cancel" }],
              [{ text: "📊 Check Status", callback_data: "trigger:status" }],
            ],
          }
        );
        return Response.json({ ok: true });
      }

      if (parsed.kind === "ask_delivery") {
        await handleAskDelivery(env, chatId, parsed.account);
        return Response.json({ ok: true });
      }

      if (parsed.kind === "status") {
        const { activeRun, latestRun } = await getActiveWorkflowRun(env);
        const refRun = activeRun || latestRun;
        const summary = refRun
          ? `📊 Latest Reel Agent run: ${refRun.status}${refRun.conclusion ? ` (${refRun.conclusion})` : ""}\n${refRun.html_url || ""}`.trim()
          : "📊 No recent Reel Agent runs found.";
        await sendTelegramReply(env, chatId, summary);
        return Response.json({ ok: true });
      }

      if (parsed.kind === "youtube_upload") {
        await dispatchNamedWorkflow(env, "youtube_upload.yml", { mode: "short" });
        await sendTelegramReply(
          env,
          chatId,
          "▶️ Triggered YouTube Shorts Publisher! Checking Real Stories in Drive and uploading the next Short with SEO tags (~1–2 min)."
        );
        return Response.json({ ok: true });
      }

      if (parsed.kind === "youtube_documentary") {
        await dispatchNamedWorkflow(env, "youtube_upload.yml", { mode: "documentary" });
        await sendTelegramReply(
          env,
          chatId,
          "🏔️ Triggered YouTube Long-Form Documentary Assembler! Checking youtube content/documentry/ in Drive, rendering 1080p, and publishing (~12–20 min)."
        );
        return Response.json({ ok: true });
      }

      if (parsed.kind === "youtube_biopic") {
        await dispatchNamedWorkflow(env, "youtube_upload.yml", { mode: "biopic" });
        await sendTelegramReply(
          env,
          chatId,
          "🎬 Triggered YouTube Long-Form Biopic Assembler! Checking youtube content/biopics/ in Drive, rendering 1080p, and publishing (~6–10 min)."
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
      const inputs = job.workflow === "auto_reels.yml"
        ? { ...job.inputs, account: job.inputs.account || defaultAccount }
        : { ...job.inputs };
      const repo = await dispatchNamedWorkflow(env, job.workflow, inputs);
      console.log(`Dispatched ${repo} ${job.workflow} (${job.label}) inputs=${JSON.stringify(inputs)}`);
    }
  },
};
