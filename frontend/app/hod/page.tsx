import { RoleLandingShell } from "@/components/auth/role-landing-shell";

export default function HodLandingPage() {
  return (
    <RoleLandingShell
      expectedRole="hod"
      title="HOD Workspace"
      description="Authenticated Head of Department session with TOTP verification confirmed."
    />
  );
}
