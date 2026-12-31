import { RoleLandingShell } from "@/components/auth/role-landing-shell";

export default function StudentLandingPage() {
  return (
    <RoleLandingShell
      expectedRole="student"
      title="Student Workspace"
      description="Authenticated student session verified. Full student dashboard and lab activities will be added in upcoming milestones."
    />
  );
}
