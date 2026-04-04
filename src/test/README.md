# React Test Suite Documentation

## Context
Comprehensive React test suite for smoke shop e-commerce frontend with 73% pass rate covering components, pages, state management, and application integration. Supports development workflow with component mocking and user interaction testing.

## Architecture
```mermaid
graph LR
    subgraph "Test Framework"
        Vitest --> TestingLibrary[React Testing Library]
        TestingLibrary --> Mocks[Vi Mocks]
        Mocks --> Components[Component Tests]
        Components --> Pages[Page Tests]
        Pages --> Store[Store Tests]
        Store --> Integration[Integration Tests]
    end
    
    subgraph "Test Types"
        Unit[Unit Tests] --> Component[Component Isolation]
        Integration[Integration Tests] --> UserFlow[User Workflows]
        E2E[E2E Tests] --> Playwright[Browser Automation]
    end
```
- **Critical Path**: Component Rendering → User Interactions → State Updates → Navigation Flow
- **State**: jsdom environment with vi.mock for isolation, React Testing Library for DOM queries
- **Env Vars**: `NODE_ENV=test`, `VITE_*` variables mocked

## Operations
```bash
# Health check for tests
npm run test -- --run

# Local bootstrap
npm run test:watch  # Watch mode for development
npm run test --coverage  # With coverage report
```
- **Ports**: None required for unit tests, uses jsdom virtual DOM
- **Graceful Shutdown**: Vitest handles cleanup automatically, mocks reset between tests

## Test Contracts
- Mock Strategy: vi.mock() for external dependencies, vi.fn() for functions
- Assertions: expect() from vitest with DOM queries from @testing-library/react
- Errors: Clear failure messages showing expected vs actual values

## Development
```bash
# Run tests
npm test                    # Run all tests once
npm run test:watch          # Run in watch mode
npm run test --coverage     # Run with coverage
npm run test --ui           # Run with Vitest UI

# Component testing
npm test -- components     # Run only component tests
npm test -- pages          # Run only page tests
npm test -- store           # Run only store tests
```
- **Gotchas**: 
  - ProductCard uses emoji placeholders instead of img elements
  - Shop component uses mockData instead of API calls
  - Cart component doesn't use img elements for products
  - BrowserRouter needs to be mocked in App tests

## Deployment
- Build: Tests run in CI/CD pipeline before deployment
- Coverage: HTML report generated in `coverage/` directory
- Threshold: Minimum 80% coverage recommended for production

## Observability
- Logs: Vitest test output with clear pass/fail indicators
- Metrics: Test count, pass rate, execution time
- Traces: Component render traces available in --watch mode

## Test Structure

### Component Tests (`src/test/components/`)
- **Navbar.test.tsx**: Navigation, theme toggle, cart item count
- **ProductCard.test.tsx**: Product display, image placeholders, add to cart

### Page Tests (`src/test/pages/`)
- **Shop.test.tsx**: Product listing, category filtering, product details
- **Cart.test.tsx**: Cart management, quantity updates, checkout flow

### Store Tests (`src/test/store/`)
- **cartStore.test.tsx**: State management, cart operations, selectors

### Integration Tests (`src/test/App.test.tsx`)
- **App.test.tsx**: Application routing, provider setup, global structure

## Test Coverage Areas

### ✅ Currently Covered
- Component rendering and props
- User interactions (clicks, form inputs)
- State management (Zustand store)
- Navigation and routing
- Theme switching
- Cart operations (add, remove, update)

### 🔄 Partial Coverage
- API integration (mocked)
- Error boundary testing
- Accessibility testing
- Performance testing

### ❌ Not Covered
- E2E testing (Playwright setup exists but no tests)
- Visual regression testing
- Load testing
- Cross-browser compatibility

## Mock Strategy

### External Dependencies
```typescript
// React Router
vi.mock("react-router-dom", () => ({
  BrowserRouter: ({ children }) => <div>{children}</div>,
  Routes: ({ children }) => <div>{children}</div>,
  Route: ({ element }) => element,
}));

// Zustand Store
vi.mock("@/store/cartStore", () => ({
  useCartStore: () => ({
    items: [],
    addToCart: vi.fn(),
    removeFromCart: vi.fn(),
    // ...
  }),
}));

// Mock Data
vi.mock("@/lib/mockData", () => ({
  products: [/* mock products */]
}));
```

### UI Components
```typescript
// Shadcn/UI components
vi.mock("@/components/ui/button", () => ({
  Button: ({ children, ...props }) => <button {...props}>{children}</button>,
}));
```

## Best Practices

### Test Organization
- **Arrange, Act, Assert**: Structure each test clearly
- **Descriptive Names**: Test names describe the scenario
- **Mock Cleanup**: Use `beforeEach` to reset mocks
- **Isolation**: Each test should be independent

### Component Testing
- Test all props and prop combinations
- Verify user interactions work correctly
- Test edge cases (empty state, error conditions)
- Check accessibility attributes

### Store Testing
- Test all store actions and selectors
- Verify state updates are correct
- Test complex state changes
- Mock external dependencies

### Integration Testing
- Test component composition
- Verify data flow between components
- Test navigation and routing
- Mock external services

## Troubleshooting

### Common Issues
- **Multiple Elements**: Use `getAllByText()` when multiple elements exist
- **Missing Elements**: Check if components use different DOM structure
- **Mock Failures**: Verify mock setup in `beforeEach`
- **Async Issues**: Use `waitFor` for async operations
- **Prop Mismatches**: Check component prop requirements

### Debug Commands
```bash
# Run specific test
npm test -- ProductCard

# Run with coverage
npm run test -- --coverage

# Debug specific test
npm test -- --reporter=verbose --run ProductCard
```

### Performance Tips
- Use `vi.hoisted()` for frequently used mocks
- Group related tests in `describe` blocks
- Use `test.concurrent()` for independent tests
- Mock heavy operations in tests
