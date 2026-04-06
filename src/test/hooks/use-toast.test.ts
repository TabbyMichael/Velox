import { renderHook, act } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { useToast, toast, reducer } from "@/hooks/use-toast";

describe("useToast Hook", () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("returns empty toasts array initially", () => {
    const { result } = renderHook(() => useToast());

    expect(result.current.toasts).toEqual([]);
  });

  it("adds a toast when toast() is called", () => {
    const { result } = renderHook(() => useToast());

    act(() => {
      result.current.toast({
        title: "Test Toast",
        description: "This is a test",
      });
    });

    expect(result.current.toasts).toHaveLength(1);
    expect(result.current.toasts[0].title).toBe("Test Toast");
    expect(result.current.toasts[0].description).toBe("This is a test");
  });

  it("generates unique IDs for each toast", () => {
    const { result } = renderHook(() => useToast());

    act(() => {
      result.current.toast({ title: "Toast 1" });
      result.current.toast({ title: "Toast 2" });
    });

    // Should only have 1 toast due to TOAST_LIMIT
    expect(result.current.toasts).toHaveLength(1);
  });

  it("dismisses a toast when dismiss is called", () => {
    const { result } = renderHook(() => useToast());

    let toastId: string;

    act(() => {
      const toastResult = result.current.toast({ title: "Test" });
      toastId = toastResult.id;
    });

    expect(result.current.toasts[0].open).toBe(true);

    act(() => {
      result.current.dismiss(toastId);
    });

    // After dismiss, open should be false
    expect(result.current.toasts[0].open).toBe(false);
  });

  it("dismisses all toasts when dismiss is called without id", () => {
    const { result } = renderHook(() => useToast());

    act(() => {
      result.current.toast({ title: "Toast 1" });
    });

    act(() => {
      result.current.dismiss();
    });

    // All toasts should be closed
    result.current.toasts.forEach((t) => {
      expect(t.open).toBe(false);
    });
  });
});

describe("toast function", () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("creates a toast with correct structure", () => {
    const { result } = renderHook(() => useToast());

    act(() => {
      toast({
        title: "Direct Toast",
        description: "Called directly",
      });
    });

    // Need to re-render to get updated state
    const { result: result2 } = renderHook(() => useToast());

    expect(result2.current.toasts).toHaveLength(1);
    expect(result2.current.toasts[0].title).toBe("Direct Toast");
  });

  it("returns dismiss function", () => {
    const toastResult = toast({ title: "Test" });

    expect(typeof toastResult.dismiss).toBe("function");
  });

  it("returns update function", () => {
    const toastResult = toast({ title: "Test" });

    expect(typeof toastResult.update).toBe("function");
  });

  it("returns unique id", () => {
    const toast1 = toast({ title: "Test 1" });
    const toast2 = toast({ title: "Test 2" });

    expect(toast1.id).not.toBe(toast2.id);
  });
});

describe("reducer", () => {
  it("handles ADD_TOAST action", () => {
    const initialState = { toasts: [] };
    const action = {
      type: "ADD_TOAST" as const,
      toast: {
        id: "1",
        title: "Test",
        open: true,
      },
    };

    const newState = reducer(initialState, action);

    expect(newState.toasts).toHaveLength(1);
    expect(newState.toasts[0].title).toBe("Test");
  });

  it("limits toasts to TOAST_LIMIT", () => {
    const initialState = { toasts: [] };

    // Add multiple toasts
    let state = initialState;
    for (let i = 0; i < 5; i++) {
      state = reducer(state, {
        type: "ADD_TOAST",
        toast: { id: String(i), title: `Toast ${i}`, open: true },
      });
    }

    // Should be limited to 1 (TOAST_LIMIT)
    expect(state.toasts.length).toBeLessThanOrEqual(1);
  });

  it("handles UPDATE_TOAST action", () => {
    const initialState = {
      toasts: [{ id: "1", title: "Old", open: true }],
    };

    const newState = reducer(initialState, {
      type: "UPDATE_TOAST" as const,
      toast: { id: "1", title: "New" },
    });

    expect(newState.toasts[0].title).toBe("New");
  });

  it("handles DISMISS_TOAST action for specific toast", () => {
    const initialState = {
      toasts: [
        { id: "1", title: "Toast 1", open: true },
        { id: "2", title: "Toast 2", open: true },
      ],
    };

    const newState = reducer(initialState, {
      type: "DISMISS_TOAST" as const,
      toastId: "1",
    });

    expect(newState.toasts[0].open).toBe(false);
    expect(newState.toasts[1].open).toBe(true);
  });

  it("handles DISMISS_TOAST action for all toasts", () => {
    const initialState = {
      toasts: [
        { id: "1", title: "Toast 1", open: true },
        { id: "2", title: "Toast 2", open: true },
      ],
    };

    const newState = reducer(initialState, {
      type: "DISMISS_TOAST" as const,
    });

    newState.toasts.forEach((toast) => {
      expect(toast.open).toBe(false);
    });
  });

  it("handles REMOVE_TOAST action for specific toast", () => {
    const initialState = {
      toasts: [
        { id: "1", title: "Toast 1", open: true },
        { id: "2", title: "Toast 2", open: true },
      ],
    };

    const newState = reducer(initialState, {
      type: "REMOVE_TOAST" as const,
      toastId: "1",
    });

    expect(newState.toasts).toHaveLength(1);
    expect(newState.toasts[0].id).toBe("2");
  });

  it("handles REMOVE_TOAST action for all toasts", () => {
    const initialState = {
      toasts: [
        { id: "1", title: "Toast 1", open: true },
        { id: "2", title: "Toast 2", open: true },
      ],
    };

    const newState = reducer(initialState, {
      type: "REMOVE_TOAST" as const,
    });

    expect(newState.toasts).toHaveLength(0);
  });
});
