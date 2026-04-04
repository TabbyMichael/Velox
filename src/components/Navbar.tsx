import { Link } from "react-router-dom";
import { ShoppingCart, Sun, Moon } from "lucide-react";
import { useCartStore, selectTotalItems } from "@/store/cartStore";
import { useThemeStore } from "@/store/themeStore";

const Navbar = () => {
  const totalItems = useCartStore(selectTotalItems);
  const { theme, toggleTheme } = useThemeStore();

  return (
    <nav className="fixed top-0 left-0 right-0 z-50 border-b border-border bg-background/80 backdrop-blur-lg">
      <div className="container flex h-16 items-center justify-between">
        <Link to="/" className="font-display text-2xl font-bold text-primary">
          ELEVATE
        </Link>

        <div className="flex items-center gap-6">
          <Link
            to="/shop"
            className="text-sm font-medium tracking-wide text-muted-foreground transition-colors hover:text-foreground"
          >
            SHOP
          </Link>
          <button
            onClick={toggleTheme}
            className="text-muted-foreground transition-colors hover:text-foreground"
            aria-label="Toggle theme"
          >
            {theme === "dark" ? (
              <Sun className="h-4 w-4" />
            ) : (
              <Moon className="h-4 w-4" />
            )}
          </button>
          <Link
            to="/cart"
            className="relative text-muted-foreground transition-colors hover:text-foreground"
          >
            <ShoppingCart className="h-5 w-5" />
            {totalItems > 0 && (
              <span className="absolute -right-2 -top-2 flex h-4 w-4 items-center justify-center rounded-full bg-primary text-[10px] font-semibold text-primary-foreground">
                {totalItems}
              </span>
            )}
          </Link>
        </div>
      </div>
    </nav>
  );
};

export default Navbar;
