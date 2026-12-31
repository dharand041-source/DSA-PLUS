import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ThemeProvider } from "next-themes";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ActivatePage from "@/app/activate/page";
import LoginPage from "@/app/login/page";
import MfaSetupPage from "@/app/mfa/setup/page";
import MfaVerifyPage from "@/app/mfa/verify/page";
import ResetPasswordPage from "@/app/reset-password/page";
import { RoleLandingShell } from "@/components/auth/role-landing-shell";

const pushMock = vi.fn();
const replaceMock = vi.fn();
const routerMock = {
  push: pushMock,
  replace: replaceMock,
};

vi.mock("next/navigation", () => ({
  useRouter: () => routerMock,
}));

function renderWithTheme(ui: React.ReactElement) {
  return render(
    <ThemeProvider attribute="class" defaultTheme="light" enableSystem={false}>
      {ui}
    </ThemeProvider>,
  );
}

describe("Milestone 5 Frontend Authentication", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    pushMock.mockReset();
    replaceMock.mockReset();
  });

  it("renders login form without institution dropdown, toggles password, and preserves whitespace", async () => {
    const fetchMock = vi.fn().mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        status: "authenticated",
        csrf_token: "csrf-123",
        user: {
          id: "u-1",
          email: "s@example.test",
          full_name: "Student",
          institution_id: "inst-1",
          department_id: "d-1",
          mfa_enabled: false,
          active_role: {
            user_role_id: "ur-1",
            role: "student",
            scope_level: "section",
            institution_id: "inst-1",
            department_id: "d-1",
          },
          available_roles: [],
        },
      }),
    });
    vi.stubGlobal("fetch", fetchMock);

    renderWithTheme(<LoginPage />);

    expect(screen.queryByLabelText("Institution")).not.toBeInTheDocument();
    const idInput = screen.getByPlaceholderText("Enter register number, staff ID or admin email");

    const pwInput = screen.getByLabelText("Password") as HTMLInputElement;
    expect(pwInput.type).toBe("password");
    fireEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(pwInput.type).toBe("text");

    fireEvent.change(idInput, {
      target: { value: "000000000001" },
    });
    fireEvent.change(pwInput, {
      target: { value: "  ExactSpaces123!  " },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/student");
    });
    const loginCall = fetchMock.mock.calls[0];
    const sentBody = JSON.parse(loginCall[1].body as string);
    expect(sentBody).toEqual({
      identifier: "000000000001",
      password: "  ExactSpaces123!  ",
    });
  });

  it("strips ?token from URL on activate page", () => {
    const replaceStateSpy = vi.spyOn(window.history, "replaceState");
    window.history.pushState({}, "", "/activate?token=secret-act-token-123456");

    renderWithTheme(<ActivatePage />);
    expect(replaceStateSpy).toHaveBeenCalledWith({}, "", "/activate");
    expect((screen.getByLabelText("Activation Token") as HTMLInputElement).value).toBe(
      "secret-act-token-123456",
    );
    expect(screen.getByText(/Do not enter your 12-digit register number/i)).toBeInTheDocument();
  });

  it("toggles between TOTP and recovery code on MFA verify page", () => {
    renderWithTheme(<MfaVerifyPage />);
    expect(screen.getByLabelText("Authenticator Code")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Use a recovery code instead/i }));
    expect(screen.getByLabelText("Recovery Code")).toBeInTheDocument();
  });

  it("redirects to /unauthorized when authenticated role mismatches expectedRole", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          status: "authenticated",
          csrf_token: "csrf-123",
          user: {
            id: "u-1",
            email: "s@example.test",
            full_name: "Student",
            institution_id: "inst-1",
            department_id: "d-1",
            mfa_enabled: false,
            active_role: {
              user_role_id: "ur-1",
              role: "student",
              scope_level: "section",
              institution_id: "inst-1",
              department_id: "d-1",
            },
            available_roles: [],
          },
        }),
      }),
    );

    renderWithTheme(
      <RoleLandingShell expectedRole="admin" title="Admin" description="Admin only" />,
    );

    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/unauthorized");
    });
  });

  it("distinguishes unauthenticated visitor from expired session", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce({
          ok: false,
          status: 401,
          json: async () => ({ error: { code: "AUTHENTICATION_REQUIRED", message: "Authentication required" } }),
        })
        .mockResolvedValueOnce({
          ok: false,
          status: 401,
          json: async () => ({ error: { code: "AUTHENTICATION_REQUIRED", message: "Session is invalid or expired" } }),
        }),
    );

    renderWithTheme(
      <RoleLandingShell expectedRole="student" title="Student" description="Student workspace" />,
    );
    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/login?signin=1");
    });

    cleanup();
    replaceMock.mockReset();
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        json: async () => ({
          error: { code: "AUTHENTICATION_REQUIRED", message: "Session is invalid or expired" },
        }),
      }),
    );
    renderWithTheme(
      <RoleLandingShell expectedRole="student" title="Student" description="Student workspace" />,
    );
    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/login?expired=1");
    });
  });

  it("shows user-friendly message and Back to Sign In on /mfa/setup and /reset-password", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce({
        ok: false,
        status: 401,
        json: async () => ({
          error: { code: "AUTHENTICATION_REQUIRED", message: "MFA challenge cookie is required" },
        }),
      }),
    );

    renderWithTheme(<MfaSetupPage />);
    await waitFor(() => {
      expect(screen.getByText(/MFA setup session is missing or has expired/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("link", { name: "Back to Sign In" })).toHaveAttribute("href", "/login");

    renderWithTheme(<ResetPasswordPage />);
    expect(screen.getAllByRole("link", { name: "Back to Sign In" }).length).toBeGreaterThanOrEqual(1);
  });
});
