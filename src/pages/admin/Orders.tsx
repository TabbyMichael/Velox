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
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Eye, Package } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import type { Order, OrderItem, Product } from "@/types";

const ORDER_STATUSES = [
  { value: "pending", label: "Pending" },
  { value: "processing", label: "Processing" },
  { value: "shipped", label: "Shipped" },
  { value: "delivered", label: "Delivered" },
  { value: "cancelled", label: "Cancelled" },
];

const mockProducts: Product[] = [
  { id: 1, name: "Purple Haze", description: "", price: 45, image: "", category: "Flower" },
  { id: 2, name: "OG Kush", description: "", price: 40, image: "", category: "Flower" },
];

const mockOrders: Order[] = [
  {
    id: 1001,
    user_id: 1,
    status: "processing",
    total_amount: 149.99,
    items: [
      { id: 1, product_id: 1, quantity: 2, price: 45, product: mockProducts[0] },
      { id: 2, product_id: 2, quantity: 1, price: 40, product: mockProducts[1] },
    ],
    shipping_address: {
      street: "123 Main St",
      city: "San Francisco",
      state: "CA",
      zip: "94102",
      country: "USA",
    },
    created_at: "2024-01-15T10:30:00Z",
    updated_at: "2024-01-15T11:00:00Z",
  },
  {
    id: 1002,
    user_id: 2,
    status: "shipped",
    total_amount: 89.99,
    items: [
      { id: 3, product_id: 1, quantity: 1, price: 45, product: mockProducts[0] },
      { id: 4, product_id: 2, quantity: 1, price: 40, product: mockProducts[1] },
    ],
    shipping_address: {
      street: "456 Oak Ave",
      city: "Los Angeles",
      state: "CA",
      zip: "90001",
      country: "USA",
    },
    created_at: "2024-01-14T15:20:00Z",
    updated_at: "2024-01-15T09:00:00Z",
  },
  {
    id: 1003,
    user_id: 3,
    status: "pending",
    total_amount: 225.00,
    items: [
      { id: 5, product_id: 1, quantity: 5, price: 45, product: mockProducts[0] },
    ],
    shipping_address: {
      street: "789 Pine Rd",
      city: "New York",
      state: "NY",
      zip: "10001",
      country: "USA",
    },
    created_at: "2024-01-16T08:00:00Z",
  },
];

function OrdersContent() {
  const { can } = useRBAC();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [selectedOrder, setSelectedOrder] = useState<Order | null>(null);
  const [isViewDialogOpen, setIsViewDialogOpen] = useState(false);

  const { data: orders = [], isLoading } = useQuery({
    queryKey: ["admin", "orders"],
    queryFn: async () => {
      // const response = await fetch("/api/v1/orders");
      // return response.json();
      return mockOrders;
    },
  });

  const updateStatusMutation = useMutation({
    mutationFn: async ({ orderId, status }: { orderId: number; status: Order["status"] }) => {
      // const response = await fetch(`/api/v1/orders/${orderId}/status`, {
      //   method: "PUT",
      //   headers: { "Content-Type": "application/json" },
      //   body: JSON.stringify({ status }),
      // });
      // return response.json();
      return { id: orderId, status };
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "orders"] });
      toast({ title: "Order status updated" });
    },
  });

  const handleViewOrder = (order: Order) => {
    setSelectedOrder(order);
    setIsViewDialogOpen(true);
  };

  const handleStatusChange = (orderId: number, status: Order["status"]) => {
    updateStatusMutation.mutate({ orderId, status });
  };

  const getStatusBadge = (status: Order["status"]) => {
    const variants: Record<Order["status"], "default" | "secondary" | "outline" | "destructive"> = {
      pending: "outline",
      processing: "secondary",
      shipped: "default",
      delivered: "default",
      cancelled: "destructive",
    };
    return <Badge variant={variants[status]}>{status}</Badge>;
  };

  const canWrite = can("orders:write");

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">Orders</h1>
          <p className="text-muted-foreground">
            Manage and track customer orders
          </p>
        </div>
      </div>

      <DataTable
        data={orders}
        keyExtractor={(order) => order.id}
        isLoading={isLoading}
        searchable
        searchFields={["id"]}
        columns={[
          {
            key: "order_id",
            header: "Order ID",
            cell: (order) => <span className="font-mono font-medium">#{order.id}</span>,
          },
          {
            key: "status",
            header: "Status",
            cell: (order) => getStatusBadge(order.status),
          },
          {
            key: "items",
            header: "Items",
            cell: (order) => (
              <div className="flex items-center gap-2">
                <Package className="h-4 w-4 text-muted-foreground" />
                <span>{order.items.length} items</span>
              </div>
            ),
          },
          {
            key: "total",
            header: "Total",
            cell: (order) => (
              <span className="font-medium">${order.total_amount.toFixed(2)}</span>
            ),
          },
          {
            key: "date",
            header: "Order Date",
            cell: (order) => new Date(order.created_at).toLocaleDateString(),
          },
          {
            key: "actions",
            header: "Update Status",
            cell: (order) =>
              canWrite ? (
                <Select
                  value={order.status}
                  onValueChange={(value: Order["status"]) =>
                    handleStatusChange(order.id, value)
                  }
                >
                  <SelectTrigger className="w-32">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {ORDER_STATUSES.map((status) => (
                      <SelectItem key={status.value} value={status.value}>
                        {status.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              ) : (
                getStatusBadge(order.status)
              ),
          },
        ]}
        actions={[
          {
            label: "View Details",
            onClick: handleViewOrder,
            icon: <Eye className="h-4 w-4" />,
          },
        ]}
      />

      {/* Order Details Dialog */}
      <Dialog open={isViewDialogOpen} onOpenChange={setIsViewDialogOpen}>
        <DialogContent className="sm:max-w-[600px]">
          <DialogHeader>
            <DialogTitle>Order #{selectedOrder?.id}</DialogTitle>
            <DialogDescription>
              Placed on {selectedOrder && new Date(selectedOrder.created_at).toLocaleString()}
            </DialogDescription>
          </DialogHeader>
          {selectedOrder && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-sm text-muted-foreground">Status</span>
                {getStatusBadge(selectedOrder.status)}
              </div>
              
              <div>
                <h4 className="mb-2 font-medium">Order Items</h4>
                <div className="rounded-md border">
                  {selectedOrder.items.map((item: OrderItem, idx: number) => (
                    <div
                      key={item.id}
                      className={`flex items-center justify-between p-3 ${
                        idx !== selectedOrder.items.length - 1 ? "border-b" : ""
                      }`}
                    >
                      <div className="flex items-center gap-3">
                        <div className="h-10 w-10 rounded-md bg-muted" />
                        <div>
                          <p className="font-medium">{item.product.name}</p>
                          <p className="text-sm text-muted-foreground">
                            Qty: {item.quantity} × ${item.price.toFixed(2)}
                          </p>
                        </div>
                      </div>
                      <p className="font-medium">
                        ${(item.quantity * item.price).toFixed(2)}
                      </p>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <h4 className="mb-2 font-medium">Shipping Address</h4>
                <div className="rounded-md bg-muted p-3 text-sm">
                  <p>{selectedOrder.shipping_address.street}</p>
                  <p>
                    {selectedOrder.shipping_address.city},{" "}
                    {selectedOrder.shipping_address.state}{" "}
                    {selectedOrder.shipping_address.zip}
                  </p>
                  <p>{selectedOrder.shipping_address.country}</p>
                </div>
              </div>

              <div className="flex items-center justify-between border-t pt-4">
                <span className="text-lg font-medium">Total</span>
                <span className="text-lg font-bold">
                  ${selectedOrder.total_amount.toFixed(2)}
                </span>
              </div>
            </div>
          )}
          <DialogFooter>
            <Button onClick={() => setIsViewDialogOpen(false)}>Close</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default function Orders() {
  return (
    <ProtectedRoute requiredPermission="orders:read">
      <OrdersContent />
    </ProtectedRoute>
  );
}
