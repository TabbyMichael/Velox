import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useRBAC } from "@/hooks/useAuth";
import DataTable from "@/components/admin/DataTable";
import ProtectedRoute from "@/components/admin/ProtectedRoute";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Plus, Pencil, Trash2 } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import type { Product } from "@/types";

const CATEGORIES = ["Flower", "Edibles", "Concentrates", "Vapes", "Accessories"];
const STRAINS = ["Indica", "Sativa", "Hybrid"];

// Mock data
const mockProducts: Product[] = [
  {
    id: 1,
    name: "Purple Haze",
    description: "Premium flower with fruity aroma",
    price: 45.00,
    image: "/images/purple-haze.jpg",
    category: "Flower",
    thc: "22%",
    cbd: "0.5%",
    strain: "Sativa",
  },
  {
    id: 2,
    name: "OG Kush",
    description: "Classic indica strain",
    price: 40.00,
    image: "/images/og-kush.jpg",
    category: "Flower",
    thc: "25%",
    cbd: "0.3%",
    strain: "Indica",
  },
  {
    id: 3,
    name: "Blue Dream Gummies",
    description: "Delicious edible with balanced effects",
    price: 25.00,
    image: "/images/gummies.jpg",
    category: "Edibles",
    thc: "10mg",
    cbd: "5mg",
  },
];

interface ProductFormData {
  name: string;
  description: string;
  price: number;
  category: string;
  thc?: string;
  cbd?: string;
  strain?: string;
  image?: string;
}

function ProductsContent() {
  const { can } = useRBAC();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [editingProduct, setEditingProduct] = useState<Product | null>(null);
  const [formData, setFormData] = useState<ProductFormData>({
    name: "",
    description: "",
    price: 0,
    category: "Flower",
    thc: "",
    cbd: "",
    strain: "",
  });

  const { data: products = [], isLoading } = useQuery({
    queryKey: ["admin", "products"],
    queryFn: async () => {
      // const response = await fetch("/api/v1/products");
      // return response.json();
      return mockProducts;
    },
  });

  const createMutation = useMutation({
    mutationFn: async (data: ProductFormData) => {
      // const response = await fetch("/api/v1/products", {
      //   method: "POST",
      //   headers: { "Content-Type": "application/json" },
      //   body: JSON.stringify(data),
      // });
      // return response.json();
      return { id: Date.now(), ...data };
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "products"] });
      toast({ title: "Product created successfully" });
      setIsDialogOpen(false);
      resetForm();
    },
  });

  const updateMutation = useMutation({
    mutationFn: async ({ id, data }: { id: number; data: ProductFormData }) => {
      // const response = await fetch(`/api/v1/products/${id}`, {
      //   method: "PUT",
      //   headers: { "Content-Type": "application/json" },
      //   body: JSON.stringify(data),
      // });
      // return response.json();
      return { id, ...data };
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "products"] });
      toast({ title: "Product updated successfully" });
      setIsDialogOpen(false);
      setEditingProduct(null);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: async (id: number) => {
      // await fetch(`/api/v1/products/${id}`, { method: "DELETE" });
      return id;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "products"] });
      toast({ title: "Product deleted successfully" });
    },
  });

  const resetForm = () => {
    setFormData({
      name: "",
      description: "",
      price: 0,
      category: "Flower",
      thc: "",
      cbd: "",
      strain: "",
    });
  };

  const handleEdit = (product: Product) => {
    setEditingProduct(product);
    setFormData({
      name: product.name,
      description: product.description,
      price: product.price,
      category: product.category,
      thc: product.thc || "",
      cbd: product.cbd || "",
      strain: product.strain || "",
    });
    setIsDialogOpen(true);
  };

  const handleDelete = (product: Product) => {
    if (confirm(`Are you sure you want to delete ${product.name}?`)) {
      deleteMutation.mutate(product.id);
    }
  };

  const handleSubmit = () => {
    if (editingProduct) {
      updateMutation.mutate({ id: editingProduct.id, data: formData });
    } else {
      createMutation.mutate(formData);
    }
  };

  const getCategoryBadge = (category: string) => {
    const variants: Record<string, "default" | "secondary" | "outline" | "destructive"> = {
      Flower: "default",
      Edibles: "secondary",
      Concentrates: "outline",
      Vapes: "destructive",
      Accessories: "default",
    };
    return <Badge variant={variants[category] || "default"}>{category}</Badge>;
  };

  const canWrite = can("products:write");
  const canDelete = can("products:delete");

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">Products</h1>
          <p className="text-muted-foreground">
            Manage product inventory and details
          </p>
        </div>
        {canWrite && (
          <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
            <DialogTrigger asChild>
              <Button onClick={() => {
                setEditingProduct(null);
                resetForm();
              }}>
                <Plus className="mr-2 h-4 w-4" />
                Add Product
              </Button>
            </DialogTrigger>
            <DialogContent className="sm:max-w-[550px]">
              <DialogHeader>
                <DialogTitle>{editingProduct ? "Edit Product" : "Add Product"}</DialogTitle>
                <DialogDescription>
                  {editingProduct
                    ? "Update product details."
                    : "Create a new product listing."}
                </DialogDescription>
              </DialogHeader>
              <div className="grid gap-4 py-4">
                <div className="grid gap-2">
                  <Label htmlFor="name">Product Name</Label>
                  <Input
                    id="name"
                    value={formData.name}
                    onChange={(e) =>
                      setFormData({ ...formData, name: e.target.value })
                    }
                  />
                </div>
                <div className="grid gap-2">
                  <Label htmlFor="description">Description</Label>
                  <Textarea
                    id="description"
                    value={formData.description}
                    onChange={(e) =>
                      setFormData({ ...formData, description: e.target.value })
                    }
                  />
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div className="grid gap-2">
                    <Label htmlFor="price">Price ($)</Label>
                    <Input
                      id="price"
                      type="number"
                      step="0.01"
                      value={formData.price}
                      onChange={(e) =>
                        setFormData({ ...formData, price: parseFloat(e.target.value) })
                      }
                    />
                  </div>
                  <div className="grid gap-2">
                    <Label htmlFor="category">Category</Label>
                    <Select
                      value={formData.category}
                      onValueChange={(value) =>
                        setFormData({ ...formData, category: value })
                      }
                    >
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {CATEGORIES.map((cat) => (
                          <SelectItem key={cat} value={cat}>
                            {cat}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                </div>
                <div className="grid grid-cols-3 gap-4">
                  <div className="grid gap-2">
                    <Label htmlFor="thc">THC</Label>
                    <Input
                      id="thc"
                      placeholder="e.g., 22%"
                      value={formData.thc}
                      onChange={(e) =>
                        setFormData({ ...formData, thc: e.target.value })
                      }
                    />
                  </div>
                  <div className="grid gap-2">
                    <Label htmlFor="cbd">CBD</Label>
                    <Input
                      id="cbd"
                      placeholder="e.g., 0.5%"
                      value={formData.cbd}
                      onChange={(e) =>
                        setFormData({ ...formData, cbd: e.target.value })
                      }
                    />
                  </div>
                  <div className="grid gap-2">
                    <Label htmlFor="strain">Strain</Label>
                    <Select
                      value={formData.strain || ""}
                      onValueChange={(value) =>
                        setFormData({ ...formData, strain: value })
                      }
                    >
                      <SelectTrigger>
                        <SelectValue placeholder="Select strain" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="">None</SelectItem>
                        {STRAINS.map((strain) => (
                          <SelectItem key={strain} value={strain}>
                            {strain}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                </div>
              </div>
              <DialogFooter>
                <Button type="submit" onClick={handleSubmit}>
                  {editingProduct ? "Save Changes" : "Create Product"}
                </Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        )}
      </div>

      <DataTable
        data={products}
        keyExtractor={(product) => product.id}
        isLoading={isLoading}
        searchable
        searchFields={["name", "description", "category"]}
        columns={[
          {
            key: "product",
            header: "Product",
            cell: (product) => (
              <div className="flex items-center gap-3">
                <div className="h-10 w-10 rounded-md bg-muted" />
                <div>
                  <p className="font-medium">{product.name}</p>
                  <p className="text-sm text-muted-foreground line-clamp-1">
                    {product.description}
                  </p>
                </div>
              </div>
            ),
          },
          {
            key: "category",
            header: "Category",
            cell: (product) => getCategoryBadge(product.category),
          },
          {
            key: "price",
            header: "Price",
            cell: (product) => <span className="font-medium">${product.price.toFixed(2)}</span>,
          },
          {
            key: "thc",
            header: "THC/CBD",
            cell: (product) => (
              <div className="text-sm">
                {product.thc && <p>THC: {product.thc}</p>}
                {product.cbd && <p>CBD: {product.cbd}</p>}
              </div>
            ),
          },
          {
            key: "strain",
            header: "Strain",
            cell: (product) => product.strain || "—",
          },
        ]}
        actions={[
          ...(canWrite
            ? [
                {
                  label: "Edit",
                  onClick: handleEdit,
                  icon: <Pencil className="h-4 w-4" />,
                },
              ]
            : []),
          ...(canDelete
            ? [
                {
                  label: "Delete",
                  onClick: handleDelete,
                  icon: <Trash2 className="h-4 w-4" />,
                  variant: "destructive" as const,
                },
              ]
            : []),
        ]}
      />
    </div>
  );
}

export default function Products() {
  return (
    <ProtectedRoute requiredPermission="products:read">
      <ProductsContent />
    </ProtectedRoute>
  );
}
