import { ApiError, getToken } from "./api";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "/api";

export interface LibraryResourceOut {
  id: string;
  title: string;
  category: "book" | "other";
  subject: string | null;
  grade: string | null;
  doc_type: string | null;
  extension: string;
  size_bytes: number;
  is_published: boolean;
  created_at: string;
}

export interface LibraryResourceUpdate {
  title?: string;
  category?: "book" | "other";
  subject?: string | null;
  grade?: string | null;
  doc_type?: string | null;
  is_published?: boolean;
}

function authHeaders(): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function parse<T>(response: Response): Promise<T> {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(typeof data.detail === "string" ? data.detail : "Request failed", response.status);
  return data as T;
}

export const adminLibraryApi = {
  list: (params: { q?: string; category?: string } = {}): Promise<LibraryResourceOut[]> => {
    const qs = new URLSearchParams();
    if (params.q) qs.set("q", params.q);
    if (params.category) qs.set("category", params.category);
    const query = qs.toString() ? `?${qs.toString()}` : "";
    return fetch(`${API_URL}/admin/library${query}`, { headers: authHeaders(), cache: "no-store" }).then((r) => parse<LibraryResourceOut[]>(r));
  },

  create: (file: File, fields: {
    title: string; category: "book" | "other"; subject?: string; grade?: string; doc_type?: string;
  }): Promise<LibraryResourceOut> => {
    const form = new FormData();
    form.append("file", file);
    form.append("title", fields.title);
    form.append("category", fields.category);
    if (fields.subject) form.append("subject", fields.subject);
    if (fields.grade) form.append("grade", fields.grade);
    if (fields.doc_type) form.append("doc_type", fields.doc_type);
    return fetch(`${API_URL}/admin/library`, { method: "POST", headers: authHeaders(), body: form }).then((r) => parse<LibraryResourceOut>(r));
  },

  update: (id: string, data: LibraryResourceUpdate): Promise<LibraryResourceOut> =>
    fetch(`${API_URL}/admin/library/${encodeURIComponent(id)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify(data),
    }).then((r) => parse<LibraryResourceOut>(r)),

  remove: (id: string): Promise<{ deleted: boolean }> =>
    fetch(`${API_URL}/admin/library/${encodeURIComponent(id)}`, { method: "DELETE", headers: authHeaders() }).then((r) => parse<{ deleted: boolean }>(r)),
};
