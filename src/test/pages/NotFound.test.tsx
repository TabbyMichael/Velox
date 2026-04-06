import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { MemoryRouter, Routes, Route } from "react-router-dom";
import NotFound from "@/pages/NotFound";

// Mock console.error to verify it's called
const mockConsoleError = vi.fn();
const originalConsoleError = console.error;

const renderWithRouter = (initialPath: string) => {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <Routes>
        <Route path="*" element={<NotFound />} />
      </Routes>
    </MemoryRouter>
  );
};

describe("NotFound Page", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    console.error = mockConsoleError;
  });

  afterEach(() => {
    console.error = originalConsoleError;
  });

  it("renders 404 heading", () => {
    renderWithRouter("/non-existent-route");

    expect(screen.getByText("404")).toBeInTheDocument();
  });

  it("renders error message", () => {
    renderWithRouter("/non-existent-route");

    expect(screen.getByText(/Oops! Page not found/i)).toBeInTheDocument();
  });

  it("renders link to return home", () => {
    renderWithRouter("/non-existent-route");

    const homeLink = screen.getByText(/Return to Home/i);
    expect(homeLink).toBeInTheDocument();
    expect(homeLink).toHaveAttribute("href", "/");
  });

  it("logs error to console with the attempted route", async () => {
    const testPath = "/some-invalid-path";
    renderWithRouter(testPath);

    await waitFor(() => {
      expect(mockConsoleError).toHaveBeenCalledWith(
        "404 Error: User attempted to access non-existent route:",
        testPath
      );
    });
  });

  it("has correct semantic structure", () => {
    renderWithRouter("/non-existent-route");

    const heading = screen.getByRole("heading", { level: 1 });
    expect(heading).toHaveTextContent("404");
  });

  it("is displayed in a centered layout", () => {
    renderWithRouter("/non-existent-route");

    // The page should have the expected classes for centering
    const container = screen.getByText("404").closest("div");
    expect(container).toHaveClass("text-center");
  });
});
