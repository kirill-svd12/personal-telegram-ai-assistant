const MODELS = new Set([
  '@cf/zai-org/glm-4.7-flash',
  '@cf/openai/gpt-oss-120b',
  '@cf/meta/llama-3.2-11b-vision-instruct',
  '@cf/openai/whisper-large-v3-turbo',
]);

function json(value, status = 200) {
  return new Response(JSON.stringify(value), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' },
  });
}

function equalSecret(actual, expected) {
  if (!actual || !expected || actual.length !== expected.length) return false;
  let difference = 0;
  for (let i = 0; i < actual.length; i++) difference |= actual.charCodeAt(i) ^ expected.charCodeAt(i);
  return difference === 0;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === '/health') return json({ ok: true });
    if (request.method !== 'POST') return json({ success: false, error: 'Method not allowed' }, 405);
    if (!env.GATEWAY_SECRET) return json({ success: false, error: 'Not configured' }, 503);
    const authorization = request.headers.get('Authorization') || '';
    if (!equalSecret(authorization, `Bearer ${env.GATEWAY_SECRET}`)) {
      return json({ success: false, error: 'Unauthorized' }, 401);
    }
    if (Number(request.headers.get('Content-Length') || 0) > 8_000_000) {
      return json({ success: false, error: 'Request too large' }, 413);
    }
    try {
      const body = await request.json();
      if (url.pathname === '/query') {
        const { sql, params = [] } = body;
        if (typeof sql !== 'string' || sql.length > 100_000 || !Array.isArray(params) || params.length > 100) {
          return json({ success: false, error: 'Invalid query' }, 400);
        }
        const statement = env.DB.prepare(sql).bind(...params);
        const isRead = /^\s*(SELECT|PRAGMA|WITH)\b/i.test(sql);
        const result = isRead ? await statement.all() : await statement.run();
        return json({ success: true, result: [{ success: true, results: result.results || [], meta: result.meta || {} }] });
      }
      if (url.pathname === '/ai') {
        if (!MODELS.has(body.model) || !body.payload || typeof body.payload !== 'object') {
          return json({ success: false, error: 'Invalid model request' }, 400);
        }
        const result = await env.AI.run(body.model, body.payload);
        return json({ success: true, result });
      }
      return json({ success: false, error: 'Not found' }, 404);
    } catch (error) {
      return json({ success: false, error: 'Request failed' }, 500);
    }
  },
};
