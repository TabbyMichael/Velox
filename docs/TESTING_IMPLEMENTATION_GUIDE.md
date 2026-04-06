# Frontend Testing Implementation Guide

## Quick Start: Files to Create

This guide provides ready-to-use templates for implementing enterprise-level testing.

---

## 1. Vitest Configuration

**Create: `vitest.config.ts`**

```typescript
/// <reference types="vitest" />
import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react-swc';
import path from 'path';

export default defineConfig({
  plugins: [react()],
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.{test,spec}.{js,mjs,cjs,ts,mts,cts,jsx,tsx}'],
    exclude: ['node_modules', 'dist', 'e2e/**'],
    coverage: {
      provider: 'v8',
      reporter: ['text', 'html', 'lcov', 'json-summary'],
      exclude: [
        'node_modules/**',
        'src/test/**',
        'src/vite-env.d.ts',
        '**/*.config.*',
        '**/types/**',
        'src/main.tsx',
      ],
      statements: 80,
      branches: 75,
      functions: 80,
      lines: 80,
    },
    testTimeout: 10000,
    hookTimeout: 10000,
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
});
```

---

## 2. Enhanced Test Setup

**Update: `src/test/setup.ts`**

```typescript
import '@testing-library/jest-dom';
import { cleanup } from '@testing-library/react';
import { afterEach, vi } from 'vitest';

// Cleanup after each test
afterEach(() => {
  cleanup();
});

// Mock matchMedia for responsive hooks
Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: vi.fn((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })),
});

// Mock ResizeObserver
global.ResizeObserver = vi.fn().mockImplementation(() => ({
  observe: vi.fn(),
  unobserve: vi.fn(),
  disconnect: vi.fn(),
}));

// Mock IntersectionObserver
global.IntersectionObserver = vi.fn().mockImplementation(() => ({
  observe: vi.fn(),
  unobserve: vi.fn(),
  disconnect: vi.fn(),
}));

// Mock scrollTo
window.scrollTo = vi.fn();
```

---

## 3. MSW Handlers

**Create: `src/test/mocks/handlers.ts`**

```typescript
import { http, HttpResponse, delay } from 'msw';
import type { Product } from '@/types';

// Mock data
const products: Product[] = [
  {
    id: 1,
    name: 'Purple Haze',
    description: 'A legendary sativa-dominant strain',
    price: 45.00,
    image: '/images/product-1.jpg',
    category: 'Flower',
    thc: '22%',
    cbd: '0.5%',
    strain: 'Sativa',
  },
  {
    id: 2,
    name: 'OG Kush',
    description: 'The classic West Coast staple',
    price: 50.00,
    image: '/images/product-2.jpg',
    category: 'Flower',
    thc: '25%',
    cbd: '0.3%',
    strain: 'Hybrid',
  },
  {
    id: 3,
    name: 'Golden Extract',
    description: 'Premium live resin concentrate',
    price: 65.00,
    image: '/images/product-4.jpg',
    category: 'Concentrate',
    thc: '85%',
    cbd: '2%',
    strain: 'Indica',
  },
];

export const handlers = [
  // Products API
  http.get('/api/products', async () => {
    await delay(100);
    return HttpResponse.json(products);
  }),

  http.get('/api/products/:id', async ({ params }) => {
    const product = products.find(p => p.id === Number(params.id));
    if (!product) {
      return HttpResponse.json(
        { error: 'Product not found' },
        { status: 404 }
      );
    }
    await delay(50);
    return HttpResponse.json(product);
  }),

  // Checkout API
  http.post('/api/checkout', async ({ request }) => {
    const body = await request.json();
    await delay(200);
    return HttpResponse.json({
      orderId: 'ord_123',
      status: 'pending',
      ...body,
    });
  }),

  // Auth API
  http.post('/api/auth/login', async ({ request }) => {
    const { email, password } = await request.json() as any;
    await delay(100);
    
    if (email === 'test@example.com' && password === 'password') {
      return HttpResponse.json({
        user: { id: 1, email, name: 'Test User' },
        token: 'mock-jwt-token',
      });
    }
    
    return HttpResponse.json(
      { error: 'Invalid credentials' },
      { status: 401 }
    );
  }),
];
```

**Create: `src/test/mocks/server.ts`**

```typescript
import { setupServer } from 'msw/node';
import { handlers } from './handlers';

export const server = setupServer(...handlers);
```

**Create: `src/test/mocks/browser.ts`**

```typescript
import { setupWorker } from 'msw/browser';
import { handlers } from './handlers';

export const worker = setupWorker(...handlers);
```

**Update setup file to start MSW:**

```typescript
// Add to src/test/setup.ts
import { server } from './mocks/server';

beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

// Export for test utilities
export { server };
```

---

## 4. Test Factories

**Create: `src/test/factories/index.ts`**

```typescript
import { faker } from '@faker-js/faker';
import type { Product, CartItem } from '@/types';

export function createProduct(overrides?: Partial<Product>): Product {
  return {
    id: faker.number.int({ min: 1, max: 1000 }),
    name: faker.commerce.productName(),
    description: faker.commerce.productDescription(),
    price: parseFloat(faker.commerce.price({ min: 10, max: 100 })),
    image: faker.image.urlPicsumPhotos(),
    category: faker.helpers.arrayElement(['Flower', 'Edible', 'Concentrate', 'Tincture']),
    thc: `${faker.number.int({ min: 15, max: 30 })}%`,
    cbd: `${faker.number.int({ min: 0, max: 5 })}%`,
    strain: faker.helpers.arrayElement(['Sativa', 'Indica', 'Hybrid']),
    ...overrides,
  };
}

export function createProductList(count = 5): Product[] {
  return Array.from({ length: count }, (_, i) => 
    createProduct({ id: i + 1 })
  );
}

export function createCartItem(overrides?: Partial<CartItem>): CartItem {
  return {
    ...createProduct(overrides),
    quantity: faker.number.int({ min: 1, max: 5 }),
    ...overrides,
  };
}

export function createCartItemList(count = 3): CartItem[] {
  return Array.from({ length: count }, (_, i) => 
    createCartItem({ id: i + 1 })
  );
}
```

---

## 5. Test Utilities

**Create: `src/test/utils.tsx`**

```typescript
import { ReactElement, ReactNode } from 'react';
import { render, RenderOptions } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { TooltipProvider } from '@/components/ui/tooltip';
import { Toaster } from '@/components/ui/toaster';

// Create a new query client for each test
function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        gcTime: 0,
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

// Custom render function
function customRender(
  ui: ReactElement,
  options?: Omit<RenderOptions, 'wrapper'>
) {
  return render(ui, { wrapper: AllProviders, ...options });
}

// Re-export everything
export * from '@testing-library/react';
export { customRender as render };

// Helper to wait for loading states
export async function waitForLoadingToFinish() {
  const { waitForElementToBeRemoved } = await import('@testing-library/react');
  try {
    await waitForElementToBeRemoved(
      () => screen.queryAllByRole('progressbar'),
      { timeout: 2000 }
    );
  } catch {
    // No loading indicators found
  }
}
```

---

## 6. Playwright E2E Configuration

**Update: `playwright.config.ts`**

```typescript
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: [
    ['html'],
    ['json', { outputFile: 'playwright-report/results.json' }],
  ],
  use: {
    baseURL: 'http://localhost:5173',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
    {
      name: 'firefox',
      use: { ...devices['Desktop Firefox'] },
    },
    {
      name: 'webkit',
      use: { ...devices['Desktop Safari'] },
    },
    {
      name: 'mobile-chrome',
      use: { ...devices['Pixel 5'] },
    },
  ],
  webServer: {
    command: 'npm run dev',
    url: 'http://localhost:5173',
    reuseExistingServer: !process.env.CI,
    timeout: 120000,
  },
});
```

---

## 7. E2E Test Examples

**Create: `e2e/app.spec.ts`**

```typescript
import { test, expect } from '@playwright/test';

test.describe('Application', () => {
  test('homepage loads correctly', async ({ page }) => {
    await page.goto('/');
    
    await expect(page).toHaveTitle(/Elevate/i);
    await expect(page.getByRole('heading', { name: /elevate/i })).toBeVisible();
  });

  test('navigation works', async ({ page }) => {
    await page.goto('/');
    
    await page.click('a[href="/shop"]');
    await expect(page).toHaveURL('/shop');
    
    await page.click('a[href="/"]');
    await expect(page).toHaveURL('/');
  });
});

test.describe('Shop Page', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/shop');
  });

  test('displays products', async ({ page }) => {
    const products = page.locator('[data-testid="product-card"]');
    await expect(products.first()).toBeVisible();
    
    const count = await products.count();
    expect(count).toBeGreaterThan(0);
  });

  test('filters products by category', async ({ page }) => {
    await page.click('button:has-text("Flower")');
    
    // Wait for products to update
    await page.waitForTimeout(300);
    
    const products = page.locator('[data-testid="product-card"]');
    const count = await products.count();
    
    for (let i = 0; i < count; i++) {
      const category = await products.nth(i)
        .locator('[data-testid="product-category"]')
        .textContent();
      expect(category).toContain('Flower');
    }
  });

  test('navigates to product detail', async ({ page }) => {
    await page.click('[data-testid="product-card"]:first-child a');
    
    await expect(page).toHaveURL(/\/product\/\d+/);
  });
});

test.describe('Cart', () => {
  test('empty cart state', async ({ page }) => {
    await page.goto('/cart');
    
    await expect(page.getByText(/your cart is empty/i)).toBeVisible();
  });

  test('add to cart updates badge', async ({ page }) => {
    await page.goto('/shop');
    await page.click('[data-testid="add-to-cart"]:first-child');
    
    const badge = page.locator('[data-testid="cart-badge"]');
    await expect(badge).toContainText('1');
  });
});
```

**Create: `e2e/checkout.spec.ts`**

```typescript
import { test, expect } from '@playwright/test';

test.describe('Checkout Flow', () => {
  test('complete checkout journey', async ({ page }) => {
    // Add item to cart
    await page.goto('/shop');
    await page.click('[data-testid="add-to-cart"]:first-child');
    
    // Go to cart
    await page.click('a[href="/cart"]');
    await expect(page.locator('[data-testid="cart-item"]')).toBeVisible();
    
    // Proceed to checkout
    await page.click('button:has-text("Checkout")');
    
    // Verify checkout page loaded
    await expect(page).toHaveURL(/checkout/);
  });
});
```

---

## 8. Update package.json Scripts

```json
{
  "scripts": {
    "test": "vitest run",
    "test:watch": "vitest",
    "test:ui": "vitest --ui",
    "test:coverage": "vitest run --coverage",
    "test:e2e": "playwright test",
    "test:e2e:ui": "playwright test --ui",
    "test:a11y": "vitest run --coverage --reporter=json"
  }
}
```

---

## 9. Install Additional Dependencies

```bash
# Testing utilities
npm install -D @testing-library/user-event @faker-js/faker

# MSW for API mocking
npm install -D msw

# Accessibility testing
npm install -D jest-axe @types/jest-axe

# Coverage reporter
npm install -D @vitest/coverage-v8
```

---

## 10. Pre-commit Configuration

**Create: `.husky/pre-commit`**

```bash
#!/usr/bin/env sh
. "$(dirname -- "$0")/_/husky.sh"

npm run lint
npm run test -- --run
```

**Add to package.json:**

```json
{
  "scripts": {
    "prepare": "husky install"
  },
  "lint-staged": {
    "*.{ts,tsx}": [
      "eslint --fix",
      "vitest related --run"
    ]
  }
}
```

---

## Implementation Order

1. **Week 1: Foundation**
   - [ ] Create `vitest.config.ts`
   - [ ] Update `src/test/setup.ts`
   - [ ] Create MSW handlers and server
   - [ ] Create test factories
   - [ ] Create test utilities

2. **Week 2: Unit & Component Tests**
   - [ ] Add tests for Index page
   - [ ] Add tests for ProductDetail page
   - [ ] Add tests for hooks (use-mobile, use-toast)
   - [ ] Add tests for themeStore
   - [ ] Add accessibility tests to all components

3. **Week 3: E2E Tests**
   - [ ] Update `playwright.config.ts`
   - [ ] Create `e2e/app.spec.ts`
   - [ ] Create `e2e/checkout.spec.ts`
   - [ ] Create `e2e/auth.spec.ts` (when auth is implemented)

4. **Week 4: CI/CD**
   - [ ] Create `.github/workflows/test.yml`
   - [ ] Set up Codecov integration
   - [ ] Add pre-commit hooks
   - [ ] Document testing conventions