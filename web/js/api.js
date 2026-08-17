// Every call to the backend goes through here. One place to make a failure honest.

export class ApiError extends Error {
  constructor(message, status, body) {
    super(message);
    this.status = status;
    this.body = body;
  }
}

async function request(method, path, body) {
  let res;
  try {
    res = await fetch(path, {
      method,
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (err) {
    // No spinner that never ends. B9: kill the network and get a sentence.
    throw new ApiError('Could not reach the app on your own machine. Is it still running?', 0, null);
  }
  const text = await res.text();
  let data = null;
  if (text) {
    try { data = JSON.parse(text); } catch { data = text; }
  }
  if (!res.ok) {
    const detail = (data && data.detail) || res.statusText || 'Something went wrong.';
    throw new ApiError(typeof detail === 'string' ? detail : JSON.stringify(detail), res.status, data);
  }
  return data;
}

export const api = {
  get: (p) => request('GET', p),
  post: (p, b) => request('POST', p, b === undefined ? {} : b),
  put: (p, b) => request('PUT', p, b === undefined ? {} : b),
  patch: (p, b) => request('PATCH', p, b === undefined ? {} : b),
  del: (p) => request('DELETE', p),

  async upload(path, file) {
    const fd = new FormData();
    fd.append('file', file);
    const res = await fetch(path, { method: 'POST', body: fd });
    const data = await res.json().catch(() => null);
    if (!res.ok) throw new ApiError((data && data.detail) || 'Upload failed.', res.status, data);
    return data;
  },
};
