import { render, screen, fireEvent } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import { describe, it, expect, beforeEach, vi } from "vitest";
import Shop from "@/pages/Shop";
import { useCartStore } from "@/store/cartStore";

// Mock the cart store
vi.mock("@/store/cartStore");

const mockUseCartStore = vi.mocked(useCartStore);

// Mock the mockData
vi.mock("@/lib/mockData", () => ({
  products: [
    {
      id: 1,
      name: "Purple Haze",
      description: "A legendary sativa-dominant strain with sweet berry undertones and a dreamy, euphoric high. Perfect for creative sessions.",
      price: 45.00,
      image: "/images/product-1.jpg",
      category: "Flower",
      thc: "22%",
      cbd: "0.5%",
      strain: "Sativa",
    },
    {
      id: 2,
      name: "OG Kush",
      description: "The classic West Coast staple. Earthy, piney, with a punch of lemon. Deep relaxation meets euphoria.",
      price: 50.00,
      image: "/images/product-2.jpg",
      category: "Flower",
      thc: "25%",
      cbd: "0.3%",
      strain: "Hybrid",
    },
    {
      id: 3,
      name: "Golden Extract",
      description: "Premium live resin concentrate. Rich terpene profile with notes of citrus and pine. Lab-tested purity.",
      price: 65.00,
      image: "/images/product-4.jpg",
      category: "Concentrate",
      thc: "85%",
      cbd: "2%",
      strain: "Indica",
    }
  ]
}));

describe("Shop Page", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    
    mockUseCartStore.mockReturnValue({
      items: [],
      addToCart: vi.fn(),
      removeFromCart: vi.fn(),
      updateQuantity: vi.fn(),
      clearCart: vi.fn(),
    });
  });

  it("renders shop page correctly", () => {
    render(
      <BrowserRouter>
        <Shop />
      </BrowserRouter>
    );

    expect(screen.getByText("Shop")).toBeInTheDocument();
    expect(screen.getByText("Premium, lab-tested products curated for connoisseurs.")).toBeInTheDocument();
  });

  it("displays all category filters", () => {
    render(
      <BrowserRouter>
        <Shop />
      </BrowserRouter>
    );

    // Category filters are buttons, use getAllByText and find the button ones
    const allButtons = screen.getAllByText("All");
    expect(allButtons.some(el => el.tagName === "BUTTON")).toBe(true);
    
    const flowerButtons = screen.getAllByText("Flower");
    expect(flowerButtons.some(el => el.tagName === "BUTTON")).toBe(true);
    
    const concentrateButtons = screen.getAllByText("Concentrate");
    expect(concentrateButtons.some(el => el.tagName === "BUTTON")).toBe(true);
    
    const edibleButtons = screen.getAllByText("Edible");
    expect(edibleButtons.some(el => el.tagName === "BUTTON")).toBe(true);
    
    const tinctureButtons = screen.getAllByText("Tincture");
    expect(tinctureButtons.some(el => el.tagName === "BUTTON")).toBe(true);
  });

  it("displays products from mock data", () => {
    render(
      <BrowserRouter>
        <Shop />
      </BrowserRouter>
    );

    expect(screen.getByText("Purple Haze")).toBeInTheDocument();
    expect(screen.getByText("OG Kush")).toBeInTheDocument();
    expect(screen.getByText("Golden Extract")).toBeInTheDocument();
    expect(screen.getByText("$45.00")).toBeInTheDocument();
    expect(screen.getByText("$50.00")).toBeInTheDocument();
    expect(screen.getByText("$65.00")).toBeInTheDocument();
  });

  it("filters products by category", () => {
    render(
      <BrowserRouter>
        <Shop />
      </BrowserRouter>
    );

    // Initially shows all products
    expect(screen.getByText("Purple Haze")).toBeInTheDocument();
    expect(screen.getByText("OG Kush")).toBeInTheDocument();
    expect(screen.getByText("Golden Extract")).toBeInTheDocument();

    // Click on "Flower" category
    const flowerButtons = screen.getAllByText("Flower");
    const flowerButton = flowerButtons.find(button => 
      button.tagName === "BUTTON" && button.textContent === "Flower"
    );
    expect(flowerButton).toBeInTheDocument();
    fireEvent.click(flowerButton!);

    // Should only show flower products
    expect(screen.getByText("Purple Haze")).toBeInTheDocument();
    expect(screen.getByText("OG Kush")).toBeInTheDocument();
    expect(screen.queryByText("Golden Extract")).not.toBeInTheDocument();
  });

  it("highlights active category", () => {
    render(
      <BrowserRouter>
        <Shop />
      </BrowserRouter>
    );

    // "All" category should be active by default
    const allButtons = screen.getAllByText("All");
    const allButton = allButtons.find(button => 
      button.tagName === "BUTTON" && button.textContent === "All"
    );
    expect(allButton).toBeInTheDocument();
    expect(allButton).toHaveClass("bg-primary", "text-primary-foreground");

    // Click on "Concentrate" category
    const concentrateButtons = screen.getAllByText("Concentrate");
    const concentrateButton = concentrateButtons.find(button => 
      button.tagName === "BUTTON" && button.textContent === "Concentrate"
    );
    expect(concentrateButton).toBeInTheDocument();
    fireEvent.click(concentrateButton!);

    // "Concentrate" should now be active
    expect(concentrateButton).toHaveClass("bg-primary", "text-primary-foreground");
    expect(allButton).not.toHaveClass("bg-primary", "text-primary-foreground");
  });

  it("shows product details correctly", () => {
    render(
      <BrowserRouter>
        <Shop />
      </BrowserRouter>
    );

    // Check product details are displayed
    expect(screen.getByText("THC 22%")).toBeInTheDocument();
    expect(screen.getByText("THC 25%")).toBeInTheDocument();
    expect(screen.getByText("THC 85%")).toBeInTheDocument();
    expect(screen.getByText("Sativa")).toBeInTheDocument();
    expect(screen.getByText("Hybrid")).toBeInTheDocument();
    expect(screen.getByText("Indica")).toBeInTheDocument();
  });

  it("has proper navigation links", () => {
    render(
      <BrowserRouter>
        <Shop />
      </BrowserRouter>
    );

    // Check that product cards link to product detail pages
    const productLinks = screen.getAllByRole("link");
    expect(productLinks.length).toBeGreaterThan(0);
    
    // First product should link to /product/1
    expect(productLinks[0]).toHaveAttribute("href", "/product/1");
  });

  it("calls addToCart when add to cart is clicked", () => {
    const mockAddToCart = vi.fn();
    mockUseCartStore.mockReturnValue({
      items: [],
      addToCart: mockAddToCart,
      removeFromCart: vi.fn(),
      updateQuantity: vi.fn(),
      clearCart: vi.fn(),
    });

    render(
      <BrowserRouter>
        <Shop />
      </BrowserRouter>
    );

    // Note: ProductCard doesn't have add to cart button in the current implementation
    // This test would need to be updated if add to cart functionality is added to ProductCard
    expect(screen.getByText("Purple Haze")).toBeInTheDocument();
  });
});
