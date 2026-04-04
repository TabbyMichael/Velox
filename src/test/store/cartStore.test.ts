import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { useCartStore, selectTotalItems, selectTotalPrice } from "@/store/cartStore";
import type { Product } from "@/types";

describe("Cart Store", () => {
  beforeEach(() => {
    // Reset the store state before each test
    const { result } = renderHook(() => useCartStore());
    act(() => {
      result.current.clearCart();
    });
  });

  it("should initialize with empty cart", () => {
    const { result } = renderHook(() => useCartStore());
    
    expect(result.current.items).toEqual([]);
  });

  it("should add product to cart", () => {
    const { result } = renderHook(() => useCartStore());
    const product: Product = {
      id: 1,
      name: "Test Product",
      description: "Test Description",
      price: 10.99,
      image: "test.jpg",
      category: "test"
    };

    act(() => {
      result.current.addToCart(product);
    });

    expect(result.current.items).toHaveLength(1);
    expect(result.current.items[0]).toEqual({
      ...product,
      quantity: 1
    });
  });

  it("should increase quantity when adding existing product", () => {
    const { result } = renderHook(() => useCartStore());
    const product: Product = {
      id: 1,
      name: "Test Product",
      description: "Test Description",
      price: 10.99,
      image: "test.jpg",
      category: "test"
    };

    act(() => {
      result.current.addToCart(product);
    });
    act(() => {
      result.current.addToCart(product);
    });

    expect(result.current.items).toHaveLength(1);
    expect(result.current.items[0].quantity).toBe(2);
  });

  it("should remove product from cart", () => {
    const { result } = renderHook(() => useCartStore());
    const product1: Product = {
      id: 1,
      name: "Product 1",
      description: "Description 1",
      price: 10.99,
      image: "test1.jpg",
      category: "test"
    };
    const product2: Product = {
      id: 2,
      name: "Product 2",
      description: "Description 2",
      price: 15.99,
      image: "test2.jpg",
      category: "test"
    };

    act(() => {
      result.current.addToCart(product1);
      result.current.addToCart(product2);
    });

    act(() => {
      result.current.removeFromCart(1);
    });

    expect(result.current.items).toHaveLength(1);
    expect(result.current.items[0].id).toBe(2);
  });

  it("should update product quantity", () => {
    const { result } = renderHook(() => useCartStore());
    const product: Product = {
      id: 1,
      name: "Test Product",
      description: "Test Description",
      price: 10.99,
      image: "test.jpg",
      category: "test"
    };

    act(() => {
      result.current.addToCart(product);
    });

    act(() => {
      result.current.updateQuantity(1, 5);
    });

    expect(result.current.items[0].quantity).toBe(5);
  });

  it("should remove product when quantity is set to 0", () => {
    const { result } = renderHook(() => useCartStore());
    const product: Product = {
      id: 1,
      name: "Test Product",
      description: "Test Description",
      price: 10.99,
      image: "test.jpg",
      category: "test"
    };

    act(() => {
      result.current.addToCart(product);
    });

    act(() => {
      result.current.updateQuantity(1, 0);
    });

    expect(result.current.items).toHaveLength(0);
  });

  it("should remove product when quantity is negative", () => {
    const { result } = renderHook(() => useCartStore());
    const product: Product = {
      id: 1,
      name: "Test Product",
      description: "Test Description",
      price: 10.99,
      image: "test.jpg",
      category: "test"
    };

    act(() => {
      result.current.addToCart(product);
    });

    act(() => {
      result.current.updateQuantity(1, -1);
    });

    expect(result.current.items).toHaveLength(0);
  });

  it("should clear all items from cart", () => {
    const { result } = renderHook(() => useCartStore());
    const product1: Product = {
      id: 1,
      name: "Product 1",
      description: "Description 1",
      price: 10.99,
      image: "test1.jpg",
      category: "test"
    };
    const product2: Product = {
      id: 2,
      name: "Product 2",
      description: "Description 2",
      price: 15.99,
      image: "test2.jpg",
      category: "test"
    };

    act(() => {
      result.current.addToCart(product1);
      result.current.addToCart(product2);
    });

    expect(result.current.items).toHaveLength(2);

    act(() => {
      result.current.clearCart();
    });

    expect(result.current.items).toHaveLength(0);
  });
});

describe("Cart Store Selectors", () => {
  it("selectTotalItems should calculate total quantity", () => {
    const mockState = {
      items: [
        { id: 1, name: "Product 1", price: 10, quantity: 2, image: "", description: "", category: "" },
        { id: 2, name: "Product 2", price: 15, quantity: 3, image: "", description: "", category: "" },
      ],
      addToCart: vi.fn(),
      removeFromCart: vi.fn(),
      updateQuantity: vi.fn(),
      clearCart: vi.fn(),
    };

    const total = selectTotalItems(mockState);
    expect(total).toBe(5);
  });

  it("selectTotalPrice should calculate total price", () => {
    const mockState = {
      items: [
        { id: 1, name: "Product 1", price: 10, quantity: 2, image: "", description: "", category: "" },
        { id: 2, name: "Product 2", price: 15, quantity: 3, image: "", description: "", category: "" },
      ],
      addToCart: vi.fn(),
      removeFromCart: vi.fn(),
      updateQuantity: vi.fn(),
      clearCart: vi.fn(),
    };

    const total = selectTotalPrice(mockState);
    expect(total).toBe(65); // (10 * 2) + (15 * 3) = 20 + 45 = 65
  });

  it("selectTotalItems should return 0 for empty cart", () => {
    const mockState = {
      items: [],
      addToCart: vi.fn(),
      removeFromCart: vi.fn(),
      updateQuantity: vi.fn(),
      clearCart: vi.fn(),
    };

    const total = selectTotalItems(mockState);
    expect(total).toBe(0);
  });

  it("selectTotalPrice should return 0 for empty cart", () => {
    const mockState = {
      items: [],
      addToCart: vi.fn(),
      removeFromCart: vi.fn(),
      updateQuantity: vi.fn(),
      clearCart: vi.fn(),
    };

    const total = selectTotalPrice(mockState);
    expect(total).toBe(0);
  });
});
