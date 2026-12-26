/**
 * Free Cloudflare Worker Cron Trigger + On-Demand Telegram Webhook for Autonomous Instagram Reels.
 * Dispatches GitHub Actions `auto_reels.yml` at exact IST minutes (4x daily autonomous Drive upload + Sun Insights):
 *   - 47 2 * * *    -> 08:17 IST (slot_morning   -> reel-1)
 *   - 7 7 * * *     -> 12:37 IST (slot_afternoon -> reel-2)
 *   - 37 11 * * *   -> 17:07 IST (slot_evening   -> reel-3)
 *   - 7 15 * * *    -> 20:37 IST (slot_night     -> reel-4)
 *   - 41 17 * * SUN -> Sun 23:11 IST (insights)
 * Also listens on POST /telegram-webhook for owner commands (`create reel`, `reel`, `/reel`, `/dryrun`).
 */

const CRON_ACTION_MAP = {
  "47 2 * * *": "slot_morning",
  "7 7 * * *": "slot_afternoon",
  "37 11 * * *": "slot_evening",
  "7 15 * * *": "slot_night",
  "41 17 * * SUN": "insights",
};

function constantTimeEqual(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) {
    diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  }
  return diff === 0;
}

async function dispatchWorkflow(env, action, account) {
  const repo = env.GH_REPO || "Robin-Sarwara/insta-reel-agent";
  const resp = await fetch(
    `https://api.github.com/repos/${repo}/actions/workflows/auto_reels.yml/dispatches`,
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
        inputs: {
          action,
          account,
        },
      }),
    }
  );
  if (!resp.ok) {
    const body = await resp.text();
    throw new Error(`GitHub workflow_dispatch failed for action="${action}": ${resp.status} ${body}`);
  }
  return repo;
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

async function clearInlineKeyboard(env, chatId, messageId) {
  if (!env.TELEGRAM_BOT_TOKEN || !chatId || !messageId) return;
  await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/editMessageReplyMarkup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      chat_id: chatId,
      message_id: messageId,
      reply_markup: { inline_keyboard: [] },
    }),
  }).catch(() => {});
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
        schedules: Object.keys(CRON_ACTION_MAP),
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
    const action = CRON_ACTION_MAP[event.cron] || "slot_afternoon";
    const account = env.DEFAULT_ACCOUNT || "hi";
    const repo = await dispatchWorkflow(env, action, account);
    console.log(`Dispatched ${repo} workflow action=${action} account=${account} for cron=${event.cron}`);
  },
};
