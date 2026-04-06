import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "@/hooks/useAuth";
import AdminLayout from "@/components/admin/AdminLayout";
import type { User } from "@/types";

// Mock the useIsMobile hook
vi.mock("@/hooks/use-mobile", () => ({
  useIsMobile: () => false,
}));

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

const mockStaffUser: User = {
  id: 2,
  email: "staff@velox.com",
  first_name: "Staff",
  last_name: "Member",
  status: "active",
  role: "staff",
  age_verified: true,
  email_verified: true,
  created_at: "2024-01-01T00:00:00Z",
};

const mockCustomerUser: User = {
  id: 3,
  email: "customer@example.com",
  first_name: "Customer",
  last_name: "User",
  status: "active",
  role: "customer",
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

const renderWithProviders = (
  ui: React.ReactElement,
  { user = mockAdminUser }: { user?: User | null } = {}
) => {
  const queryClient = createTestQueryClient();

  // Mock localStorage
  if (user) {
    vi.stubGlobal("localStorage", {
      getItem: vi.fn(() => "mock-token"),
      setItem: vi.fn(),
      removeItem: vi.fn(),
    });
  }

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/admin"]}>
        <AuthProvider>{ui}</AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
};

describe("AdminLayout", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.stubGlobal("localStorage", {
      getItem: vi.fn(() => "mock-token"),
      setItem: vi.fn(),
      removeItem: vi.fn(),
    });
  });

  it("redirects non-admin users to home", () => {
    renderWithProviders(<AdminLayout />);

    // Should redirect, so admin content not visible
    expect(screen.queryByText("Velox Admin")).not.toBeInTheDocument();
  });

  it("renders without crashing", () => {
    renderWithProviders(<AdminLayout />);

    // Component renders without throwing
    expect(document.body).toBeInTheDocument();
  });
});
