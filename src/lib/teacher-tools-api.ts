import { ApiError, getToken } from "./api";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "/api";

async function send(path: string, method: string, body?: unknown): Promise<Response> {
  const token = getToken();
  const response = await fetch(`${API_URL}${path}`, {
    method,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new ApiError(typeof data.detail === "string" ? data.detail : "Request failed", response.status);
  }
  return response;
}

async function save(path: string, body: unknown, name: string) {
  const url = URL.createObjectURL(await (await send(path, "POST", body)).blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const downloadVariants = (
  body: { content: Record<string, unknown>; language: string; count: number; answer_sheet: boolean; format: "docx" | "pdf" },
  title: string,
) => save("/materials/test-variants", body, `${title}.${body.format}`);
