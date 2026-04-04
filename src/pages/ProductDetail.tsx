import { useParams, Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { products } from "@/lib/mockData";
import { useCartStore } from "@/store/cartStore";
import { Button } from "@/components/ui/button";
import { useToast } from "@/hooks/use-toast";

const ProductDetail = () => {
  const { id } = useParams();
  const product = products.find((p) => p.id === Number(id));
  const addToCart = useCartStore((s) => s.addToCart);
  const { toast } = useToast();

  if (!product) {
    return (
      <div className="container flex min-h-screen items-center justify-center py-24">
        <p className="text-muted-foreground">Product not found.</p>
      </div>
    );
  }

  const handleAdd = () => {
    addToCart(product);
    toast({
      title: "Added to cart",
      description: `${product.name} has been added to your cart.`,
    });
  };

  return (
    <div className="container py-24">
      <Link
        to="/shop"
        className="inline-flex items-center gap-2 text-sm text-muted-foreground transition-colors hover:text-foreground"
      >
        <ArrowLeft className="h-4 w-4" /> Back to Shop
      </Link>

      <div className="mt-8 grid gap-10 md:grid-cols-2">
        <div className="aspect-square rounded-lg bg-secondary flex items-center justify-center text-8xl text-muted-foreground/20">
          🌿
        </div>

        <div className="flex flex-col justify-center">
          <span className="text-xs font-medium uppercase tracking-widest text-primary">
            {product.category}
          </span>
          <h1 className="mt-2 font-display text-4xl font-bold">
            {product.name}
          </h1>
          <p className="mt-4 leading-relaxed text-muted-foreground">
            {product.description}
          </p>

          <div className="mt-6 flex gap-6 text-sm">
            {product.thc && (
              <div>
                <span className="text-muted-foreground">THC</span>
                <p className="font-semibold text-foreground">{product.thc}</p>
              </div>
            )}
            {product.cbd && (
              <div>
                <span className="text-muted-foreground">CBD</span>
                <p className="font-semibold text-foreground">{product.cbd}</p>
              </div>
            )}
            {product.strain && (
              <div>
                <span className="text-muted-foreground">Type</span>
                <p className="font-semibold text-foreground">{product.strain}</p>
              </div>
            )}
          </div>

          <p className="mt-8 font-display text-3xl font-bold text-primary">
            ${product.price.toFixed(2)}
          </p>

          <Button
            onClick={handleAdd}
            className="mt-6 w-fit rounded-lg bg-primary px-8 py-3 text-sm font-semibold text-primary-foreground transition-all hover:brightness-110"
          >
            Add to Cart
          </Button>
        </div>
      </div>
    </div>
  );
};

export default ProductDetail;
