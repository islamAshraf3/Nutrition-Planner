const BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function post(url: string, body: unknown) {
  const res = await fetch(`${BASE}${url}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(err.detail || "Request failed");
  }
  return res.json();
}

export async function generateFromText(text: string, model: string) {
  return post("/api/plan/text", { text, model });
}

export async function generateFromForm(data: Record<string, unknown>, model: string) {
  return post("/api/plan/form", { ...data, model });
}

export async function generateFromInBody(formData: FormData) {
  const res = await fetch(`${BASE}/api/plan/inbody`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(err.detail || "Request failed");
  }
  return res.json();
}

export async function swapFoods(
  plan: unknown,
  targets: unknown,
  profile: unknown,
  feedback: string,
) {
  return post("/api/swap", { plan, targets, profile, feedback });
}
