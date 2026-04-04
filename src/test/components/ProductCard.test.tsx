import { render, screen, fireEvent } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import { describe, it, expect, beforeEach, vi } from "vitest";
import ProductCard from "@/components/ProductCard";
import { useCartStore } from "@/store/cartStore";
import type { Product } from "@/types";

// Mock the cart store
vi.mock("@/store/cartStore");

const mockUseCartStore = vi.mocked(useCartStore);

const mockProduct: Product = {
  id: 1,
  name: "Test Product",
  description: "This is a test product description",
  price: 29.99,
  image: "test-product.jpg",
  category: "flowers",
  thc: "20%",
  cbd: "1%",
  strain: "Sativa"
};

describe("ProductCard", () => {
  const mockAddToCart = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
    
    mockUseCartStore.mockReturnValue({
      items: [],
      addToCart: mockAddToCart,
      removeFromCart: vi.fn(),
      updateQuantity: vi.fn(),
      clearCart: vi.fn(),
    });
  });

  it("renders product information correctly", () => {
    render(
      <BrowserRouter>
        <ProductCard product={mockProduct} index={0} />
      </BrowserRouter>
    );

    expect(screen.getByText("Test Product")).toBeInTheDocument();
    expect(screen.getByText("This is a test product description")).toBeInTheDocument();
    expect(screen.getByText("$29.99")).toBeInTheDocument();
    expect(screen.getByText("flowers")).toBeInTheDocument();
  });

  it("displays THC information when available", () => {
    render(
      <BrowserRouter>
        <ProductCard product={mockProduct} index={0} />
      </BrowserRouter>
    );

    expect(screen.getByText("THC 20%")).toBeInTheDocument();
  });

  it("displays strain information when available", () => {
    render(
      <BrowserRouter>
        <ProductCard product={mockProduct} index={0} />
      </BrowserRouter>
    );

    expect(screen.getByText("Sativa")).toBeInTheDocument();
  });

  it("does not display THC/CBD when not available", () => {
    const productWithoutCannabinoids: Product = {
      ...mockProduct,
      thc: undefined,
      cbd: undefined
    };

    render(
      <BrowserRouter>
        <ProductCard product={productWithoutCannabinoids} index={0} />
      </BrowserRouter>
    );

    expect(screen.queryByText(/THC/)).not.toBeInTheDocument();
    expect(screen.queryByText(/CBD/)).not.toBeInTheDocument();
  });

  it("does not display strain when not available", () => {
    const productWithoutStrain: Product = {
      ...mockProduct,
      strain: undefined
    };

    render(
      <BrowserRouter>
        <ProductCard product={productWithoutStrain} index={0} />
      </BrowserRouter>
    );

    expect(screen.queryByText("Sativa")).not.toBeInTheDocument();
  });

  it("renders as a clickable link to product detail page", () => {
    render(
      <BrowserRouter>
        <ProductCard product={mockProduct} index={0} />
      </BrowserRouter>
    );

    // ProductCard is a link wrapper to the product detail page
    const productLink = screen.getByRole("link", { name: /test product/i });
    expect(productLink).toHaveAttribute("href", "/product/1");
  });

  it("has link to product detail page", () => {
    render(
      <BrowserRouter>
        <ProductCard product={mockProduct} index={0} />
      </BrowserRouter>
    );

    const productLink = screen.getByRole("link", { name: /test product/i });
    expect(productLink).toHaveAttribute("href", "/product/1");
  });

  it("displays product image placeholder", () => {
    render(
      <BrowserRouter>
        <ProductCard product={mockProduct} index={0} />
      </BrowserRouter>
    );

    // ProductCard uses emoji placeholder instead of img element
    const imageContainer = screen.getByText("🌿");
    expect(imageContainer).toBeInTheDocument();
  });

  it("formats price correctly", () => {
    render(
      <BrowserRouter>
        <ProductCard product={mockProduct} index={0} />
      </BrowserRouter>
    );

    expect(screen.getByText("$29.99")).toBeInTheDocument();
  });

  it("handles product without image gracefully", () => {
    const productWithoutImage: Product = {
      ...mockProduct,
      image: ""
    };

    render(
      <BrowserRouter>
        <ProductCard product={productWithoutImage} index={0} />
      </BrowserRouter>
    );

    // ProductCard uses emoji placeholder regardless of image prop
    const imageContainer = screen.getByText("🌿");
    expect(imageContainer).toBeInTheDocument();
  });
});
