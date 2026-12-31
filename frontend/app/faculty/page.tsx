import { RoleLandingShell } from "@/components/auth/role-landing-shell";

export default function FacultyLandingPage() {
  return (
    <RoleLandingShell
      expectedRole="faculty"
      title="Faculty Workspace"
      description="Authenticated faculty session with TOTP verification confirmed. Section management and grading tools will be added in upcoming milestones."
    />
  );
}
