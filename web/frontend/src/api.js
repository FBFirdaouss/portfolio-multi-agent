// Thin HTTP client for the FastAPI backend (proxied to :8000 in dev).
async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch {
      /* keep the generic message */
    }
    throw new Error(detail);
  }
  return response.json();
}

export const api = {
  health: () => request("/api/health"),
  samplePortfolio: () => request("/api/sample-portfolio"),
  validatePortfolio: (portfolio) =>
    request("/api/portfolio/validate", {
      method: "POST",
      body: JSON.stringify({ portfolio }),
    }),
  analyze: (query, portfolio) =>
    request("/api/analyze", {
      method: "POST",
      body: JSON.stringify({ query, portfolio }),
    }),
};
