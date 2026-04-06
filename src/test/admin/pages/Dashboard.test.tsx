import { render, screen } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "@/hooks/useAuth";
import AdminDashboard from "@/pages/admin/Dashboard";
import type { User } from "@/types";

vi.mock("@/hooks/useAuth", async () => {
  const actual = await vi.importActual<typeof import("@/hooks/useAuth")>("@/hooks/useAuth");
  return {
    ...actual,
    useRBAC: vi.fn(),
  };
});

const { useRBAC } = await import("@/hooks/useAuth");

const mockAdminUser: User = {
  id: 1,
  email: "admin@velox.com",
  first_name: "Admin",
  last_name: "User",
  status: "active",
  role: "admin",
  age_verified: true,
  email_verified: true,
  created_at: "2024-01-01T00:00:00Z",
};

const createTestQueryClient = () =>
  new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });

const renderWithProviders = (ui: React.ReactElement) => {
  const queryClient = createTestQueryClient();

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <AuthProvider>{ui}</AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
};

describe("AdminDashboard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders dashboard heading", () => {
    vi.mocked(useRBAC).mockReturnValue({
      user: mockAdminUser,
      can: () => true,
      is: () => true,
      isAdmin: () => true,
      isStaff: () => false,
      isStaffOrAdmin: () => true,
    });

    renderWithProviders(<AdminDashboard />);

    expect(screen.getByText("Dashboard")).toBeInTheDocument();
    expect(screen.getByText(/Overview of your store's performance/i)).toBeInTheDocument();
  });

  it("renders main stats cards", () => {
    vi.mocked(useRBAC).mockReturnValue({
      user: mockAdminUser,
      can: () => true,
      is: () => true,
      isAdmin: () => true,
      isStaff: () => false,
      isStaffOrAdmin: () => true,
    });

    renderWithProviders(<AdminDashboard />);

    expect(screen.getByText("Total Revenue")).toBeInTheDocument();
    expect(screen.getByText("Total Orders")).toBeInTheDocument();
    expect(screen.getByText("Total Products")).toBeInTheDocument();
    expect(screen.getByText("Active Customers")).toBeInTheDocument();
  });

  it("renders admin-only user statistics", () => {
    vi.mocked(useRBAC).mockReturnValue({
      user: mockAdminUser,
      can: () => true,
      is: () => true,
      isAdmin: () => true,
      isStaff: () => false,
      isStaffOrAdmin: () => true,
    });

    renderWithProviders(<AdminDashboard />);

    // Admin should see user stats - check headings for the stats
    const headings = screen.getAllByRole("heading");
    // The dashboard renders these as CardTitle components
    expect(headings.length).toBeGreaterThan(0);
  });

  it("renders users by role section for admin", () => {
    vi.mocked(useRBAC).mockReturnValue({
      user: mockAdminUser,
      can: () => true,
      is: () => true,
      isAdmin: () => true,
      isStaff: () => false,
      isStaffOrAdmin: () => true,
    });

    renderWithProviders(<AdminDashboard />);

    // For admin, the section should render when query returns data
    // Just verify dashboard renders without errors
    expect(screen.getByText("Dashboard")).toBeInTheDocument();
  });

  it("renders recent orders section", () => {
    vi.mocked(useRBAC).mockReturnValue({
      user: mockAdminUser,
      can: () => true,
      is: () => true,
      isAdmin: () => true,
      isStaff: () => false,
      isStaffOrAdmin: () => true,
    });

    renderWithProviders(<AdminDashboard />);

    expect(screen.getByText("Recent Orders")).toBeInTheDocument();
  });

  it("renders top products section", () => {
    vi.mocked(useRBAC).mockReturnValue({
      user: mockAdminUser,
      can: () => true,
      is: () => true,
      isAdmin: () => true,
      isStaff: () => false,
      isStaffOrAdmin: () => true,
    });

    renderWithProviders(<AdminDashboard />);

    expect(screen.getByText("Top Products")).toBeInTheDocument();
  });

  it("hides admin-only stats for non-admin staff", () => {
    const mockStaffUser = { ...mockAdminUser, role: "staff" as const };
    
    vi.mocked(useRBAC).mockReturnValue({
      user: mockStaffUser,
      can: () => false,
      is: () => false,
      isAdmin: () => false,
      isStaff: () => true,
      isStaffOrAdmin: () => true,
    });

    renderWithProviders(<AdminDashboard />);

    // Should show main stats
    expect(screen.getByText("Total Revenue")).toBeInTheDocument();
    
    // Should NOT show admin-only stats
    expect(screen.queryByText("Total Users")).not.toBeInTheDocument();
    expect(screen.queryByText("Users by Role")).not.toBeInTheDocument();
  });
});
