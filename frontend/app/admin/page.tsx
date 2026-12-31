import { RoleLandingShell } from "@/components/auth/role-landing-shell";

export default function AdminLandingPage() {
  return (
    <RoleLandingShell
      expectedRole="admin"
      title="Platform Admin Workspace"
      description="Authenticated platform administrator session with TOTP verification confirmed."
    />
  );
}
