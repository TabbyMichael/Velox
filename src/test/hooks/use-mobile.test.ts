import { renderHook, act } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { useIsMobile } from "@/hooks/use-mobile";

describe("useIsMobile Hook", () => {
  const mockMatchMedia = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();

    // Default to desktop width
    mockMatchMedia.mockReturnValue({
      matches: false,
      media: "",
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    });

    Object.defineProperty(window, "matchMedia", {
      writable: true,
      value: mockMatchMedia,
    });

    // Default innerWidth to desktop
    Object.defineProperty(window, "innerWidth", {
      writable: true,
      configurable: true,
      value: 1024,
    });
  });

  it("returns false for desktop viewport", () => {
    const { result } = renderHook(() => useIsMobile());

    // Initial render returns undefined, effect runs after
    act(() => {
      // Trigger effect
    });

    expect(result.current).toBe(false);
  });

  it("returns true for mobile viewport", () => {
    // Set mobile width
    Object.defineProperty(window, "innerWidth", {
      writable: true,
      configurable: true,
      value: 375,
    });

    mockMatchMedia.mockReturnValue({
      matches: true,
      media: "",
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    });

    const { result } = renderHook(() => useIsMobile());

    act(() => {
      // Trigger effect
    });

    expect(result.current).toBe(true);
  });

  it("returns false on initial render (before effect updates state)", () => {
    const { result } = renderHook(() => useIsMobile());

    // The hook initializes with false (not undefined as we initially thought)
    expect(result.current).toBe(false);
  });

  it("adds event listener on mount", () => {
    const addEventListener = vi.fn();
    mockMatchMedia.mockReturnValue({
      matches: false,
      media: "(max-width: 767px)",
      onchange: null,
      addEventListener,
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    });

    renderHook(() => useIsMobile());

    expect(addEventListener).toHaveBeenCalledWith("change", expect.any(Function));
  });

  it("removes event listener on unmount", () => {
    const removeEventListener = vi.fn();
    mockMatchMedia.mockReturnValue({
      matches: false,
      media: "(max-width: 767px)",
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener,
      dispatchEvent: vi.fn(),
    });

    const { unmount } = renderHook(() => useIsMobile());

    unmount();

    expect(removeEventListener).toHaveBeenCalledWith("change", expect.any(Function));
  });

  it("updates when window is resized to mobile", () => {
    let changeHandler: ((e: { matches: boolean }) => void) | null = null;

    mockMatchMedia.mockReturnValue({
      matches: false,
      media: "(max-width: 767px)",
      onchange: null,
      addEventListener: vi.fn((event, handler) => {
        if (event === "change") {
          changeHandler = handler;
        }
      }),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    });

    const { result } = renderHook(() => useIsMobile());

    // Simulate resize to mobile
    act(() => {
      Object.defineProperty(window, "innerWidth", {
        writable: true,
        configurable: true,
        value: 500,
      });

      if (changeHandler) {
        changeHandler({ matches: true });
      }
    });

    expect(result.current).toBe(true);
  });

  it("updates when window is resized to desktop", () => {
    // Start with mobile
    Object.defineProperty(window, "innerWidth", {
      writable: true,
      configurable: true,
      value: 500,
    });

    let changeHandler: ((e: { matches: boolean }) => void) | null = null;

    mockMatchMedia.mockReturnValue({
      matches: true,
      media: "(max-width: 767px)",
      onchange: null,
      addEventListener: vi.fn((event, handler) => {
        if (event === "change") {
          changeHandler = handler;
        }
      }),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    });

    const { result } = renderHook(() => useIsMobile());

    // Simulate resize to desktop
    act(() => {
      Object.defineProperty(window, "innerWidth", {
        writable: true,
        configurable: true,
        value: 1024,
      });

      if (changeHandler) {
        changeHandler({ matches: false });
      }
    });

    expect(result.current).toBe(false);
  });

  it("uses correct breakpoint of 768px", () => {
    renderHook(() => useIsMobile());

    expect(mockMatchMedia).toHaveBeenCalledWith("(max-width: 767px)");
  });
});
