import type { Product, CartItem } from "@/types";

let productIdCounter = 1;

/**
 * Create a mock product for testing
 */
export function createProduct(overrides?: Partial<Product>): Product {
  const id = overrides?.id ?? productIdCounter++;
  return {
    id,
    name: `Test Product ${id}`,
    description: `Test product description for product ${id}`,
    price: Math.round((10 + Math.random() * 90) * 100) / 100,
    image: `/images/product-${id}.jpg`,
    category: "Flower",
    thc: `${Math.floor(Math.random() * 15) + 15}%`,
    cbd: `${Math.floor(Math.random() * 5)}%`,
    strain: "Hybrid",
    ...overrides,
  };
}

/**
 * Create a list of mock products
 */
export function createProductList(count = 5, overrides?: Partial<Product>): Product[] {
  return Array.from({ length: count }, (_, i) =>
    createProduct({ ...overrides, id: i + 1 })
  );
}

/**
 * Create a mock cart item for testing
 */
export function createCartItem(overrides?: Partial<CartItem>): CartItem {
  const product = createProduct(overrides);
  return {
    ...product,
    quantity: Math.floor(Math.random() * 5) + 1,
    ...overrides,
  };
}

/**
 * Create a list of mock cart items
 */
export function createCartItemList(count = 3, overrides?: Partial<CartItem>): CartItem[] {
  return Array.from({ length: count }, (_, i) =>
    createCartItem({ ...overrides, id: i + 1 })
  );
}

/**
 * Create a mock product with all fields populated
 */
export function createFullProduct(overrides?: Partial<Product>): Product {
  return createProduct({
    name: "Purple Haze",
    description: "A legendary sativa-dominant strain with sweet berry undertones and a dreamy, euphoric high.",
    price: 45.00,
    category: "Flower",
    thc: "22%",
    cbd: "0.5%",
    strain: "Sativa",
    ...overrides,
  });
}

/**
 * Create a mock product with minimal fields
 */
export function createMinimalProduct(overrides?: Partial<Product>): Product {
  return {
    id: productIdCounter++,
    name: "Minimal Product",
    description: "Minimal description",
    price: 10.00,
    image: "/minimal.jpg",
    category: "Flower",
    ...overrides,
  };
}