import { useState } from "react";
import ProductCard from "@/components/ProductCard";
import { products } from "@/lib/mockData";

const categories = ["All", "Flower", "Concentrate", "Edible", "Tincture"];

const Shop = () => {
  const [activeCategory, setActiveCategory] = useState("All");

  const filtered =
    activeCategory === "All"
      ? products
      : products.filter((p) => p.category === activeCategory);

  return (
    <div className="container py-24">
      <h1 className="font-display text-4xl font-bold">Shop</h1>
      <p className="mt-2 text-muted-foreground">
        Premium, lab-tested products curated for connoisseurs.
      </p>

      <div className="mt-8 flex gap-2 overflow-x-auto pb-2">
        {categories.map((cat) => (
          <button
            key={cat}
            onClick={() => setActiveCategory(cat)}
            className={`whitespace-nowrap rounded-full px-4 py-1.5 text-xs font-medium tracking-wide transition-colors ${
              activeCategory === cat
                ? "bg-primary text-primary-foreground"
                : "bg-secondary text-secondary-foreground hover:bg-secondary/80"
            }`}
          >
            {cat}
          </button>
        ))}
      </div>

      <div className="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {filtered.map((product, i) => (
          <ProductCard key={product.id} product={product} index={i} />
        ))}
      </div>
    </div>
  );
};

export default Shop;
