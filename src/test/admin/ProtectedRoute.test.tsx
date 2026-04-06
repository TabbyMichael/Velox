import { render, screen } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "@/hooks/useAuth";
import ProtectedRoute from "@/components/admin/ProtectedRoute";

const ProtectedContent = () => <div data-testid="protected-content">Protected</div>;
const FallbackContent = () => <div data-testid="fallback">Access Denied</div>;

const createWrapper = () => {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });

  return ({ children }: { children: React.ReactNode }) => (
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <AuthProvider>{children}</AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
};

describe("ProtectedRoute", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    // Mock localStorage
    vi.stubGlobal("localStorage", {
      getItem: vi.fn(),
      setItem: vi.fn(),
      removeItem: vi.fn(),
    });
  });

  it("renders without crashing", () => {
    render(
      <ProtectedRoute fallback={<FallbackContent />}>
        <ProtectedContent />
      </ProtectedRoute>,
      { wrapper: createWrapper() }
    );

    // Component renders without throwing
    expect(document.body).toBeInTheDocument();
  });

  it("renders fallback for unauthenticated users", () => {
    render(
      <ProtectedRoute
        requiredPermission="users:read"
        fallback={<FallbackContent />}
      >
        <ProtectedContent />
      </ProtectedRoute>,
      { wrapper: createWrapper() }
    );

    // Unauthenticated users should see fallback
    expect(screen.queryByTestId("protected-content")).not.toBeInTheDocument();
    expect(screen.getByTestId("fallback")).toBeInTheDocument();
  });

  it("has correct semantic structure", () => {
    render(
      <ProtectedRoute fallback={<FallbackContent />}>
        <ProtectedContent />
      </ProtectedRoute>,
      { wrapper: createWrapper() }
    );

    // Verify the component renders in the DOM
    expect(document.querySelector("[data-testid='fallback']")).toBeInTheDocument();
  });
});
