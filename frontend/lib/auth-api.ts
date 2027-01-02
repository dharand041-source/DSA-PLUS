export interface RoleAssignmentSummary {
  user_role_id: string;
  role: "student" | "faculty" | "hod" | "admin";
  scope_level: string;
  institution_id: string | null;
  department_id: string | null;
}

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  institution_id: string | null;
  department_id: string | null;
  active_role: RoleAssignmentSummary;
  available_roles: RoleAssignmentSummary[];
  mfa_enabled: boolean;
}

export interface LoginResponse {
  status: "authenticated" | "mfa_required" | "mfa_enrollment_required";
  user: AuthUser | null;
  csrf_token: string | null;
}

export interface ActivateAccountResponse {
  status: "activated" | "mfa_enrollment_required";
  message: string;
}

export interface MfaEnrollStartResponse {
  manual_key: string;
  provisioning_uri: string;
  qr_svg: string;
}

export interface MfaEnrollConfirmResponse {
  status: "authenticated";
  user: AuthUser;
  csrf_token: string;
  recovery_codes: string[];
}

export class ApiRequestError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

let memoryCsrfToken: string | null = null;

function readCsrfCookie(): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith("dsa_csrf="));
  return match ? decodeURIComponent(match.split("=")[1] ?? "") : null;
}

export function clearClientAuthState(): void {
  memoryCsrfToken = null;
}

export function getClientCsrfToken(): string | null {
  return memoryCsrfToken ?? readCsrfCookie();
}

async function authFetch<T>(
  path: string,
  options: RequestInit & { includeCsrf?: boolean } = {},
): Promise<T> {
  const { includeCsrf = false, headers, ...rest } = options;
  const mergedHeaders = new Headers(headers);
  if (!mergedHeaders.has("Content-Type") && rest.body) {
    mergedHeaders.set("Content-Type", "application/json");
  }
  if (includeCsrf) {
    const csrf = memoryCsrfToken ?? readCsrfCookie();
    if (csrf) {
      mergedHeaders.set("X-CSRF-Token", csrf);
    }
  }

  const res = await fetch(`/api/v1/auth${path}`, {
    ...rest,
    headers: mergedHeaders,
    credentials: "include",
    cache: "no-store",
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = data?.error?.message || "Request failed";
    const code = data?.error?.code || "REQUEST_FAILED";
    throw new ApiRequestError(msg, res.status, code);
  }
  if (data && typeof data === "object" && "csrf_token" in data && data.csrf_token) {
    memoryCsrfToken = String(data.csrf_token);
  }
  return data as T;
}

export function loginRequest(payload: {
  identifier: string;
  password: string;
}): Promise<LoginResponse> {
  return authFetch<LoginResponse>("/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchCurrentUser(): Promise<LoginResponse> {
  return authFetch<LoginResponse>("/me", { method: "GET" });
}

export async function logoutRequest(): Promise<void> {
  try {
    await authFetch<{ message: string }>("/logout", {
      method: "POST",
      includeCsrf: true,
    });
  } finally {
    clearClientAuthState();
  }
}

export function switchRoleRequest(userRoleId: string): Promise<LoginResponse> {
  return authFetch<LoginResponse>("/role-switch", {
    method: "POST",
    includeCsrf: true,
    body: JSON.stringify({ user_role_id: userRoleId }),
  });
}

export function activateAccountRequest(payload: {
  token: string;
  new_password: string;
}): Promise<ActivateAccountResponse> {
  return authFetch<ActivateAccountResponse>("/activate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function forgotPasswordRequest(payload: {
  identifier: string;
}): Promise<{ message: string }> {
  return authFetch<{ message: string }>("/password/forgot", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function resetPasswordRequest(payload: {
  token: string;
  new_password: string;
}): Promise<{ message: string }> {
  return authFetch<{ message: string }>("/password/reset", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function mfaEnrollStartRequest(): Promise<MfaEnrollStartResponse> {
  return authFetch<MfaEnrollStartResponse>("/mfa/enroll", { method: "POST" });
}

export function mfaEnrollConfirmRequest(code: string): Promise<MfaEnrollConfirmResponse> {
  return authFetch<MfaEnrollConfirmResponse>("/mfa/enroll/confirm", {
    method: "POST",
    body: JSON.stringify({ code }),
  });
}

export function mfaVerifyRequest(code: string): Promise<LoginResponse> {
  return authFetch<LoginResponse>("/mfa/verify", {
    method: "POST",
    body: JSON.stringify({ code }),
  });
}

export function mfaRecoveryVerifyRequest(recoveryCode: string): Promise<LoginResponse> {
  return authFetch<LoginResponse>("/mfa/recovery", {
    method: "POST",
    body: JSON.stringify({ recovery_code: recoveryCode }),
  });
}
