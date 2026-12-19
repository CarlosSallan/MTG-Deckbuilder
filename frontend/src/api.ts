// Calls to the API. The session (user name and tokens) is kept in localStorage.
const API_URL = "http://localhost:8001";

// status is 0 when there was no answer at all
export class ApiError extends Error {
  status: number;
  requestId: string;

  constructor(status: number, message: string, requestId: string) {
    super(message);
    this.status = status;
    this.requestId = requestId;
  }
}

export function wait(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export function getUser() {
  return localStorage.getItem("deckforge.user");
}

export function getRole() {
  return localStorage.getItem("deckforge.role");
}

function clearSession() {
  localStorage.removeItem("deckforge.user");
  localStorage.removeItem("deckforge.role");
  localStorage.removeItem("deckforge.access");
  localStorage.removeItem("deckforge.refresh");
}

async function send(method: string, path: string, body?: object, signal?: AbortSignal) {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const token = localStorage.getItem("deckforge.access");
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  try {
    return await fetch(API_URL + path, { method, headers, body: JSON.stringify(body), signal });
  } catch {
    throw new ApiError(0, "no answer", "");
  }
}

async function readError(response: Response) {
  const data = await response.json();
  return new ApiError(response.status, String(data.error.message), data.error.request_id);
}

async function refreshToken() {
  const response = await send("POST", "/auth/refresh", { refresh_token: localStorage.getItem("deckforge.refresh") });
  if (response.status === 401) {
    return false;
  }
  if (!response.ok) {
    throw await readError(response);
  }
  const data = await response.json();
  localStorage.setItem("deckforge.access", data.access_token);
  localStorage.setItem("deckforge.role", data.role);
  return true;
}

async function sendWithSession(method: string, path: string, body?: object, signal?: AbortSignal) {
  let response = await send(method, path, body, signal);

  // The access token only lasts 15 minutes: get a new one and repeat the call
  if (response.status === 401 && localStorage.getItem("deckforge.refresh")) {
    if (await refreshToken()) {
      response = await send(method, path, body, signal);
    } else {
      clearSession();
      window.location.href = "/login?expired=1";
      return new Promise<Response>(() => {}); // the page is changing, nobody needs the answer
    }
  }
  return response;
}

export async function api<T>(method: string, path: string, body?: object): Promise<T> {
  const response = await sendWithSession(method, path, body);

  if (response.status === 204) {
    return undefined as T;
  }
  if (!response.ok) {
    throw await readError(response);
  }
  return response.json();
}

// One event of the stream: "event: name" (optional) and "data: json"
function readEvent<T>(block: string, onEvent: (data: T) => void) {
  let name = "message";
  let data = "";
  for (const line of block.split("\n")) {
    if (line.startsWith("event: ")) {
      name = line.slice("event: ".length);
    }
    if (line.startsWith("data: ")) {
      data += line.slice("data: ".length);
    }
  }
  if (name === "error") {
    throw new ApiError(502, JSON.parse(data).message, "");
  }
  onEvent(JSON.parse(data));
}

// Server-sent events: the API keeps the answer open and sends each change. It ends when the API closes it
export async function watch<T>(path: string, onEvent: (data: T) => void, signal: AbortSignal) {
  const response = await sendWithSession("GET", path, undefined, signal);
  if (!response.ok || !response.body) {
    throw await readError(response);
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let text = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) {
      return;
    }
    text += value;
    // Each event ends with an empty line, and a piece may bring half of one
    let end = text.indexOf("\n\n");
    while (end !== -1) {
      readEvent(text.slice(0, end), onEvent);
      text = text.slice(end + 2);
      end = text.indexOf("\n\n");
    }
  }
}

export async function login(username: string, password: string) {
  clearSession();
  const tokens = await api<{ access_token: string; refresh_token: string; role: string }>("POST", "/auth/login", { username, password });
  localStorage.setItem("deckforge.user", username);
  localStorage.setItem("deckforge.role", tokens.role);
  localStorage.setItem("deckforge.access", tokens.access_token);
  localStorage.setItem("deckforge.refresh", tokens.refresh_token);
}

export async function logout() {
  try {
    await api("POST", "/auth/logout", { refresh_token: localStorage.getItem("deckforge.refresh") });
  } finally {
    clearSession();
  }
}
