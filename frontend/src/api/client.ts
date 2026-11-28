// API client. Owner: Pearl. Set VITE_USE_MOCKS=true to build UI before the API is ready.
import requests from "./mocks/requests.json";
import slots from "./mocks/slots.json";
import tickets from "./mocks/tickets.json";
import display from "./mocks/display.json";
import dashboard from "./mocks/dashboard.json";
import type { Dashboard, DisplayData, RequestDetail, RequestSummary, Slot, Ticket } from "./types";

const BASE = "/api/v1";
const USE_MOCKS = import.meta.env.VITE_USE_MOCKS === "true";

async function http<T>(path: string, init?: RequestInit): Promise<T> {
  const token = sessionToken();
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init?.headers,
    },
  });
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json() as Promise<T>;
}

// TODO(pearl): keep the token in React state/context after login (in memory).
let _token: string | null = null;
export const setToken = (t: string | null) => { _token = t; };
const sessionToken = () => _token;

const mock = <T,>(data: unknown) => Promise.resolve(data as T);

export const api = {
  login: (pin: string) =>
    http<{ token: string; role: string; name: string }>("/auth/login", {
      method: "POST", body: JSON.stringify({ pin }),
    }),
  listRequests: () => (USE_MOCKS ? mock<RequestSummary[]>(requests) : http<RequestSummary[]>("/requests")),
  getRequest: (id: number) =>
    USE_MOCKS
      ? mock<RequestDetail>(requests.find((r) => r.id === id))
      : http<RequestDetail>(`/requests/${id}`),
  freeSlots: (clinic: string) =>
    USE_MOCKS ? mock<Slot[]>(slots) : http<Slot[]>(`/slots?clinic=${encodeURIComponent(clinic)}`),
  confirm: (id: number, slot_id: number) =>
    http<RequestDetail>(`/requests/${id}/confirm`, { method: "POST", body: JSON.stringify({ slot_id }) }),
  queue: (lane: string) => (USE_MOCKS ? mock<Ticket[]>(tickets.filter((t) => t.lane === lane)) : http<Ticket[]>(`/queue/${lane}`)),
  display: () => (USE_MOCKS ? mock<DisplayData>(display) : http<DisplayData>("/display")),
  dashboard: () => (USE_MOCKS ? mock<Dashboard>(dashboard) : http<Dashboard>("/dashboard")),
  // TODO(pearl): checkin, callNext, recall, skip, start, done, setPriority, decline, simulateSms, audit
};
