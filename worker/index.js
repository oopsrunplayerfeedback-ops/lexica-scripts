// LEXICA Scripts – Cloudflare Worker
// Static pages are served straight from ./public (they never run this code).
// This file does two small jobs:
//   1. /api/stats  – an anonymous live visitor counter (only /api/* requests run this code).
//   2. Every 15 minutes (cron) – auto-publishing: if a scheduled post's time has come, ask Cloudflare to rebuild.
//   3. /api/feedback – reader feedback form and its admin page (see feedback.js).
//
//   POST /api/stats  -> counts this visitor, returns { online, today, total, day }
//   GET  /api/stats  -> returns the same numbers without counting
//
// Privacy: no cookies, no localStorage, no IP addresses stored. A visitor is a one-way hash of
// (daily random salt + IP + browser user-agent). The salt changes every day and is deleted,
// so hashes cannot be linked across days or turned back into an IP. Visitor rows are kept 2 days.

import { DurableObject } from "cloudflare:workers";
import { feedbackApi } from "./feedback.js";

export { FeedbackBox } from "./feedback.js";

const ONLINE_WINDOW_MS = 3 * 60 * 1000;   // "online" = active in the last 3 minutes
const TZ_OFFSET_MIN = 9 * 60;             // the day resets at midnight in this time zone (Asia/Seoul = +9h)

function dayKey(ms) {
  return new Date(ms + TZ_OFFSET_MIN * 60000).toISOString().slice(0, 10);
}

function hex(buf) {
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export class StatsCounter extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.sql.exec(`
      CREATE TABLE IF NOT EXISTS online (id TEXT PRIMARY KEY, seen INTEGER NOT NULL);
      CREATE INDEX IF NOT EXISTS online_seen ON online(seen);
      CREATE TABLE IF NOT EXISTS visits (day TEXT NOT NULL, id TEXT NOT NULL, PRIMARY KEY (day, id));
      CREATE TABLE IF NOT EXISTS days (day TEXT PRIMARY KEY, visitors INTEGER NOT NULL DEFAULT 0);
      CREATE TABLE IF NOT EXISTS salts (day TEXT PRIMARY KEY, salt TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS rebuilds (due TEXT PRIMARY KEY, tries INTEGER NOT NULL, last INTEGER NOT NULL);
    `);
    this.lastCleanup = 0;
  }

  saltFor(day) {
    const row = this.sql.exec("SELECT salt FROM salts WHERE day = ?", day).toArray()[0];
    if (row) return row.salt;
    const salt = hex(crypto.getRandomValues(new Uint8Array(16)));
    this.sql.exec("INSERT OR IGNORE INTO salts (day, salt) VALUES (?, ?)", day, salt);
    return this.sql.exec("SELECT salt FROM salts WHERE day = ?", day).one().salt;
  }

  // Auto-publishing guard: one rebuild per due time; if the post still isn't live an hour later
  // (build failed or hook unreachable), try again – at most 3 times, so a broken post can't loop forever.
  claimRebuild(due) {
    const now = Date.now();
    const row = this.sql.exec("SELECT tries, last FROM rebuilds WHERE due = ?", due).toArray()[0];
    if (row && (row.tries >= 3 || now - row.last < 60 * 60 * 1000)) return false;
    this.sql.exec(
      "INSERT INTO rebuilds (due, tries, last) VALUES (?, 1, ?) ON CONFLICT(due) DO UPDATE SET tries = tries + 1, last = excluded.last",
      due, now);
    this.sql.exec("DELETE FROM rebuilds WHERE last < ?", now - 30 * 86400000);
    return true;
  }

  async stats(visitor) {
    const now = Date.now();
    const day = dayKey(now);
    if (visitor) {
      const data = new TextEncoder().encode(`${this.saltFor(day)}|${visitor.ip}|${visitor.ua}`);
      const id = hex(await crypto.subtle.digest("SHA-256", data)).slice(0, 32);
      this.sql.exec(
        "INSERT INTO online (id, seen) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET seen = excluded.seen", id, now);
      this.sql.exec("INSERT OR IGNORE INTO visits (day, id) VALUES (?, ?)", day, id);
      if (this.sql.exec("SELECT changes() AS c").one().c > 0) {
        this.sql.exec(
          "INSERT INTO days (day, visitors) VALUES (?, 1) ON CONFLICT(day) DO UPDATE SET visitors = visitors + 1", day);
      }
    }
    if (now - this.lastCleanup > 60000) {
      this.lastCleanup = now;
      const old = dayKey(now - 2 * 86400000);
      this.sql.exec("DELETE FROM online WHERE seen < ?", now - ONLINE_WINDOW_MS);
      this.sql.exec("DELETE FROM visits WHERE day < ?", old);
      this.sql.exec("DELETE FROM salts WHERE day < ?", old);
    }
    const online = this.sql.exec("SELECT COUNT(*) AS n FROM online WHERE seen >= ?", now - ONLINE_WINDOW_MS).one().n;
    const row = this.sql.exec("SELECT visitors FROM days WHERE day = ?", day).toArray()[0];
    const total = this.sql.exec("SELECT COALESCE(SUM(visitors), 0) AS n FROM days").one().n;
    return { online, today: row ? row.visitors : 0, total, day };
  }
}

const BOT = /bot|crawl|spider|slurp|preview|headless|lighthouse|pagespeed|monitor|curl|wget|python|httpclient/i;

const JSON_HEADERS = {
  "Content-Type": "application/json; charset=utf-8",
  "Cache-Control": "no-store",
  "X-Content-Type-Options": "nosniff",
  "X-Robots-Tag": "noindex",
};

async function autoPublish(env) {
  if (!env.DEPLOY_HOOK_URL) return "no DEPLOY_HOOK_URL secret – auto-publishing is off";
  const res = await env.ASSETS.fetch(new Request("https://assets.local/next-publish.json"));
  if (!res.ok) return "next-publish.json not found";
  const { next } = await res.json();
  if (!next) return "nothing scheduled";
  if (Date.parse(next) > Date.now()) return `next post at ${next}`;
  const stub = env.STATS.get(env.STATS.idFromName("global"));
  if (!(await stub.claimRebuild(next))) return `rebuild for ${next} already requested`;
  const hook = await fetch(env.DEPLOY_HOOK_URL, { method: "POST" });
  return `rebuild requested for ${next}: HTTP ${hook.status}`;
}

export default {
  async scheduled(controller, env, ctx) {
    console.log("auto-publish:", await autoPublish(env));
  },

  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === "/api/feedback" || url.pathname.startsWith("/api/feedback/")) {
      try {
        return await feedbackApi(request, env, ctx, url);
      } catch (err) {
        console.log("feedback error:", String(err && err.message || err));
        return new Response(JSON.stringify({ ok: false, error: "unavailable" }), { status: 503, headers: JSON_HEADERS });
      }
    }
    if (url.pathname === "/api/stats") {
      const method = request.method;
      if (method !== "GET" && method !== "POST") {
        return new Response("Method not allowed", { status: 405, headers: { Allow: "GET, POST" } });
      }
      const origin = request.headers.get("Origin");
      if (method === "POST" && origin && new URL(origin).host !== url.host) {
        return new Response("Forbidden", { status: 403 });
      }
      try {
        const stub = env.STATS.get(env.STATS.idFromName("global"));
        const ua = (request.headers.get("User-Agent") || "").slice(0, 300);
        // Bots, page-speed tests and scripts read the numbers but are not counted (same list as Lucky Almanac).
        const visitor = method === "POST" && !BOT.test(ua)
          ? { ip: request.headers.get("CF-Connecting-IP") || "0", ua }
          : null;
        return new Response(JSON.stringify(await stub.stats(visitor)), { headers: JSON_HEADERS });
      } catch (err) {
        // e.g. the free daily limit is used up: the site keeps working, the counter just hides itself
        return new Response(JSON.stringify({ error: "unavailable" }), { status: 503, headers: JSON_HEADERS });
      }
    }
    if (url.pathname.startsWith("/api/")) {
      return new Response("Not found", { status: 404 });
    }
    return env.ASSETS.fetch(request);
  },
};
