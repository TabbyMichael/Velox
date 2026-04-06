# Enterprise Frontend Testing Standards

## The Testing Pyramid for Enterprise Applications

```
        ╱╲
       ╱  ╲        E2E Tests (10%)
      ╱────╲       - Critical user journeys
     ╱      ╲      - Cross-browser testing
    ╱────────╲     - Smoke tests
   ╱          ╲    
  ╱────────────╲   Integration Tests (20%)
 ╱              ╲  - Component interactions
╱────────────────╲ - API integration
                  - State management
──────────────────
   Unit Tests (70%)
   - Individual functions
   - Isolated components
   - Utility functions
```

---

## Required Testing Layers

### Layer 1: Unit Tests (Target: 70% of tests)

**Scope:** Isolated functions, hooks, utilities, stores

**Example - Testing a Store:**

```typescript
// src/test/store/cartStore.test.ts
import { describe, it, expect, beforeEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { useCartStore, selectTotalItems, selectTotalPrice } from '@/store/cartStore';
import type { Product } from '@/types';

describe('Cart Store', () => {
  // ✅ Reset state before each test
  beforeEach(() => {
    const { result } = renderHook(() => useCartStore());
    act(() => result.current.clearCart());
  });

  describe('addToCart', () => {
    it('adds new product to empty cart', () => {
      const { result } = renderHook(() => useCartStore());
      const product = createMockProduct();
      
      act(() => result.current.addToCart(product));
      
      expect(result.current.items).toHaveLength(1);
      expect(result.current.items[0].quantity).toBe(1);
    });

    it('increments quantity for existing product', () => {
      const { result } = renderHook(() => useCartStore());
      const product = createMockProduct();
      
      act(() => {
        result.current.addToCart(product);
        result.current.addToCart(product);
      });
      
      expect(result.current.items).toHaveLength(1);
      expect(result.current.items[0].quantity).toBe(2);
    });
  });

  describe('selectors', () => {
    it('calculates total items correctly', () => {
      const state = createCartState([
        { ...mockProduct, quantity: 2 },
        { ...mockProduct, id: 2, quantity: 3 },
      ]);
      
      expect(selectTotalItems(state)).toBe(5);
    });
  });
});

// ✅ Test factories for consistent mocks
function createMockProduct(overrides?: Partial<Product>): Product {
  return {
    id: 1,
    name: 'Test Product',
    description: 'Test Description',
    price: 45.00,
    image: '/test.jpg',
    category: 'Flower',
    ...overrides,
  };
}

function createCartState(items = []) {
  return {
    items,
    addToCart: vi.fn(),
    removeFromCart: vi.fn(),
    updateQuantity: vi.fn(),
    clearCart: vi.fn(),
  };
}
```

---

### Layer 2: Component Tests (Target: 20% of tests)

**Scope:** Component rendering, user interactions, accessibility

**Example - Testing a Component:**

```typescript
// src/test/pages/Cart.test.tsx
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { BrowserRouter } from 'react-router-dom';
import Cart from '@/pages/Cart';
import * as cartStore from '@/store/cartStore';

// ✅ Mock at the module level
vi.mock('@/store/cartStore');

// ✅ Use userEvent for interactions
const user = userEvent.setup();

function renderCart(cartItems = []) {
  mockCartStore(cartItems);
  return render(
    <BrowserRouter>
      <Cart />
    </BrowserRouter>
  );
}

function mockCartStore(items = []) {
  vi.spyOn(cartStore, 'useCartStore').mockImplementation((selector) => {
    const state = {
      items,
      addToCart: vi.fn(),
      removeFromCart: vi.fn(),
      updateQuantity: vi.fn(),
      clearCart: vi.fn(),
    };
    return selector ? selector(state) : state;
  });
}

describe('Cart Page', () => {
  beforeEach(() => vi.clearAllMocks());

  describe('Empty State', () => {
    it('displays empty cart message', () => {
      renderCart([]);
      
      expect(screen.getByText(/your cart is empty/i)).toBeInTheDocument();
      expect(screen.getByRole('link', { name: /browse shop/i })).toBeInTheDocument();
    });

    it('does not show checkout button', () => {
      renderCart([]);
      
      expect(screen.queryByRole('button', { name: /checkout/i })).not.toBeInTheDocument();
    });
  });

  describe('With Items', () => {
    it('displays cart items with correct quantities', () => {
      const items = [
        createMockCartItem({ id: 1, name: 'Product A', quantity: 2 }),
        createMockCartItem({ id: 2, name: 'Product B', quantity: 1 }),
      ];
      renderCart(items);
      
      expect(screen.getByText('Product A')).toBeInTheDocument();
      expect(screen.getByText('Product B')).toBeInTheDocument();
      
      // ✅ Test within specific containers
      const productARow = screen.getByText('Product A').closest('[data-testid="cart-item"]');
      expect(within(productARow!).getByText('2')).toBeInTheDocument();
    });

    it('calculates and displays total price', () => {
      const items = [
        createMockCartItem({ price: 10, quantity: 2 }), // $20
        createMockCartItem({ id: 2, price: 5, quantity: 3 }), // $15
      ];
      renderCart(items);
      
      // Total: $20 + $15 = $35
      expect(screen.getByText('$35.00')).toBeInTheDocument();
    });

    it('removes item when trash button clicked', async () => {
      const mockRemove = vi.fn();
      const items = [createMockCartItem()];
      vi.spyOn(cartStore, 'useCartStore').mockReturnValue({
        items,
        removeFromCart: mockRemove,
        updateQuantity: vi.fn(),
        clearCart: vi.fn(),
        addToCart: vi.fn(),
      });
      
      render(<BrowserRouter><Cart /></BrowserRouter>);
      
      await user.click(screen.getByRole('button', { name: /remove/i }));
      
      expect(mockRemove).toHaveBeenCalledWith(1);
    });
  });

  describe('Accessibility', () => {
    it('has no accessibility violations', async () => {
      const { container } = renderCart([
        createMockCartItem({ name: 'Test Product' }),
      ]);
      
      const results = await axe(container);
      expect(results).toHaveNoViolations();
    });

    it('supports keyboard navigation', async () => {
      renderCart([createMockCartItem()]);
      
      await user.tab(); // Focus first interactive element
      expect(screen.getByRole('button', { name: /continue shopping/i })).toHaveFocus();
    });
  });
});
```

---

### Layer 3: E2E Tests (Target: 10% of tests)

**Scope:** Complete user journeys, cross-component integration

**Example - E2E Testing:**

```typescript
// e2e/checkout.spec.ts
import { test, expect } from '@playwright/test';

test.describe('Checkout Flow', () => {
  test.beforeEach(async ({ page }) => {
    // ✅ Start fresh for each test
    await page.context().clearCookies();
  });

  test('complete purchase journey', async ({ page }) => {
    // Navigate to shop
    await page.goto('/shop');
    
    // Add product to cart
    await page.click('[data-testid="add-to-cart"]:first-of-type');
    
    // Verify cart badge updates
    await expect(page.locator('[data-testid="cart-badge"]')).toContainText('1');
    
    // Go to cart
    await page.click('a[href="/cart"]');
    
    // Verify item in cart
    await expect(page.locator('[data-testid="cart-item"]')).toBeVisible();
    
    // Proceed to checkout
    await page.click('button:has-text("Checkout")');
    
    // Fill checkout form
    await page.fill('input[name="email"]', 'test@example.com');
    await page.fill('input[name="name"]', 'Test User');
    await page.fill('input[name="address"]', '123 Test St');
    
    // Submit order
    await page.click('button:has-text("Place Order")');
    
    // Verify success
    await expect(page).toHaveURL(/.*order-confirmation/);
    await expect(page.locator('h1')).toContainText('Order Confirmed');
  });

  test('product filtering works correctly', async ({ page }) => {
    await page.goto('/shop');
    
    // Initially shows all products
    const allProducts = await page.locator('[data-testid="product-card"]').count();
    expect(allProducts).toBeGreaterThan(0);
    
    // Filter by category
    await page.click('button[aria-pressed="false"]:has-text("Flower")');
    
    // Verify only Flower products shown
    await expect(page.locator('[data-testid="product-category"]')).toContainText('Flower');
  });

  test('cart persistence across page reload', async ({ page }) => {
    await page.goto('/shop');
    await page.click('[data-testid="add-to-cart"]:first-of-type');
    
    // Reload page
    await page.reload();
    
    // Cart should persist
    await expect(page.locator('[data-testid="cart-badge"]')).toContainText('1');
  });
});

// e2e/auth.spec.ts
test.describe('Authentication', () => {
  test('login flow', async ({ page }) => {
    await page.goto('/login');
    
    await page.fill('input[name="email"]', 'user@example.com');
    await page.fill('input[name="password"]', 'securepassword');
    await page.click('button[type="submit"]');
    
    await expect(page).toHaveURL('/dashboard');
    await expect(page.locator('[data-testid="user-menu"]')).toBeVisible();
  });

  test('protected route redirects to login', async ({ page }) => {
    await page.goto('/dashboard');
    
    await expect(page).toHaveURL('/login');
    await expect(page.locator('.login-form')).toBeVisible();
  });
});
```

---

## Testing Conventions

### File Naming

| Type | Pattern | Example |
|------|---------|---------|
| Unit Test | `*.test.ts` | `utils.test.ts` |
| Component Test | `*.test.tsx` | `Button.test.tsx` |
| Hook Test | `*.test.ts` | `useCart.test.ts` |
| E2E Test | `*.spec.ts` | `checkout.spec.ts` |
| Test Utils | `*.testing.ts` | `fixtures.testing.ts` |

### Test Structure (AAA Pattern)

```typescript
describe('Feature or Component', () => {
  it('should [expected behavior]', () => {
    // Arrange
    const input = createMockInput();
    
    // Act
    const result = functionUnderTest(input);
    
    // Assert
    expect(result).toBe(expectedOutput);
  });
});
```

### What to Test

✅ **DO Test:**
- User-visible behavior
- Component rendering
- User interactions (click, type, submit)
- State changes
- API responses (with MSW)
- Error states
- Loading states
- Accessibility
- Edge cases (empty, null, error)

❌ **DON'T Test:**
- Implementation details
- Third-party libraries
- Private methods/functions
- React internals
- CSS styles (unless critical)

---

## Test Data Factories

**Use factories for consistent test data:**

```typescript
// src/test/factories/product.factory.ts
import { faker } from '@faker-js/faker';
import type { Product } from '@/types';

export function createProduct(overrides?: Partial<Product>): Product {
  return {
    id: faker.number.int({ min: 1, max: 1000 }),
    name: faker.commerce.productName(),
    description: faker.commerce.productDescription(),
    price: parseFloat(faker.commerce.price({ min: 10, max: 100 })),
    image: faker.image.url(),
    category: faker.helpers.arrayElement(['Flower', 'Edible', 'Concentrate', 'Tincture']),
    thc: `${faker.number.int({ min: 15, max: 30 })}%`,
    cbd: `${faker.number.int({ min: 0, max: 5 })}%`,
    strain: faker.helpers.arrayElement(['Sativa', 'Indica', 'Hybrid']),
    ...overrides,
  };
}

export function createProductList(count = 5): Product[] {
  return Array.from({ length: count }, () => createProduct());
}
```

---

## Coverage Thresholds

**Minimum thresholds for enterprise:**

```json
{
  "coverageThreshold": {
    "global": {
      "statements": 80,
      "branches": 75,
      "functions": 80,
      "lines": 80
    },
    "./src/components/": {
      "statements": 85,
      "branches": 80
    },
    "./src/pages/": {
      "statements": 85
    },
    "./src/store/": {
      "statements": 95,
      "branches": 90
    },
    "./src/hooks/": {
      "statements": 90
    }
  }
}
```

---

## CI/CD Integration

```yaml
# .github/workflows/test.yml
name: Test

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

jobs:
  unit-tests:
    name: Unit & Integration Tests
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Node.js
        uses: actions/setup-node@v4
        with:
          node-version: '20'
          cache: 'npm'
      
      - name: Install dependencies
        run: npm ci
      
      - name: Run unit tests
        run: npm run test:coverage
      
      - name: Upload coverage
        uses: codecov/codecov-action@v4
        with:
          files: ./coverage/lcov.info
          fail_ci_if_error: true
      
      - name: Check coverage threshold
        run: |
          COVERAGE=$(cat coverage/coverage-summary.json | jq '.total.lines.pct')
          if (( $(echo "$COVERAGE < 80" | bc) )); then
            echo "Coverage $COVERAGE% is below 80% threshold"
            exit 1
          fi

  e2e-tests:
    name: E2E Tests
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Node.js
        uses: actions/setup-node@v4
        with:
          node-version: '20'
          cache: 'npm'
      
      - name: Install dependencies
        run: npm ci
      
      - name: Install Playwright browsers
        run: npx playwright install --with-deps
      
      - name: Run E2E tests
        run: npm run test:e2e
      
      - name: Upload Playwright report
        uses: actions/upload-artifact@v4
        if: failure()
        with:
          name: playwright-report
          path: playwright-report/
          retention-days: 7

  accessibility-tests:
    name: Accessibility Audit
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Node.js
        uses: actions/setup-node@v4
        with:
          node-version: '20'
          cache: 'npm'
      
      - run: npm ci
      - run: npm run test:a11y
```

---

## Pre-commit Hooks

```json
// package.json
{
  "lint-staged": {
    "*.{ts,tsx}": [
      "eslint --fix",
      "vitest related --run"
    ]
  }
}
```

```bash
# .husky/pre-commit
npm run lint-staged
```

---

## Test Checklist for New Features

Before submitting a PR, verify:

- [ ] Unit tests for all new functions/hooks
- [ ] Component tests for UI components
- [ ] Accessibility tests for interactive elements
- [ ] E2E test for user journey (if applicable)
- [ ] Error states tested
- [ ] Loading states tested
- [ ] Edge cases covered (empty, null, error)
- [ ] Coverage threshold met (>80%)
- [ ] Tests pass locally
- [ ] No console errors in test output