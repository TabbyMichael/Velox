import { ReactElement, ReactNode } from "react";
import { render, RenderOptions } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { TooltipProvider } from "@/components/ui/tooltip";
import { Toaster } from "@/components/ui/toaster";
import { vi } from "vitest";

// Create a new query client for each test
function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        gcTime: 0,
        staleTime: 0,
      },
      mutations: {
        retry: false,
      },
    },
  });
}

interface WrapperProps {
  children: ReactNode;
}

// All providers wrapper
function AllProviders({ children }: WrapperProps) {
  const queryClient = createQueryClient();

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <TooltipProvider>
          {children}
          <Toaster />
        </TooltipProvider>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

// Router-only wrapper (for components that don't need QueryClient)
function RouterWrapper({ children }: WrapperProps) {
  return <BrowserRouter>{children}</BrowserRouter>;
}

// Custom render function with all providers
function customRender(ui: ReactElement, options?: Omit<RenderOptions, "wrapper">) {
  return render(ui, { wrapper: AllProviders, ...options });
}

// Render with router only
function renderWithRouter(ui: ReactElement, options?: Omit<RenderOptions, "wrapper">) {
  return render(ui, { wrapper: RouterWrapper, ...options });
}

// Re-export everything from testing-library
export * from "@testing-library/react";
export { customRender as render, renderWithRouter };

// Mock cart store helper
export function mockCartStore(items: unknown[] = []) {
  const mockStore = {
    items,
    addToCart: vi.fn(),
    removeFromCart: vi.fn(),
    updateQuantity: vi.fn(),
    clearCart: vi.fn(),
  };

  return vi.fn((selector?: (state: typeof mockStore) => unknown) => {
    if (typeof selector === "function") {
      return selector(mockStore);
    }
    return mockStore;
  });
}

// Mock theme store helper
export function mockThemeStore(theme: "light" | "dark" = "dark") {
  return vi.fn(() => ({
    theme,
    toggleTheme: vi.fn(),
  }));
}