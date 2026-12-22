export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000"
).replace(/\/+$/, "");

const API_KEY = import.meta.env.VITE_API_KEY;

export function apiHeaders(headers?: HeadersInit): Headers {
  const result = new Headers(headers);
  if (API_KEY) result.set("X-API-Key", API_KEY);
  return result;
}

export async function checkApiHealth(): Promise<boolean> {
  try {
    const response = await fetch(`${API_BASE_URL}/health`);
    return response.ok;
  } catch {
    return false;
  }
}

export async function getApiErrorMessage(
  response: Response,
): Promise<string> {
  try {
    const body: unknown = await response.json();

    if (
      typeof body === "object" &&
      body !== null &&
      "detail" in body &&
      typeof body.detail === "string"
    ) {
      return body.detail;
    }
  } catch {
    // The server may return an empty or non-JSON error response.
  }

  return `Request failed with status ${response.status}.`;
}
