export interface HealthResponse {
  status: string;
  app: string;
  environment: string;
  version: string;
}

export interface FetchHealthOptions {
  signal?: AbortSignal;
  timeoutMs?: number;
}

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "/api/v1";
const DEFAULT_TIMEOUT_MS = 5000;

export async function fetchBackendHealth(
  options: FetchHealthOptions = {},
): Promise<HealthResponse> {
  const { signal, timeoutMs = DEFAULT_TIMEOUT_MS } = options;
  const controller = new AbortController();
  let timedOut = false;

  const onExternalAbort = () => {
    controller.abort();
  };

  if (signal) {
    if (signal.aborted) {
      controller.abort();
    } else {
      signal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }

  const timerId = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    const response = await fetch(`${API_BASE_URL}/health`, {
      method: "GET",
      cache: "no-store",
      signal: controller.signal,
      headers: {
        Accept: "application/json",
      },
    });

    if (!response.ok) {
      throw new Error(`Backend health check failed with status ${response.status}`);
    }

    return (await response.json()) as HealthResponse;
  } catch (error) {
    if (timedOut) {
      throw new Error(`Backend health check timed out after ${timeoutMs}ms`);
    }
    throw error;
  } finally {
    clearTimeout(timerId);
    signal?.removeEventListener("abort", onExternalAbort);
  }
}
