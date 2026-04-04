import { Link } from "react-router-dom";
import { Product } from "@/types";

interface ProductCardProps {
  product: Product;
  index: number;
}

const ProductCard = ({ product, index }: ProductCardProps) => {
  return (
    <Link
      to={`/product/${product.id}`}
      className="group block animate-fade-in rounded-lg border border-border bg-card transition-all hover:border-primary/30 hover:shadow-[var(--shadow-gold)]"
      style={{ animationDelay: `${index * 100}ms` }}
    >
      <div className="aspect-square overflow-hidden rounded-t-lg bg-secondary">
        <div className="flex h-full items-center justify-center text-4xl text-muted-foreground/30 transition-transform group-hover:scale-105">
          🌿
        </div>
      </div>
      <div className="p-4">
        <div className="mb-1 flex items-center justify-between">
          <span className="text-[10px] font-medium uppercase tracking-widest text-primary">
            {product.category}
          </span>
          {product.strain && (
            <span className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
              {product.strain}
            </span>
          )}
        </div>
        <h3 className="font-display text-lg font-semibold text-foreground">
          {product.name}
        </h3>
        <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
          {product.description}
        </p>
        <div className="mt-3 flex items-center justify-between">
          <span className="text-lg font-semibold text-primary">
            ${product.price.toFixed(2)}
          </span>
          {product.thc && (
            <span className="text-xs text-muted-foreground">
              THC {product.thc}
            </span>
          )}
        </div>
      </div>
    </Link>
  );
};

export default ProductCard;
