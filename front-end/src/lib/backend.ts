const API_BASE = process.env.BACKEND_API_BASE_URL ?? "http://localhost:8000";

async function parseJson(response: Response): Promise<any> {
  const text = await response.text();
  try {
    return text ? JSON.parse(text) : {};
  } catch {
    return { raw: text };
  }
}

async function backendFetch(path: string, init?: RequestInit): Promise<any> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    cache: "no-store",
    headers: {
      ...(init?.headers ?? {})
    }
  });

  const body = await parseJson(response);

  if (!response.ok) {
    throw new Error(body?.detail || body?.message || body?.error || `Backend error ${response.status}`);
  }

  return body;
}

export async function healthCheck(): Promise<{ ok: boolean; error?: string }> {
  try {
    await backendFetch("/api/v1/health");
    return { ok: true };
  } catch (error) {
    return { ok: false, error: error instanceof Error ? error.message : "Backend unavailable" };
  }
}

export async function analyzeGithubRepository(params: {
  name: string;
  githubUrl: string;
}): Promise<any> {
  return backendFetch("/api/v1/repositories/analyze", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      repo_url: params.githubUrl
    })
  });
}

export async function deleteBackendRepository(analysisId: string): Promise<void> {
  try {
    await backendFetch(`/api/v1/repositories/${encodeURIComponent(analysisId)}`, {
      method: "DELETE"
    });
  } catch {
    // For demo: local delete should still work if backend delete is not implemented yet.
  }
}

export async function askRepository(params: {
  analysisId: string;
  question: string;
  limit?: number;
}): Promise<{
  answer: string;
  sources?: unknown[];
  warnings?: unknown[];
}> {
  return backendFetch("/api/v1/ask", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      analysis_id: params.analysisId,
      question: params.question,
      limit: params.limit ?? 10
    })
  });
}
