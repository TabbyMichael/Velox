import { Link } from "react-router-dom";
import { Minus, Plus, Trash2, ArrowLeft } from "lucide-react";
import { useCartStore, selectTotalPrice } from "@/store/cartStore";
import { Button } from "@/components/ui/button";

const Cart = () => {
  const { items, removeFromCart, updateQuantity, clearCart } = useCartStore();
  const totalPrice = useCartStore(selectTotalPrice);

  return (
    <div className="container py-24">
      <Link
        to="/shop"
        className="inline-flex items-center gap-2 text-sm text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft className="h-4 w-4" /> Continue Shopping
      </Link>

      <h1 className="mt-6 font-display text-4xl font-bold">Your Cart</h1>

      {items.length === 0 ? (
        <div className="mt-16 text-center">
          <p className="text-lg text-muted-foreground">Your cart is empty.</p>
          <Link to="/shop">
            <Button className="mt-6 bg-primary text-primary-foreground hover:brightness-110">
              Browse Shop
            </Button>
          </Link>
        </div>
      ) : (
        <div className="mt-8 grid gap-8 lg:grid-cols-3">
          <div className="lg:col-span-2 space-y-4">
            {items.map((item) => (
              <div
                key={item.id}
                className="flex items-center gap-4 rounded-lg border border-border bg-card p-4"
              >
                <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-md bg-secondary text-2xl">
                  🌿
                </div>
                <div className="flex-1 min-w-0">
                  <h3 className="font-display font-semibold truncate">
                    {item.name}
                  </h3>
                  <p className="text-sm text-muted-foreground">
                    ${item.price.toFixed(2)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => updateQuantity(item.id, item.quantity - 1)}
                    className="rounded-md border border-border p-1 text-muted-foreground transition-colors hover:text-foreground"
                  >
                    <Minus className="h-3 w-3" />
                  </button>
                  <span className="w-6 text-center text-sm font-medium">
                    {item.quantity}
                  </span>
                  <button
                    onClick={() => updateQuantity(item.id, item.quantity + 1)}
                    className="rounded-md border border-border p-1 text-muted-foreground transition-colors hover:text-foreground"
                  >
                    <Plus className="h-3 w-3" />
                  </button>
                </div>
                <p className="w-16 text-right font-semibold text-primary">
                  ${(item.price * item.quantity).toFixed(2)}
                </p>
                <button
                  onClick={() => removeFromCart(item.id)}
                  className="text-muted-foreground transition-colors hover:text-destructive"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>

          <div className="rounded-lg border border-border bg-card p-6 h-fit">
            <h2 className="font-display text-xl font-semibold">Summary</h2>
            <div className="mt-4 space-y-2 text-sm">
              <div className="flex justify-between text-muted-foreground">
                <span>Subtotal</span>
                <span>${totalPrice.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-muted-foreground">
                <span>Shipping</span>
                <span>Free</span>
              </div>
            </div>
            <div className="mt-4 border-t border-border pt-4 flex justify-between font-display text-lg font-bold">
              <span>Total</span>
              <span className="text-primary">${totalPrice.toFixed(2)}</span>
            </div>
            <Button className="mt-6 w-full bg-primary text-primary-foreground hover:brightness-110">
              Checkout
            </Button>
            <button
              onClick={clearCart}
              className="mt-3 w-full text-center text-xs text-muted-foreground transition-colors hover:text-destructive"
            >
              Clear Cart
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

export default Cart;
