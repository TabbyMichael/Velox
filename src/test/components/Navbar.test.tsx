import { render, screen, fireEvent } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import { describe, it, expect, beforeEach, vi } from "vitest";
import Navbar from "@/components/Navbar";

// Mock variables
let mockToggleTheme: ReturnType<typeof vi.fn>;
let mockCartItems: any[] = [];

// Mock the cart store module
vi.mock("@/store/cartStore", () => ({
  useCartStore: vi.fn((selector) => {
    const state = {
      items: mockCartItems,
      addToCart: vi.fn(),
      removeFromCart: vi.fn(),
      updateQuantity: vi.fn(),
      clearCart: vi.fn(),
    };

    // If selector is provided (like selectTotalItems), call it with state
    if (typeof selector === "function") {
      return selector(state);
    }

    return state;
  }),
  selectTotalItems: (state: any) => {
    return state.items.reduce((sum: number, item: any) => sum + item.quantity, 0);
  },
}));

// Mock the theme store
vi.mock("@/store/themeStore", () => ({
  useThemeStore: vi.fn(() => ({
    theme: "light",
    toggleTheme: mockToggleTheme,
  })),
}));

describe("Navbar", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockToggleTheme = vi.fn();
    mockCartItems = [];
  });

  it("renders navigation links correctly", () => {
    render(
      <BrowserRouter>
        <Navbar />
      </BrowserRouter>
    );

    expect(screen.getByText("ELEVATE")).toBeInTheDocument();
    expect(screen.getByText("SHOP")).toBeInTheDocument();
  });

  it("displays cart item count when items are present", () => {
    mockCartItems = [
      { id: 1, name: "Product 1", price: 10, quantity: 2, image: "", description: "", category: "" },
      { id: 2, name: "Product 2", price: 15, quantity: 1, image: "", description: "", category: "" },
    ];

    render(
      <BrowserRouter>
        <Navbar />
      </BrowserRouter>
    );

    expect(screen.getByText("3")).toBeInTheDocument();
  });

  it("does not display cart count when cart is empty", () => {
    render(
      <BrowserRouter>
        <Navbar />
      </BrowserRouter>
    );

    expect(screen.queryByText(/\d+/)).not.toBeInTheDocument();
  });

  it("shows moon icon in light theme", () => {
    render(
      <BrowserRouter>
        <Navbar />
      </BrowserRouter>
    );

    // Check for moon icon (light theme shows moon to switch to dark)
    const themeButton = screen.getByLabelText("Toggle theme");
    expect(themeButton.querySelector("svg")).toBeInTheDocument();
  });

  it("calls toggleTheme when theme button is clicked", () => {
    render(
      <BrowserRouter>
        <Navbar />
      </BrowserRouter>
    );

    const themeButton = screen.getByLabelText("Toggle theme");
    fireEvent.click(themeButton);

    expect(mockToggleTheme).toHaveBeenCalledTimes(1);
  });

  it("has proper navigation links", () => {
    render(
      <BrowserRouter>
        <Navbar />
      </BrowserRouter>
    );

    const homeLink = screen.getByText("ELEVATE");
    const shopLink = screen.getByText("SHOP");
    
    // Cart link doesn't have text, find by href
    const cartLinks = screen.getAllByRole("link");
    const cartLink = cartLinks.find(link => link.getAttribute("href") === "/cart");

    expect(homeLink).toHaveAttribute("href", "/");
    expect(shopLink).toHaveAttribute("href", "/shop");
    expect(cartLink).toHaveAttribute("href", "/cart");
  });
});
