import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { BrowserRouter } from "react-router-dom";
import Index from "@/pages/Index";
import { products } from "@/lib/mockData";

// Mock ProductCard component
vi.mock("@/components/ProductCard", () => ({
  default: ({ product }: { product: typeof products[0] }) => (
    <div data-testid={`product-card-${product.id}`}>{product.name}</div>
  ),
}));

// Mock Button component
vi.mock("@/components/ui/button", () => ({
  Button: ({ children, ...props }: React.ButtonHTMLAttributes<HTMLButtonElement> & { children: React.ReactNode }) => (
    <button {...props}>{children}</button>
  ),
}));

const renderWithRouter = (component: React.ReactElement) => {
  return render(<BrowserRouter>{component}</BrowserRouter>);
};

describe("Index Page", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders hero section with correct content", () => {
    renderWithRouter(<Index />);

    // Check hero heading
    expect(screen.getByText(/Elevate Your/i)).toBeInTheDocument();
    expect(screen.getByText(/Experience/i)).toBeInTheDocument();

    // Check hero subtitle
    expect(screen.getByText(/Premium Cannabis/i)).toBeInTheDocument();

    // Check hero description
    expect(
      screen.getByText(/Curated, lab-tested products for the modern connoisseur/i)
    ).toBeInTheDocument();
  });

  it("renders Shop Now button with link to shop", () => {
    renderWithRouter(<Index />);

    const shopButton = screen.getByRole("button", { name: /Shop Now/i });
    expect(shopButton).toBeInTheDocument();

    // Check parent is a link to /shop
    const link = shopButton.closest("a");
    expect(link).toHaveAttribute("href", "/shop");
  });

  it("renders featured section with correct heading", () => {
    renderWithRouter(<Index />);

    expect(screen.getByText(/Featured/i)).toBeInTheDocument();
    expect(screen.getByText(/Staff picks this week/i)).toBeInTheDocument();
  });

  it("renders View all link to shop page", () => {
    renderWithRouter(<Index />);

    const viewAllLink = screen.getByText(/View all/i);
    expect(viewAllLink).toBeInTheDocument();
    expect(viewAllLink.closest("a")).toHaveAttribute("href", "/shop");
  });

  it("displays first 3 products as featured", async () => {
    renderWithRouter(<Index />);

    // Should show first 3 products from mockData
    const featuredProducts = products.slice(0, 3);
    await waitFor(() => {
      featuredProducts.forEach((product) => {
        expect(screen.getByTestId(`product-card-${product.id}`)).toBeInTheDocument();
        expect(screen.getByText(product.name)).toBeInTheDocument();
      });
    });
  });

  it("does not display more than 3 featured products", () => {
    renderWithRouter(<Index />);

    // Should not show 4th product
    const fourthProduct = products[3];
    if (fourthProduct) {
      expect(
        screen.queryByTestId(`product-card-${fourthProduct.id}`)
      ).not.toBeInTheDocument();
    }
  });

  it("has correct semantic structure", () => {
    renderWithRouter(<Index />);

    // Check for headings
    const h1 = screen.getByRole("heading", { level: 1 });
    expect(h1).toBeInTheDocument();

    const h2 = screen.getByRole("heading", { level: 2 });
    expect(h2).toBeInTheDocument();

    // Check sections are rendered
    expect(screen.getByText(/Premium Cannabis/i)).toBeInTheDocument();
    expect(screen.getByText(/Featured/i)).toBeInTheDocument();
  });
});
