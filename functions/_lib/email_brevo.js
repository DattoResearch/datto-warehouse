/**
 * Brevo transactional email (server-side only).
 *
 * Contract: NEVER throw, never log a secret, never block a payment. When
 * BREVO_API_KEY or a sender address is missing, every helper returns
 * { ok: false, skipped: true } and the checkout keeps working.
 */

export const BREVO_ENDPOINT = 'https://api.brevo.com/v3/smtp/email';
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export function emailConfigured(env) {
  return Boolean(env && env.BREVO_API_KEY && (env.BREVO_FROM_EMAIL || env.BREVO_SENDER_EMAIL));
}

export function emailSender(env) {
  const email = String(env?.BREVO_FROM_EMAIL || env?.BREVO_SENDER_EMAIL || '').trim();
  const name = String(env?.BREVO_FROM_NAME || env?.BREVO_SENDER_NAME || 'Datto Research').trim();
  return email ? { email, name } : null;
}

export function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

/** Run a promise without delaying the HTTP response. */
export function fireAndForget(ctx, task) {
  const promise = Promise.resolve(task).catch(() => {});
  if (ctx && typeof ctx.waitUntil === 'function') {
    ctx.waitUntil(promise);
    return;
  }
  // In tests / non-Worker runtimes there is no waitUntil; never leak a rejection.
  void promise;
}

export async function sendEmail(env, { to, toName = '', subject, htmlContent, textContent, tags = [] }) {
  if (!emailConfigured(env)) return { ok: false, skipped: true, reason: 'not_configured' };
  const recipient = String(to || '').trim();
  if (!EMAIL_RE.test(recipient)) return { ok: false, skipped: true, reason: 'no_recipient' };

  const sender = emailSender(env);
  if (!sender) return { ok: false, skipped: true, reason: 'no_sender' };

  const body = {
    sender,
    to: [{ email: recipient, ...(toName ? { name: String(toName).slice(0, 120) } : {}) }],
    subject: String(subject || 'Datto Research').slice(0, 240),
    htmlContent: String(htmlContent || ''),
    textContent: String(textContent || ''),
  };
  if (Array.isArray(tags) && tags.length) body.tags = tags.slice(0, 5).map((t) => String(t).slice(0, 40));

  try {
    const init = {
      method: 'POST',
      headers: {
        'api-key': env.BREVO_API_KEY,
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify(body),
    };
    if (typeof AbortSignal !== 'undefined' && typeof AbortSignal.timeout === 'function') {
      init.signal = AbortSignal.timeout(8000);
    }
    const res = await fetch(BREVO_ENDPOINT, init);
    if (!res.ok) return { ok: false, error: 'email_provider_error', status: res.status };
    const payload = await res.json().catch(() => ({}));
    return { ok: true, message_id: payload.messageId || null };
  } catch {
    // Network failure, timeout, or a provider outage: payments must still succeed.
    return { ok: false, error: 'email_delivery_failed' };
  }
}

export async function fetchManifest(origin, slug, env = null) {
  if (!origin || !slug) return null;
  try {
    const url = new URL(`/data/companions/${encodeURIComponent(slug)}.manifest.json`, origin);
    const init = {};
    if (typeof AbortSignal !== 'undefined' && typeof AbortSignal.timeout === 'function') {
      init.signal = AbortSignal.timeout(2500);
    }
    // Pages Functions may expose the static asset binding; use it when present,
    // otherwise a same-origin subrequest serves the same JSON.
    const res =
      env && env.ASSETS && typeof env.ASSETS.fetch === 'function'
        ? await env.ASSETS.fetch(new Request(url.toString(), init))
        : await fetch(url.toString(), init);
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

function humanBytes(bytes) {
  const n = Number(bytes || 0);
  if (!n) return 'size available in your receipt';
  return `${(n / 1e6).toFixed(1)} MB`;
}

export function orderReceiptText({ product, grantId, manifest, origin }) {
  const slug = product?.slug || '';
  const title = product?.title || slug;
  const sha = manifest?.sha256 || '(see the dataset manifest)';
  const included = Array.isArray(product?.included_slugs) ? product.included_slugs : [];
  const lines = [
    `Thanks for buying ${title}.`,
    '',
    `Grant ID: ${grantId}`,
    `Dataset : ${slug}`,
    `Size    : ${humanBytes(manifest?.bytes)}`,
    `SHA-256 : ${sha}`,
    '',
  ];
  if (included.length > 1) {
    lines.push(`This bundle unlocks ${included.length} packs:`);
    for (const s of included) lines.push(`  - ${s}`);
    lines.push('', 'Pull any unlocked pack with:');
    for (const s of included.slice(0, 8)) lines.push(`  datto pull ${s} --grant ${grantId}`);
    if (included.length > 8) lines.push(`  … plus ${included.length - 8} more (same grant)`);
  } else {
    lines.push('Pull it with the Datto CLI:', `  datto pull ${slug} --grant ${grantId}`);
  }
  lines.push(
    '',
    `Unlock & download page: ${origin}/checkout.html?slug=${slug}`,
    '',
    'Keep this grant private. It unlocks up to 12 downloads for 7 days.',
    'If the SHA-256 does not match, stop and reply to this email — nothing is charged twice.'
  );
  return lines.join('\n');
}

export function orderReceiptHtml({ product, grantId, manifest, origin }) {
  const slug = escapeHtml(product?.slug || '');
  const title = escapeHtml(product?.title || product?.slug || 'your dataset');
  const grant = escapeHtml(grantId);
  const sha = escapeHtml(manifest?.sha256 || '(see the dataset manifest)');
  const size = escapeHtml(humanBytes(manifest?.bytes));
  const link = `${escapeHtml(origin)}/checkout.html?slug=${encodeURIComponent(product?.slug || '')}`;
  const included = Array.isArray(product?.included_slugs) ? product.included_slugs : [];
  const bundleBlock = included.length > 1
    ? `<p style="margin:20px 0 8px;color:#b9c0d0">This bundle unlocks <strong>${included.length} packs</strong>:</p><ul style="margin:0 0 20px 18px;padding:0;color:#b9c0d0;font-size:13px;line-height:1.8">${included.map((s) => `<li><code>${escapeHtml(s)}</code></li>`).join('')}</ul>`
    : '';
  const pullCommands = included.length > 1
    ? included.slice(0, 8).map((s) => `datto pull ${s} --grant ${grant}`).join('\n')
    : `datto pull ${slug} --grant ${grant}`;
  return `<!doctype html>
<html><body style="margin:0;background:#0b0d12;font-family:ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#e7e9ee">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#0b0d12;padding:28px 12px">
    <tr><td align="center">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#12151d;border:1px solid #232838;border-radius:16px;padding:28px">
        <tr><td>
          <p style="margin:0 0 6px;font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:#8b93a7">Datto Research</p>
          <h1 style="margin:0 0 10px;font-size:24px;line-height:1.25">Your dataset is ready</h1>
          <p style="margin:0 0 20px;color:#b9c0d0">Thanks for buying <strong>${title}</strong>. Your payment was verified server-side and a download grant was issued.</p>
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#0b0d12;border:1px solid #232838;border-radius:12px;padding:16px;font-size:14px">
            <tr><td style="color:#8b93a7;padding:4px 0">Grant ID</td><td style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace;word-break:break-all">${grant}</td></tr>
            <tr><td style="color:#8b93a7;padding:4px 0">Dataset</td><td style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace">${slug}</td></tr>
            <tr><td style="color:#8b93a7;padding:4px 0">Size</td><td>${size}</td></tr>
            <tr><td style="color:#8b93a7;padding:4px 0">SHA-256</td><td style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace;word-break:break-all">${sha}</td></tr>
          </table>
          <p style="margin:20px 0 8px;color:#b9c0d0">Pull and verify it:</p>
          <pre style="margin:0 0 20px;padding:14px;background:#0b0d12;border:1px solid #232838;border-radius:10px;overflow:auto;font-size:13px"><code>${escapeHtml(pullCommands)}</code></pre>
          ${bundleBlock}
          <p style="margin:0 0 20px"><a href="${link}" style="display:inline-block;background:#6d8cff;color:#070a12;text-decoration:none;font-weight:700;padding:11px 18px;border-radius:10px">Open Unlock &amp; Download</a></p>
          <p style="margin:0;color:#8b93a7;font-size:12px;line-height:1.6">Keep this grant private. It unlocks up to 12 downloads for 7 days. If the SHA-256 does not match, stop and reply to this email — nothing is charged twice.</p>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body></html>`;
}

/** Send the post-purchase receipt. Never throws, never blocks the response. */
export async function sendOrderReceipt(env, { to, toName = '', product, grantId, origin = '', method = '' }) {
  if (!emailConfigured(env)) return { ok: false, skipped: true, reason: 'not_configured' };
  const manifest = origin ? await fetchManifest(origin, product?.slug, env) : null;
  return sendEmail(env, {
    to,
    toName,
    subject: `Your Datto download is ready — ${product?.title || product?.slug || 'dataset'}`,
    htmlContent: orderReceiptHtml({ product, grantId, manifest, origin }),
    textContent: orderReceiptText({ product, grantId, manifest, origin }),
    tags: ['order-receipt', method].filter(Boolean),
  });
}

/** Confirm that an anomaly / schema ticket was received. */
export async function sendTicketConfirmation(env, { to, ticketId, domain = '', formats = '' }) {
  const id = escapeHtml(ticketId);
  const subject = `Datto received your data report (${String(ticketId || '').slice(0, 40)})`;
  const textContent = [
    'We received your data anomaly / schema report.',
    '',
    `Ticket: ${ticketId}`,
    domain ? `Domain: ${domain}` : '',
    formats ? `Formats: ${formats}` : '',
    '',
    'A human will review it and reply to this address. No payment is involved.',
  ]
    .filter(Boolean)
    .join('\n');
  const htmlContent = `<!doctype html><html><body style="font-family:ui-sans-serif,system-ui,sans-serif;color:#1a1d26">
  <h2 style="margin:0 0 8px">Report received</h2>
  <p style="margin:0 0 12px">We received your data anomaly / schema report.</p>
  <p style="margin:0 0 4px"><strong>Ticket:</strong> ${id}</p>
  ${domain ? `<p style="margin:0 0 4px"><strong>Domain:</strong> ${escapeHtml(domain)}</p>` : ''}
  ${formats ? `<p style="margin:0 0 4px"><strong>Formats:</strong> ${escapeHtml(formats)}</p>` : ''}
  <p style="margin:12px 0 0;color:#5b6172">A human will review it and reply to this address. No payment is involved.</p>
</body></html>`;
  return sendEmail(env, { to, subject, htmlContent, textContent, tags: ['data-report'] });
}
