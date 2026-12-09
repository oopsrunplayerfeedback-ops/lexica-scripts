// Reader feedback for LEXICA (form at /feedback/, admin page at /admin/feedback/).
//
//   POST /api/feedback                 a visitor sends feedback (same-origin only)
//   GET  /api/feedback/admin/list      } admin only: header "X-Admin-Key: <ADMIN_KEY>"
//   POST /api/feedback/admin/update    }   ADMIN_KEY is a secret set in the Cloudflare dashboard
//   POST /api/feedback/admin/delete    }
//   GET  /api/feedback/admin/export    }   CSV for Excel
//   POST /api/feedback/admin/test-mail }   send a test email
//
// Entries are stored in the FeedbackBox Durable Object (SQLite). Each new entry is emailed to
// FEEDBACK_TO through Cloudflare Email Routing (feedback-mail.js).
// Privacy: IP addresses are never stored. Only a salted hash, kept 1 hour, is used for the send limit.

import { DurableObject } from "cloudflare:workers";
import { mailFeedback, mailReady } from "./feedback-mail.js";

const LIMIT_COUNT = 5;             // at most 5 entries ...
const LIMIT_WINDOW = 10 * 60e3;    // ... per 10 minutes from one connection
const MAX_ENTRIES = 50000;         // when full, the oldest handled entries are removed first
const KINDS = ["bug", "idea", "praise"];
const STATUSES = ["new", "seen", "done"];
const FIELDS = { kind: 16, area: 60, description: 10000, media: 2000, contact: 200, page: 500, device: 300, country: 4 };
const COLUMNS = ["id", "created", "status", "kind", "area", "description", "media", "contact", "page", "device", "country", "note"];

export class FeedbackBox extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.sql.exec(`
      CREATE TABLE IF NOT EXISTS feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'new',
        kind TEXT, area TEXT, description TEXT, media TEXT, contact TEXT,
        page TEXT, device TEXT, country TEXT, note TEXT NOT NULL DEFAULT '');
      CREATE TABLE IF NOT EXISTS sends (who TEXT NOT NULL, at INTEGER NOT NULL);
      CREATE INDEX IF NOT EXISTS sends_who ON sends(who, at);
    `);
  }

  add(entry, who) {
    const now = Date.now();
    this.sql.exec("DELETE FROM sends WHERE at < ?", now - 60 * 60e3);
    const recent = this.sql.exec("SELECT COUNT(*) AS n FROM sends WHERE who = ? AND at > ?", who, now - LIMIT_WINDOW).one().n;
    if (recent >= LIMIT_COUNT) return { ok: false, error: "too_many", status: 429 };

    const clean = {};
    for (const [name, max] of Object.entries(FIELDS)) {
      clean[name] = String(entry?.[name] ?? "").replace(/\u0000/g, "").trim().slice(0, max);
    }
    if (!KINDS.includes(clean.kind)) clean.kind = "bug";
    if (clean.media && !/^https?:\/\//i.test(clean.media)) clean.media = "";
    if (clean.page && !/^https?:\/\//i.test(clean.page)) clean.page = "";
    if (clean.description.length < 3) return { ok: false, error: "empty", status: 400 };

    const total = this.sql.exec("SELECT COUNT(*) AS n FROM feedback").one().n;
    if (total >= MAX_ENTRIES) {
      this.sql.exec(`DELETE FROM feedback WHERE id IN (SELECT id FROM feedback
        ORDER BY (status = 'done') DESC, id ASC LIMIT ?)`, total - MAX_ENTRIES + 1);
    }
    const id = this.sql.exec(`INSERT INTO feedback (created, kind, area, description, media, contact, page, device, country)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id`,
      now, clean.kind, clean.area, clean.description, clean.media, clean.contact, clean.page, clean.device, clean.country).one().id;
    this.sql.exec("INSERT INTO sends (who, at) VALUES (?, ?)", who, now);
    return { ok: true, entry: { id, created: now, status: "new", ...clean } };
  }

  list({ status, kind, q, limit, before }) {
    const where = [];
    const args = [];
    if (STATUSES.includes(status)) { where.push("status = ?"); args.push(status); }
    if (KINDS.includes(kind)) { where.push("kind = ?"); args.push(kind); }
    const search = String(q || "").trim().slice(0, 100);
    if (search) {
      where.push("(description LIKE ? OR area LIKE ? OR contact LIKE ? OR page LIKE ? OR note LIKE ?)");
      for (let i = 0; i < 5; i++) args.push(`%${search}%`);
    }
    const counts = {};
    for (const row of this.sql.exec("SELECT status, COUNT(*) AS n FROM feedback GROUP BY status")) counts[row.status] = row.n;
    const size = Math.min(Math.max(parseInt(limit, 10) || 50, 1), 500);
    const from = parseInt(before, 10);
    if (Number.isFinite(from)) { where.push("id < ?"); args.push(from); }
    const filter = where.length ? "WHERE " + where.join(" AND ") : "";
    const rows = this.sql.exec(`SELECT * FROM feedback ${filter} ORDER BY id DESC LIMIT ?`, ...args, size).toArray();
    return { ok: true, rows, counts, more: rows.length === size };
  }

  update({ id, status, note }) {
    if (!this.sql.exec("SELECT id FROM feedback WHERE id = ?", Number(id)).toArray().length) return { ok: false, error: "not_found" };
    if (status !== undefined) {
      if (!STATUSES.includes(status)) return { ok: false, error: "bad_status" };
      this.sql.exec("UPDATE feedback SET status = ? WHERE id = ?", status, Number(id));
    }
    if (note !== undefined) this.sql.exec("UPDATE feedback SET note = ? WHERE id = ?", String(note).slice(0, 2000), Number(id));
    return { ok: true };
  }

  remove({ id }) {
    this.sql.exec("DELETE FROM feedback WHERE id = ?", Number(id));
    return { ok: true };
  }

  csv() {
    const cell = (value) => {
      let text = value == null ? "" : String(value);
      if (/^[=+\-@\t\r]/.test(text)) text = "'" + text;   // stop spreadsheet formulas
      return '"' + text.replace(/"/g, '""') + '"';
    };
    const lines = [COLUMNS.join(",")];
    for (const row of this.sql.exec(`SELECT ${COLUMNS.join(", ")} FROM feedback ORDER BY id ASC`)) {
      row.created = new Date(row.created).toISOString();
      lines.push(COLUMNS.map((name) => cell(row[name])).join(","));
    }
    return "﻿" + lines.join("\r\n");
  }
}

const HEADERS = {
  "Content-Type": "application/json; charset=utf-8",
  "Cache-Control": "no-store",
  "X-Content-Type-Options": "nosniff",
  "X-Robots-Tag": "noindex",
};
const reply = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: HEADERS });

function sameKey(given, expected) {
  if (typeof given !== "string" || typeof expected !== "string" || !expected) return false;
  const a = new TextEncoder().encode(given);
  const b = new TextEncoder().encode(expected);
  let diff = a.length ^ b.length;
  for (let i = 0; i < b.length; i++) diff |= (a[i] ?? 0) ^ b[i];
  return diff === 0;
}

async function hashWho(request, env) {
  const ip = request.headers.get("CF-Connecting-IP") || "unknown";
  const data = new TextEncoder().encode((env.ADMIN_KEY || "lexica-feedback") + "|" + ip);
  const digest = await crypto.subtle.digest("SHA-256", data);
  return [...new Uint8Array(digest).slice(0, 12)].map((x) => x.toString(16).padStart(2, "0")).join("");
}

export async function feedbackApi(request, env, ctx, url) {
  const box = env.FEEDBACK.get(env.FEEDBACK.idFromName("feedback"));
  const adminUrl = url.origin + "/admin/feedback/";

  if (url.pathname === "/api/feedback") {
    if (request.method !== "POST") return reply({ ok: false, error: "method" }, 405);
    // The form lives on this site, so only same-origin posts are accepted.
    const origin = request.headers.get("Origin");
    if (origin && origin !== url.origin) return reply({ ok: false, error: "origin" }, 403);
    if (Number(request.headers.get("Content-Length") || 0) > 30000) return reply({ ok: false, error: "too_large" }, 413);
    let entry;
    try { entry = await request.json(); } catch { return reply({ ok: false, error: "bad_request" }, 400); }
    if (!entry || typeof entry !== "object") return reply({ ok: false, error: "bad_request" }, 400);
    if (entry.website) return reply({ ok: true });     // honeypot: bots fill the hidden field
    entry.country = request.cf?.country || "";
    entry.device = String(request.headers.get("User-Agent") || "").slice(0, 300);
    const result = await box.add(entry, await hashWho(request, env));
    if (result.ok) {
      ctx.waitUntil(mailFeedback(env, result.entry, adminUrl).catch((error) => {
        console.log("feedback mail failed:", String(error && error.message || error));
      }));
      return reply({ ok: true, id: result.entry.id });
    }
    return reply({ ok: false, error: result.error }, result.status || 400);
  }

  if (!url.pathname.startsWith("/api/feedback/admin/")) return reply({ ok: false, error: "not_found" }, 404);
  if (!env.ADMIN_KEY) return reply({ ok: false, error: "admin_key_not_set" }, 503);
  if (!sameKey(request.headers.get("X-Admin-Key"), env.ADMIN_KEY)) {
    await new Promise((resolve) => setTimeout(resolve, 600));
    return reply({ ok: false, error: "wrong_key" }, 401);
  }
  const action = url.pathname.slice("/api/feedback/admin/".length);
  const post = request.method === "POST";
  const body = async () => { try { return (await request.json()) || {}; } catch { return {}; } };

  if (action === "list" && request.method === "GET") {
    const list = await box.list(Object.fromEntries(url.searchParams));
    return reply({ ...list, mail: mailReady(env) });
  }
  if (action === "export" && request.method === "GET") {
    return new Response(await box.csv(), {
      headers: {
        "Content-Type": "text/csv; charset=utf-8",
        "Content-Disposition": `attachment; filename="lexica-feedback-${new Date().toISOString().slice(0, 10)}.csv"`,
        "Cache-Control": "no-store",
      },
    });
  }
  if (action === "update" && post) {
    const result = await box.update(await body());
    return reply(result, result.ok ? 200 : 400);
  }
  if (action === "delete" && post) return reply(await box.remove(await body()));
  if (action === "test-mail" && post) {
    try {
      const status = await mailFeedback(env, {
        id: 0, created: Date.now(), kind: "praise",
        description: "Thư thử từ trang quản lý góp ý LEXICA. Nếu bạn đọc được thư này thì báo Gmail đã hoạt động.",
      }, adminUrl);
      return reply({ ok: status === "sent", status });
    } catch (error) {
      return reply({ ok: false, status: "failed", error: String(error && error.message || error) }, 502);
    }
  }
  return reply({ ok: false, error: "not_found" }, 404);
}
