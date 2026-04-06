import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { MemoryRouter, Routes, Route } from "react-router-dom";
import ProductDetail from "@/pages/ProductDetail";
import { products } from "@/lib/mockData";

// Mock the cart store module
const mockAddToCart = vi.fn();
const mockToast = vi.fn();

vi.mock("@/store/cartStore", () => ({
  useCartStore: vi.fn((selector) => {
    const store = { addToCart: mockAddToCart };
    return selector ? selector(store) : store;
  }),
}));

vi.mock("@/hooks/use-toast", () => ({
  useToast: vi.fn(() => ({
    toast: mockToast,
  })),
}));

const renderWithRouter = (initialPath: string) => {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <Routes>
        <Route path="/shop" element={<div>Shop Page</div>} />
        <Route path="/product/:id" element={<ProductDetail />} />
      </Routes>
    </MemoryRouter>
  );
};

describe("ProductDetail Page", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders product details with valid ID", () => {
    // Navigate to first product
    window.history.pushState({}, "", "/product/1");
    renderWithRouter("/product/1");

    const product = products[0];
    expect(screen.getByText(product.name)).toBeInTheDocument();
    expect(screen.getByText(product.description)).toBeInTheDocument();
    expect(screen.getByText(`$${product.price.toFixed(2)}`)).toBeInTheDocument();
  });

  it("displays product category", () => {
    window.history.pushState({}, "", "/product/1");
    renderWithRouter("/product/1");

    const product = products[0];
    expect(screen.getByText(product.category)).toBeInTheDocument();
  });

  it("displays THC and CBD information when available", () => {
    window.history.pushState({}, "", "/product/1");
    renderWithRouter("/product/1");

    const product = products[0];
    if (product.thc) {
      expect(screen.getByText(/THC/i)).toBeInTheDocument();
      expect(screen.getByText(product.thc)).toBeInTheDocument();
    }
    if (product.cbd) {
      expect(screen.getByText(/CBD/i)).toBeInTheDocument();
      expect(screen.getByText(product.cbd)).toBeInTheDocument();
    }
  });

  it("displays strain type when available", () => {
    window.history.pushState({}, "", "/product/1");
    renderWithRouter("/product/1");

    const product = products[0];
    if (product.strain) {
      expect(screen.getByText(/Type/i)).toBeInTheDocument();
      expect(screen.getByText(product.strain)).toBeInTheDocument();
    }
  });

  it("renders back to shop link", () => {
    window.history.pushState({}, "", "/product/1");
    renderWithRouter("/product/1");

    const backLink = screen.getByText(/Back to Shop/i);
    expect(backLink).toBeInTheDocument();
    expect(backLink.closest("a")).toHaveAttribute("href", "/shop");
  });

  it("renders Add to Cart button", () => {
    window.history.pushState({}, "", "/product/1");
    renderWithRouter("/product/1");

    const addButton = screen.getByRole("button", { name: /Add to Cart/i });
    expect(addButton).toBeInTheDocument();
  });

  it("calls addToCart and shows toast when Add to Cart is clicked", () => {
    window.history.pushState({}, "", "/product/1");
    renderWithRouter("/product/1");

    const product = products[0];
    const addButton = screen.getByRole("button", { name: /Add to Cart/i });

    fireEvent.click(addButton);

    expect(mockAddToCart).toHaveBeenCalledWith(product);
    expect(mockToast).toHaveBeenCalledWith({
      title: "Added to cart",
      description: `${product.name} has been added to your cart.`,
    });
  });

  it("renders not found message for invalid product ID", () => {
    window.history.pushState({}, "", "/product/999");
    renderWithRouter("/product/999");

    expect(screen.getByText(/Product not found/i)).toBeInTheDocument();
  });

  it("displays not found in a centered container", () => {
    window.history.pushState({}, "", "/product/999");
    renderWithRouter("/product/999");

    const notFoundText = screen.getByText(/Product not found/i);
    expect(notFoundText).toHaveClass("text-muted-foreground");
  });
});
