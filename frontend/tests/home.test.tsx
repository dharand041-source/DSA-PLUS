import { StrictMode } from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import FoundationPage from "@/app/page";
import { fetchBackendHealth } from "@/lib/api";
import nextConfig from "@/next.config";

function okHealthResponse() {
  return new Response(
    JSON.stringify({
      status: "ok",
      app: "DSA VIRTUAL LAB",
      environment: "development",
      version: "0.1.0",
    }),
    { status: 200, headers: { "Content-Type": "application/json" } },
  );
}

describe("FoundationPage", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("displays loading state initially and then connected state when backend responds", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(okHealthResponse());

    render(<FoundationPage />);

    expect(screen.getByText(/Checking backend connectivity/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/Backend Connected/i)).toBeInTheDocument();
    });

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/health",
      expect.objectContaining({ method: "GET", signal: expect.any(AbortSignal) }),
    );
    expect(screen.getByText("development")).toBeInTheDocument();
    expect(screen.getByText("0.1.0")).toBeInTheDocument();
  });

  it("displays unavailable state when backend request fails", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new Error("Network error"));

    render(<FoundationPage />);

    await waitFor(() => {
      expect(screen.getByText(/Backend Unavailable/i)).toBeInTheDocument();
    });

    expect(
      screen.getByText(/Backend API is currently unreachable via \/api\/v1\/health\./i),
    ).toBeInTheDocument();
  });

  it("initiates a fresh request when Re-check Connection is clicked", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockRejectedValueOnce(new Error("Temporary error"))
      .mockResolvedValueOnce(okHealthResponse());

    render(<FoundationPage />);

    await waitFor(() => {
      expect(screen.getByText(/Backend Unavailable/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Re-check Connection/i }));

    await waitFor(() => {
      expect(screen.getByText(/Backend Connected/i)).toBeInTheDocument();
    });

    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("handles React StrictMode double-mount cancellation cleanly", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(
        (_input, init) =>
          new Promise<Response>((resolve, reject) => {
            const signal = init?.signal;
            if (signal?.aborted) {
              reject(new DOMException("Aborted", "AbortError"));
              return;
            }
            const timer = setTimeout(() => resolve(okHealthResponse()), 10);
            signal?.addEventListener(
              "abort",
              () => {
                clearTimeout(timer);
                reject(new DOMException("Aborted", "AbortError"));
              },
              { once: true },
            );
          }),
      );

    render(
      <StrictMode>
        <FoundationPage />
      </StrictMode>,
    );

    await waitFor(() => {
      expect(screen.getByText(/Backend Connected/i)).toBeInTheDocument();
    });

    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("aborts stalled health requests after bounded timeout", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(
      (_input, init) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener(
            "abort",
            () => reject(new DOMException("Aborted", "AbortError")),
            { once: true },
          );
        }),
    );

    await expect(fetchBackendHealth({ timeoutMs: 25 })).rejects.toThrow(
      /timed out after 25ms/i,
    );
  });

  it("allows 127.0.0.1 and localhost in Next.js dev configuration", () => {
    expect(nextConfig.allowedDevOrigins).toEqual(
      expect.arrayContaining(["127.0.0.1", "localhost"]),
    );
  });
});
