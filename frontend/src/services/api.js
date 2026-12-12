import { supabase } from "./supabase";

export const API_URL = import.meta.env.VITE_API_URL
  || (import.meta.env.DEV ? "http://127.0.0.1:8000" : "");

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const { data: { session }, error } = supabase
    ? await supabase.auth.getSession()
    : { data: { session: null }, error: null };
  if (error) throw error;
  if (session?.access_token) headers.set("Authorization", `Bearer ${session.access_token}`);
  const response = await fetch(`${API_URL}${path}`, { ...options, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const error = new Error(body.detail || `Request failed (${response.status})`);
    error.status = response.status;
    throw error;
  }
  if (response.status === 204) return null;
  return response.json();
}

async function requestBlob(path) {
  const headers = new Headers();
  const { data: { session }, error } = supabase
    ? await supabase.auth.getSession()
    : { data: { session: null }, error: null };
  if (error) throw error;
  if (session?.access_token) headers.set("Authorization", `Bearer ${session.access_token}`);
  const response = await fetch(`${API_URL}${path}`, { headers });
  if (!response.ok) {
    const error = new Error(`Image request failed (${response.status})`);
    error.status = response.status;
    throw error;
  }
  return response.blob();
}

export const api = {
  health: () => request("/api/health"),
  papers: () => request("/api/papers"),
  upload: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/api/upload", { method: "POST", body: form });
  },
  question: (question, paperIds) =>
    request("/api/question", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, paper_ids: paperIds }),
    }),
  compare: (paperIds, aspect) =>
    request("/api/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ paper_ids: paperIds, aspect }),
    }),
  chats: () => request("/api/chats"),
  saveChat: (chat) =>
    request(`/api/chats/${encodeURIComponent(chat.id)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: chat.title, messages: chat.messages }),
    }),
  deleteChat: (id) =>
    request(`/api/chats/${encodeURIComponent(id)}`, { method: "DELETE" }),
  clearChats: () => request("/api/chats", { method: "DELETE" }),
  deletePaper: (id) => request(`/api/papers/${id}`, { method: "DELETE" }),
  figure: (url) => requestBlob(url),
};
