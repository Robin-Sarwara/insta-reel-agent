/**
 * Free Cloudflare Worker Cron Trigger for Autonomous Instagram Reels.
 * Dispatches GitHub Actions `auto_reels.yml` at exact IST minutes:
 *   - 37 3 * * *  -> 09:07 IST (slot_morning)
 *   - 43 9 * * *  -> 15:13 IST (slot_afternoon)
 *   - 47 15 * * * -> 21:17 IST (slot_night)
 *   - 41 17 * * SUN -> Sun 23:11 IST (insights)
 */

const CRON_ACTION_MAP = {
  "37 3 * * *": "slot_morning",
  "43 9 * * *": "slot_afternoon",
  "47 15 * * *": "slot_night",
  "41 17 * * SUN": "insights",
};

export default {
  async fetch() {
    return Response.json({
      service: "insta-reel-cron",
      status: "ok",
      schedules: Object.keys(CRON_ACTION_MAP),
    });
  },

  async scheduled(event, env) {
    const action = CRON_ACTION_MAP[event.cron] || "slot_morning";
    const repo = env.GH_REPO || "Robin-Sarwara/insta-reel-agent";
    const account = env.DEFAULT_ACCOUNT || "hi";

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
      throw new Error(
        `GitHub workflow_dispatch failed for cron="${event.cron}" action="${action}": ${resp.status} ${body}`
      );
    }
    console.log(`Dispatched ${repo} workflow action=${action} account=${account} for cron=${event.cron}`);
  },
};
