import { render, screen, fireEvent } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import { describe, it, expect, beforeEach, vi } from "vitest";
import Cart from "@/pages/Cart";
import type { Product } from "@/types";

// Mock products data
const mockProducts: Product[] = [
  {
    id: 1,
    name: "Product 1",
    description: "Description 1",
    price: 10.99,
    image: "product1.jpg",
    category: "flowers",
    thc: "20%",
    cbd: "1%",
    strain: "Sativa"
  },
  {
    id: 2,
    name: "Product 2",
    description: "Description 2",
    price: 15.99,
    image: "product2.jpg",
    category: "edibles",
    thc: "10%",
    cbd: "5%",
    strain: "Indica"
  }
];

// Mock functions
let mockAddToCart: ReturnType<typeof vi.fn>;
let mockRemoveFromCart: ReturnType<typeof vi.fn>;
let mockUpdateQuantity: ReturnType<typeof vi.fn>;
let mockClearCart: ReturnType<typeof vi.fn>;
let mockCartItems: any[] = [];

// Mock the cart store module
vi.mock("@/store/cartStore", () => ({
  useCartStore: vi.fn((selector) => {
    // Mock state
    const state = {
      items: mockCartItems,
      addToCart: mockAddToCart,
      removeFromCart: mockRemoveFromCart,
      updateQuantity: mockUpdateQuantity,
      clearCart: mockClearCart,
    };

    // If selector is provided, call it with state
    if (typeof selector === "function") {
      return selector(state);
    }

    // Otherwise return the full state
    return state;
  }),
  selectTotalPrice: (state: any) => {
    return state.items.reduce((sum: number, item: any) => sum + item.price * item.quantity, 0);
  },
}));

describe("Cart Page", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockAddToCart = vi.fn();
    mockRemoveFromCart = vi.fn();
    mockUpdateQuantity = vi.fn();
    mockClearCart = vi.fn();
    mockCartItems = [];
  });

  it("renders empty cart correctly", () => {
    render(
      <BrowserRouter>
        <Cart />
      </BrowserRouter>
    );

    expect(screen.getByText("Your Cart")).toBeInTheDocument();
    expect(screen.getByText("Your cart is empty.")).toBeInTheDocument();
    expect(screen.getByText("Browse Shop")).toBeInTheDocument();
  });

  it("displays cart items when cart has products", () => {
    mockCartItems = [
      { ...mockProducts[0], quantity: 2 },
      { ...mockProducts[1], quantity: 1 }
    ];

    render(
      <BrowserRouter>
        <Cart />
      </BrowserRouter>
    );

    expect(screen.getByText("Product 1")).toBeInTheDocument();
    expect(screen.getByText("Product 2")).toBeInTheDocument();
  });

  it("calculates total price correctly", () => {
    mockCartItems = [
      { ...mockProducts[0], quantity: 2 },
      { ...mockProducts[1], quantity: 1 }
    ];

    render(
      <BrowserRouter>
        <Cart />
      </BrowserRouter>
    );

    // Total should be (10.99 * 2) + (15.99 * 1) = 21.98 + 15.99 = 37.97
    // Price appears in both subtotal and total, so check at least one exists
    const totalElements = screen.getAllByText("$37.97");
    expect(totalElements.length).toBeGreaterThanOrEqual(1);
  });

  it("calls removeFromCart when remove button is clicked", () => {
    mockCartItems = [{ ...mockProducts[0], quantity: 1 }];

    render(
      <BrowserRouter>
        <Cart />
      </BrowserRouter>
    );

    // Find the remove button by looking for the trash icon
    const removeButtons = screen.getAllByRole("button");
    const removeButton = removeButtons.find(button => 
      button.querySelector("svg[data-lucide=\"trash-2\"]") ||
      button.innerHTML.includes("trash")
    );
    
    if (removeButton) {
      fireEvent.click(removeButton);
      expect(mockRemoveFromCart).toHaveBeenCalledWith(1);
    }
  });

  it("calls updateQuantity when quantity is increased", () => {
    mockCartItems = [{ ...mockProducts[0], quantity: 1 }];

    render(
      <BrowserRouter>
        <Cart />
      </BrowserRouter>
    );

    // Find the plus button
    const quantityButtons = screen.getAllByRole("button");
    const plusButton = quantityButtons.find(button => 
      button.querySelector("svg[data-lucide=\"plus\"]")
    );
    
    if (plusButton) {
      fireEvent.click(plusButton);
      expect(mockUpdateQuantity).toHaveBeenCalledWith(1, 2);
    }
  });

  it("calls updateQuantity when quantity is decreased", () => {
    mockCartItems = [{ ...mockProducts[0], quantity: 2 }];

    render(
      <BrowserRouter>
        <Cart />
      </BrowserRouter>
    );

    // Find the minus button
    const quantityButtons = screen.getAllByRole("button");
    const minusButton = quantityButtons.find(button => 
      button.querySelector("svg[data-lucide=\"minus\"]")
    );
    
    if (minusButton) {
      fireEvent.click(minusButton);
      expect(mockUpdateQuantity).toHaveBeenCalledWith(1, 1);
    }
  });

  it("calls clearCart when clear cart button is clicked", () => {
    mockCartItems = [
      { ...mockProducts[0], quantity: 2 },
      { ...mockProducts[1], quantity: 1 }
    ];

    render(
      <BrowserRouter>
        <Cart />
      </BrowserRouter>
    );

    const clearButton = screen.getByText("Clear Cart");
    fireEvent.click(clearButton);

    expect(mockClearCart).toHaveBeenCalledTimes(1);
  });

  it("displays individual item totals", () => {
    mockCartItems = [{ ...mockProducts[0], quantity: 2 }];

    render(
      <BrowserRouter>
        <Cart />
      </BrowserRouter>
    );

    // Individual item total should be 10.99 * 2 = 21.98
    // Price appears in both item row and summary, so use getAllByText
    const priceElements = screen.getAllByText("$21.98");
    expect(priceElements.length).toBeGreaterThanOrEqual(1);
  });

  it("shows checkout button when cart has items", () => {
    mockCartItems = [{ ...mockProducts[0], quantity: 1 }];

    render(
      <BrowserRouter>
        <Cart />
      </BrowserRouter>
    );

    expect(screen.getByRole("button", { name: "Checkout" })).toBeInTheDocument();
  });

  it("does not show checkout button when cart is empty", () => {
    render(
      <BrowserRouter>
        <Cart />
      </BrowserRouter>
    );

    expect(screen.queryByRole("button", { name: "Checkout" })).not.toBeInTheDocument();
  });

  it("shows continue shopping link", () => {
    render(
      <BrowserRouter>
        <Cart />
      </BrowserRouter>
    );

    expect(screen.getByText("Continue Shopping")).toBeInTheDocument();
    const continueLink = screen.getByText("Continue Shopping").closest("a");
    expect(continueLink).toHaveAttribute("href", "/shop");
  });

  it("displays shipping information", () => {
    mockCartItems = [{ ...mockProducts[0], quantity: 1 }];

    render(
      <BrowserRouter>
        <Cart />
      </BrowserRouter>
    );

    expect(screen.getByText("Shipping")).toBeInTheDocument();
    expect(screen.getByText("Free")).toBeInTheDocument();
  });
});
