import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppShell } from "@/components/layout/app-shell";
import { ThemeProvider } from "@/components/providers/theme-provider";
import { DesignSystemShowcase } from "@/components/showcase/design-system-showcase";

vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  notFound: vi.fn(() => {
    throw new Error("NEXT_NOT_FOUND");
  }),
}));

describe("Milestone 2 UI Design System", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
  });

  it("renders AppShell and toggles desktop sidebar collapse", () => {
    render(
      <ThemeProvider>
        <AppShell title="Test Shell">
          <div>Fluid content</div>
        </AppShell>
      </ThemeProvider>,
    );

    expect(screen.getByText("Fluid content")).toBeInTheDocument();
    const collapseBtn = screen.getByRole("button", { name: /Collapse sidebar/i });
    fireEvent.click(collapseBtn);
    expect(screen.getByRole("button", { name: /Expand sidebar/i })).toBeInTheDocument();
  });

  it("opens mobile navigation drawer when menu button is clicked", async () => {
    render(
      <ThemeProvider>
        <AppShell title="Mobile Shell">
          <div>Body</div>
        </AppShell>
      </ThemeProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: /Open navigation menu/i }));

    await waitFor(() => {
      expect(screen.getByRole("navigation", { name: /Mobile navigation/i })).toBeInTheDocument();
    });
  });

  it("renders DesignSystemShowcase primitives and interactive tabs/dialog", async () => {
    render(
      <ThemeProvider>
        <DesignSystemShowcase />
      </ThemeProvider>,
    );

    expect(screen.getByText("Approved Color Palette")).toBeInTheDocument();
    expect(screen.getByText("Typography System")).toBeInTheDocument();
    expect(screen.getByText("Empty State Pattern")).toBeInTheDocument();
    expect(screen.getByText("Error State Pattern")).toBeInTheDocument();

    const statsTab = screen.getByRole("tab", { name: "Stats" });
    fireEvent.mouseDown(statsTab);
    fireEvent.click(statsTab);
    await waitFor(() => {
      expect(screen.getByText("Demo Progress")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Open Dialog/i }));
    await waitFor(() => {
      expect(screen.getByText("Claymorphism Dialog")).toBeInTheDocument();
    });
  });

  it("blocks /design-system in production environment via notFound()", async () => {
    vi.stubEnv("NODE_ENV", "production");
    const { default: DesignSystemPage } = await import("@/app/design-system/page");

    expect(() => DesignSystemPage()).toThrow("NEXT_NOT_FOUND");
  });
});
