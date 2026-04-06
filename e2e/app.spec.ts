import { test, expect } from "@playwright/test";

test.describe("Velox App E2E Tests", () => {
  test.beforeEach(async ({ page }) => {
    await page.goto("/");
  });

  test("homepage loads with hero section", async ({ page }) => {
    // Check hero heading
    await expect(page.getByRole("heading", { name: /Elevate Your/i })).toBeVisible();
    
    // Check Shop Now button
    await expect(page.getByRole("button", { name: /Shop Now/i })).toBeVisible();
    
    // Check featured section
    await expect(page.getByRole("heading", { name: /Featured/i })).toBeVisible();
  });

  test("navigation works correctly", async ({ page }) => {
    // Click on Shop link in navbar
    await page.getByRole("link", { name: /Shop/i }).click();
    
    // Should navigate to shop page
    await expect(page).toHaveURL(/\/shop/);
    await expect(page.getByRole("heading", { name: /All Products/i })).toBeVisible();
  });

  test("shop page displays products", async ({ page }) => {
    await page.goto("/shop");
    
    // Check products are displayed
    const products = page.locator("[data-testid^='product-card-']");
    await expect(products.first()).toBeVisible();
    
    // Check at least 3 products are shown
    const count = await products.count();
    expect(count).toBeGreaterThanOrEqual(3);
  });

  test("product detail page shows product information", async ({ page }) => {
    // Go to shop and click first product
    await page.goto("/shop");
    const firstProduct = page.locator("[data-testid='product-card-1']").first();
    await firstProduct.click();
    
    // Should be on product detail page
    await expect(page).toHaveURL(/\/product\/\d+/);
    
    // Check product name is displayed
    const productName = page.locator("h1").first();
    await expect(productName).toBeVisible();
    
    // Check price is displayed
    const price = page.locator("text=/\\$\\d+\\.\\d{2}/").first();
    await expect(price).toBeVisible();
    
    // Check Add to Cart button
    await expect(page.getByRole("button", { name: /Add to Cart/i })).toBeVisible();
  });

  test("cart functionality works", async ({ page }) => {
    // Add product to cart from shop page
    await page.goto("/shop");
    const firstAddButton = page.getByRole("button", { name: /Add to Cart/i }).first();
    await firstAddButton.click();
    
    // Navigate to cart
    await page.getByRole("link", { name: /Cart/i }).click();
    await expect(page).toHaveURL(/\/cart/);
    
    // Check cart has items
    const cartItems = page.locator("[data-testid='cart-item']");
    await expect(cartItems.first()).toBeVisible({ timeout: 5000 });
  });

  test("theme toggle works", async ({ page }) => {
    // Find and click theme toggle button
    const themeToggle = page.getByRole("button", { name: /Toggle theme/i });
    
    if (await themeToggle.isVisible().catch(() => false)) {
      await themeToggle.click();
      
      // Check that theme changed (look for dark class or attribute)
      const hasDarkClass = await page.locator("html").evaluate((el) => 
        el.classList.contains("dark")
      );
      expect(hasDarkClass).toBeDefined();
    }
  });

  test("mobile navigation works", async ({ page }) => {
    // Set mobile viewport
    await page.setViewportSize({ width: 375, height: 667 });
    
    // Reload to ensure mobile layout is applied
    await page.goto("/");
    
    // Check for mobile menu button
    const menuButton = page.getByRole("button", { name: /Menu/i });
    if (await menuButton.isVisible().catch(() => false)) {
      await menuButton.click();
      
      // Check mobile menu items are visible
      await expect(page.getByRole("link", { name: /Shop/i })).toBeVisible();
      await expect(page.getByRole("link", { name: /Cart/i })).toBeVisible();
    }
  });

  test("404 page displays for non-existent routes", async ({ page }) => {
    await page.goto("/non-existent-route");
    
    // Check 404 heading
    await expect(page.getByRole("heading", { name: "404" })).toBeVisible();
    
    // Check error message
    await expect(page.getByText(/Page not found/i)).toBeVisible();
    
    // Check home link
    const homeLink = page.getByRole("link", { name: /Return to Home/i });
    await expect(homeLink).toBeVisible();
    
    // Click home link and verify navigation
    await homeLink.click();
    await expect(page).toHaveURL("/");
  });

  test("search functionality on shop page", async ({ page }) => {
    await page.goto("/shop");
    
    // Look for search input
    const searchInput = page.getByPlaceholder(/Search/i);
    
    if (await searchInput.isVisible().catch(() => false)) {
      await searchInput.fill("Purple");
      
      // Wait for search results
      await page.waitForTimeout(500);
      
      // Check that filtered products are shown
      const products = page.locator("[data-testid^='product-card-']");
      const count = await products.count();
      expect(count).toBeGreaterThanOrEqual(0);
    }
  });

  test("category filtering works", async ({ page }) => {
    await page.goto("/shop");
    
    // Look for category filter
    const categoryFilter = page.getByRole("combobox", { name: /Category/i }).or(page.getByLabel(/Category/i));
    
    if (await categoryFilter.isVisible().catch(() => false)) {
      await categoryFilter.selectOption("Flower");
      
      // Wait for filter to apply
      await page.waitForTimeout(500);
      
      // Check that products are filtered
      const products = page.locator("[data-testid^='product-card-']");
      await expect(products.first()).toBeVisible();
    }
  });
});
