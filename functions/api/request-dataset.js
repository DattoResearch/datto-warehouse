/**
 * Cloudflare Pages Function: POST /api/request-dataset
 * Validates custom dataset requests, applies basic IP rate-limiting, persists to KV, and optionally notifies webhook.
 */
import { fireAndForget, sendTicketConfirmation } from '../_lib/email_brevo.js';

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
    },
  });
}

export async function onRequestPost(context) {
  const { request, env, ctx } = context;

  let body;
  try {
    body = await request.json();
  } catch {
    return jsonResponse({ error: 'Invalid JSON request body.' }, 400);
  }

  const domain = String(body.domain || '').trim();
  const formats = String(body.formats || '').trim();
  const contact = String(body.contact || '').trim();

  if (!domain || !formats || !contact) {
    return jsonResponse({ error: 'All fields (domain, formats, contact) are required.' }, 400);
  }

  if (domain.length > 300 || formats.length > 300 || contact.length > 200) {
    return jsonResponse({ error: 'Input exceeds maximum allowed character length.' }, 400);
  }

  const clientIp = request.headers.get('CF-Connecting-IP') || 'unknown';
  if (env.USED_TX_KV) {
    const rateKey = `rl:${clientIp}`;
    const currentCount = parseInt((await env.USED_TX_KV.get(rateKey)) || '0', 10);
    if (currentCount >= 5) {
      return jsonResponse({ error: 'Too many requests. Please wait a minute before submitting again.' }, 429);
    }
    await env.USED_TX_KV.put(rateKey, String(currentCount + 1), { expirationTtl: 60 });
  }

  const timestamp = Date.now();
  const requestId = `req:${timestamp}`;
  const record = {
    request_id: requestId,
    domain,
    formats,
    contact,
    ip: clientIp,
    submitted_at: new Date(timestamp).toISOString(),
  };

  if (env.USED_TX_KV) {
    await env.USED_TX_KV.put(requestId, JSON.stringify(record));
  }

  // Confirm receipt for email contacts; skip silently for other contact strings.
  if (/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(contact)) {
    fireAndForget(ctx, sendTicketConfirmation(env, { to: contact, ticketId: requestId, domain, formats }));
  }

  if (env.DISCORD_OR_TELEGRAM_WEBHOOK_URL) {
    try {
      await fetch(env.DISCORD_OR_TELEGRAM_WEBHOOK_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          content: `New Datto Custom Dataset Request (${requestId})`,
          text: `New Datto Custom Dataset Request\nDomain: ${domain}\nFormats: ${formats}\nContact: ${contact}`,
          record,
        }),
      });
    } catch {
      // Do not fail the user submission if optional webhook delivery errors
    }
  }

  return jsonResponse({
    ok: true,
    request_id: requestId,
    message: 'Custom dataset request saved successfully.',
  });
}
