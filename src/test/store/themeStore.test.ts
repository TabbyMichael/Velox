import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { useThemeStore } from "@/store/themeStore";

describe("ThemeStore", () => {
  beforeEach(() => {
    // Reset the store before each test
    useThemeStore.setState({ theme: "dark" });
    // Reset document class
    document.documentElement.classList.remove("light", "dark");
    document.documentElement.classList.add("dark");
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("has dark as default theme", () => {
    const state = useThemeStore.getState();
    expect(state.theme).toBe("dark");
  });

  it("toggles theme from dark to light", () => {
    const { toggleTheme } = useThemeStore.getState();

    toggleTheme();

    const newState = useThemeStore.getState();
    expect(newState.theme).toBe("light");
  });

  it("toggles theme from light back to dark", () => {
    // Set to light first
    useThemeStore.setState({ theme: "light" });
    document.documentElement.classList.remove("dark");
    document.documentElement.classList.add("light");

    const { toggleTheme } = useThemeStore.getState();

    toggleTheme();

    const newState = useThemeStore.getState();
    expect(newState.theme).toBe("dark");
  });

  it("removes dark class from document when switching to light", () => {
    document.documentElement.classList.add("dark");

    const { toggleTheme } = useThemeStore.getState();
    toggleTheme();

    expect(document.documentElement.classList.contains("dark")).toBe(false);
  });

  it("adds dark class to document when switching to dark", () => {
    // Start with light
    useThemeStore.setState({ theme: "light" });
    document.documentElement.classList.remove("dark");

    const { toggleTheme } = useThemeStore.getState();
    toggleTheme();

    expect(document.documentElement.classList.contains("dark")).toBe(true);
  });

  it("maintains theme state across multiple toggles", () => {
    const { toggleTheme } = useThemeStore.getState();

    // Toggle multiple times
    toggleTheme(); // dark -> light
    toggleTheme(); // light -> dark
    toggleTheme(); // dark -> light

    const finalState = useThemeStore.getState();
    expect(finalState.theme).toBe("light");
  });
});
