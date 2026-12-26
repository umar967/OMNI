/** Same-origin API. Keys and model calls stay in Backend. No mock fallback. */
export async function api(path, { method = "GET", body, geminiKey } = {}) {
  if (geminiKey && location.protocol !== "https:" && !["localhost","127.0.0.1","[::1]"].includes(location.hostname))
    throw new Error("Use HTTPS or the local OMNI workspace to send your Gemini key.");
  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      redirect: "error",
      headers: {
        "Content-Type": "application/json",
        "X-OMNI-Client": "workspace",
        ...(geminiKey ? {"X-OMNI-Gemini-Key": geminiKey} : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error(
      "Cannot reach the OMNI backend. Start it with start.ps1, then refresh.",
    );
  }
  const data = await response.json();
  if (response.status === 401 && !path.startsWith("/auth/")) location.reload();
  if (!response.ok) {
    const detail = data.detail;
    throw new Error(
      Array.isArray(detail)
        ? detail.map((x) => x.msg).join(" · ")
        : detail || "The request failed.",
    );
  }
  return data;
}
export const imageUrl = (id) => `/api/screenshots/${encodeURIComponent(id)}`;
