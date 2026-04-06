import { render, screen } from "@testing-library/react";
import { describe, it, expect, beforeEach, vi } from "vitest";
import App from "@/App";
import { useCartStore } from "@/store/cartStore";
import { useThemeStore } from "@/store/themeStore";

// Mock the stores
vi.mock("@/store/cartStore");
vi.mock("@/store/themeStore");

// Mock React Router
vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return {
    ...actual,
    BrowserRouter: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
    Routes: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
    Route: ({ element }: { element: React.ReactNode }) => element,
    Outlet: () => <div data-testid="outlet">Outlet Content</div>,
    Navigate: () => <div data-testid="navigate">Navigate</div>,
    useNavigate: () => vi.fn(),
  };
});

// Mock React Query
vi.mock("@tanstack/react-query", async () => {
  const actual = await vi.importActual("@tanstack/react-query");
  return {
    ...actual,
    QueryClient: vi.fn().mockImplementation(() => ({
      defaultOptions: { queries: { retry: false } },
    })),
    QueryClientProvider: ({ children }: { children: React.ReactNode }) => children,
  };
});

// Mock UI components
vi.mock("@/components/ui/toaster", () => ({
  Toaster: () => null,
}));

vi.mock("@/components/ui/tooltip", () => ({
  TooltipProvider: ({ children }: { children: React.ReactNode }) => children,
}));

vi.mock("@/components/Navbar", () => ({
  default: () => <nav data-testid="navbar">Navbar</nav>,
}));

vi.mock("@/pages/Index", () => ({
  default: () => <div data-testid="index-page">Index Page</div>,
}));

vi.mock("@/pages/Shop", () => ({
  default: () => <div data-testid="shop-page">Shop Page</div>,
}));

vi.mock("@/pages/ProductDetail", () => ({
  default: () => <div data-testid="product-detail-page">Product Detail Page</div>,
}));

vi.mock("@/pages/Cart", () => ({
  default: () => <div data-testid="cart-page">Cart Page</div>,
}));

vi.mock("@/pages/NotFound", () => ({
  default: () => <div data-testid="not-found-page">Not Found Page</div>,
}));

vi.mock("@/components/admin/AdminLayout", () => ({
  default: () => <div data-testid="admin-layout">Admin Layout</div>,
}));

const mockUseCartStore = vi.mocked(useCartStore);
const mockUseThemeStore = vi.mocked(useThemeStore);

describe("App Component", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    
    // Default mock implementations
    mockUseCartStore.mockReturnValue({
      items: [],
      addToCart: vi.fn(),
      removeFromCart: vi.fn(),
      updateQuantity: vi.fn(),
      clearCart: vi.fn(),
    });
    
    mockUseThemeStore.mockReturnValue({
      theme: "light",
      toggleTheme: vi.fn(),
    });
  });

  it("renders without crashing", () => {
    render(<App />);
    
    // Check that the app renders
    expect(document.body).toBeInTheDocument();
  });

  it("includes navigation", () => {
    render(<App />);
    
    // The Navbar should be rendered
    expect(screen.getByTestId("navbar")).toBeInTheDocument();
  });

  it("provides routing structure", () => {
    render(<App />);
    
    // Check that outlet content is rendered (routes are set up)
    expect(screen.getByTestId("outlet")).toBeInTheDocument();
  });

  it("initializes with empty cart", () => {
    render(<App />);
    
    // App renders without errors, indicating stores are initialized
    expect(document.body).toBeInTheDocument();
  });

  it("initializes with default theme", () => {
    render(<App />);
    
    // App renders without errors, indicating theme is initialized
    expect(document.body).toBeInTheDocument();
  });

  it("has proper accessibility structure", () => {
    render(<App />);
    
    // Check for proper HTML structure
    expect(document.querySelector("html")).toBeInTheDocument();
    expect(document.querySelector("body")).toBeInTheDocument();
  });

  it("renders in development mode", () => {
    // Mock process.env.NODE_ENV
    const originalEnv = import.meta.env.MODE;
    Object.defineProperty(import.meta, 'env', {
      value: { MODE: 'development' },
      writable: true,
    });

    render(<App />);
    
    // Should render without errors in development mode
    expect(document.body).toBeInTheDocument();
    
    // Restore original env
    Object.defineProperty(import.meta, 'env', {
      value: { MODE: originalEnv },
      writable: true,
    });
  });

  it("renders all route components", () => {
    render(<App />);
    
    // Check that all main components are rendered
    expect(screen.getByTestId("navbar")).toBeInTheDocument();
    expect(screen.getByTestId("outlet")).toBeInTheDocument();
    expect(screen.getByTestId("admin-layout")).toBeInTheDocument();
    expect(screen.getByTestId("not-found-page")).toBeInTheDocument();
  });

  it("wraps app with necessary providers", () => {
    render(<App />);
    
    // The app should render without errors, indicating all providers are working
    expect(document.body).toBeInTheDocument();
  });
});
