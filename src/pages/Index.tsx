import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import ProductCard from "@/components/ProductCard";
import { products } from "@/lib/mockData";

const Index = () => {
  const featured = products.slice(0, 3);

  return (
    <div>
      {/* Hero */}
      <section className="relative flex min-h-screen items-center justify-center overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-b from-background via-background to-secondary/20" />
        <div className="relative z-10 container text-center">
          <p className="animate-fade-in text-xs font-medium uppercase tracking-[0.3em] text-primary">
            Premium Cannabis
          </p>
          <h1 className="mt-4 animate-fade-in font-display text-5xl font-bold leading-tight md:text-7xl" style={{ animationDelay: "100ms" }}>
            Elevate Your
            <br />
            <span className="text-primary">Experience</span>
          </h1>
          <p className="mx-auto mt-6 max-w-md animate-fade-in text-muted-foreground" style={{ animationDelay: "200ms" }}>
            Curated, lab-tested products for the modern connoisseur. Quality you can trust, delivered to your door.
          </p>
          <div className="mt-10 animate-fade-in" style={{ animationDelay: "300ms" }}>
            <Link to="/shop">
              <Button className="rounded-full bg-primary px-8 py-3 text-sm font-semibold text-primary-foreground transition-all hover:brightness-110 hover:shadow-[var(--shadow-gold)]">
                Shop Now
              </Button>
            </Link>
          </div>
        </div>
      </section>

      {/* Featured */}
      <section className="container pb-24">
        <div className="flex items-end justify-between">
          <div>
            <h2 className="font-display text-3xl font-bold">Featured</h2>
            <p className="mt-1 text-muted-foreground">Staff picks this week</p>
          </div>
          <Link to="/shop" className="text-sm text-primary transition-colors hover:underline">
            View all →
          </Link>
        </div>
        <div className="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {featured.map((product, i) => (
            <ProductCard key={product.id} product={product} index={i} />
          ))}
        </div>
      </section>
    </div>
  );
};

export default Index;
