// Emails each new feedback entry to your inbox through Cloudflare Email Routing
// ("send_email" binding FEEDBACK_MAIL in wrangler.jsonc).
// Recipient and sender are NOT in this repo: set them in the Cloudflare dashboard as secrets
//   FEEDBACK_TO   your Gmail (must be a verified destination address in Email Routing)
//   FEEDBACK_FROM an address on lexicascripts.com, e.g. feedback@lexicascripts.com
import { EmailMessage } from "cloudflare:email";

const SITE = "LEXICA";
const KIND_LABEL = { bug: "🐞 Báo lỗi", idea: "💡 Đề xuất", praise: "❤️ Khen / khác" };

const b64 = (text) => {
  const bytes = new TextEncoder().encode(text);
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(binary);
};
const header = (text) => `=?UTF-8?B?${b64(text)}?=`;
const wrap = (text) => text.replace(/.{1,76}/g, "$&\r\n");
const oneLine = (text) => String(text || "").replace(/[\r\n]+/g, " ").trim();
const isEmail = (text) => /^[^\s@<>()",;:]+@[^\s@<>()",;:]+\.[^\s@<>()",;:]+$/.test(text || "");

export function mailReady(env) {
  return Boolean(env.FEEDBACK_MAIL && isEmail(env.FEEDBACK_TO) && isEmail(env.FEEDBACK_FROM));
}

export async function mailFeedback(env, entry, adminUrl) {
  if (!mailReady(env)) return "not_configured";
  const kind = KIND_LABEL[entry.kind] || entry.kind;
  const subject = `[${SITE}] ${kind} #${entry.id}: ${oneLine(entry.description).slice(0, 60)}`;
  const lines = [
    `${kind}  ·  #${entry.id}  ·  ${new Date(entry.created).toLocaleString("vi-VN", { timeZone: "Asia/Seoul" })} (giờ Hàn Quốc)`,
    "",
    entry.description,
    "",
    entry.area ? `Phần liên quan: ${entry.area}` : null,
    entry.page ? `Trang: ${entry.page}` : null,
    entry.media ? `Ảnh chụp / link: ${entry.media}` : null,
    entry.contact ? `Liên hệ người gửi: ${entry.contact}` : null,
    entry.country ? `Quốc gia: ${entry.country}` : null,
    entry.device ? `Trình duyệt: ${entry.device}` : null,
    "",
    `Quản lý góp ý: ${adminUrl}`,
  ].filter((line) => line !== null);
  const replyTo = isEmail(entry.contact) ? `Reply-To: <${entry.contact}>\r\n` : "";
  const raw =
    `From: ${header(SITE + " · Góp ý")} <${env.FEEDBACK_FROM}>\r\n` +
    `To: <${env.FEEDBACK_TO}>\r\n` +
    replyTo +
    `Subject: ${header(subject)}\r\n` +
    `Date: ${new Date().toUTCString()}\r\n` +
    `Message-ID: <lexica-feedback-${entry.id}-${Date.now()}@${env.FEEDBACK_FROM.split("@")[1]}>\r\n` +
    "MIME-Version: 1.0\r\n" +
    "Content-Type: text/plain; charset=UTF-8\r\n" +
    "Content-Transfer-Encoding: base64\r\n\r\n" +
    wrap(b64(lines.join("\r\n")));
  await env.FEEDBACK_MAIL.send(new EmailMessage(env.FEEDBACK_FROM, env.FEEDBACK_TO, raw));
  return "sent";
}
