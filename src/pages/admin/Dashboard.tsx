import { useQuery } from "@tanstack/react-query";
import { useRBAC } from "@/hooks/useAuth";
import StatsCard from "@/components/admin/StatsCard";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Users, Package, ShoppingCart, DollarSign, TrendingUp, UserCheck } from "lucide-react";
import type { UserStatistics, Order, Product } from "@/types";

// Mock data for demonstration - replace with actual API calls
const mockUserStats: UserStatistics = {
  total_users: 1250,
  active_users: 1180,
  verified_users: 980,
  admin_users: 5,
  recent_users: 45,
  verification_rate: 78.4,
  users_by_role: { customer: 1240, staff: 5, admin: 5 },
  new_users_last_30_days: 156,
};

const mockRecentOrders: Order[] = [
  {
    id: 1,
    user_id: 1,
    status: "processing",
    total_amount: 149.99,
    items: [],
    shipping_address: { street: "123 Main St", city: "NYC", state: "NY", zip: "10001", country: "US" },
    created_at: "2024-01-15T10:00:00Z",
  },
];

const mockTopProducts: Product[] = [
  { id: 1, name: "Purple Haze", description: "Premium flower", price: 45.00, image: "", category: "Flower" },
  { id: 2, name: "OG Kush", description: "Classic strain", price: 40.00, image: "", category: "Flower" },
];

export default function AdminDashboard() {
  const { isAdmin } = useRBAC();

  const { data: userStats } = useQuery({
    queryKey: ["admin", "user-stats"],
    queryFn: async () => {
      // const response = await fetch("/api/v1/admin/users/statistics");
      // return response.json();
      return mockUserStats;
    },
    enabled: isAdmin(),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold">Dashboard</h1>
        <p className="text-muted-foreground">
          Overview of your store's performance
        </p>
      </div>

      {/* Stats Grid */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <StatsCard
          title="Total Revenue"
          value="$24,500"
          trend={{ value: 12.5, isPositive: true }}
          description="from last month"
          icon={<DollarSign className="h-4 w-4" />}
        />
        <StatsCard
          title="Total Orders"
          value="384"
          trend={{ value: 8.2, isPositive: true }}
          description="from last month"
          icon={<ShoppingCart className="h-4 w-4" />}
        />
        <StatsCard
          title="Total Products"
          value="156"
          icon={<Package className="h-4 w-4" />}
        />
        <StatsCard
          title="Active Customers"
          value={userStats?.active_users || "1,180"}
          trend={{ value: 5.3, isPositive: true }}
          description="from last month"
          icon={<Users className="h-4 w-4" />}
        />
      </div>

      {/* User Statistics (Admin Only) */}
      {isAdmin() && userStats && (
        <>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            <StatsCard
              title="Total Users"
              value={userStats.total_users}
              icon={<Users className="h-4 w-4" />}
            />
            <StatsCard
              title="Verified Users"
              value={userStats.verified_users}
              trend={{ value: userStats.verification_rate, isPositive: true }}
              description="verification rate"
              icon={<UserCheck className="h-4 w-4" />}
            />
            <StatsCard
              title="New Users (30d)"
              value={userStats.new_users_last_30_days}
              trend={{ value: 15, isPositive: true }}
              description="vs previous period"
              icon={<TrendingUp className="h-4 w-4" />}
            />
            <StatsCard
              title="Admin Users"
              value={userStats.admin_users}
              icon={<Users className="h-4 w-4" />}
            />
          </div>

          {/* Users by Role */}
          <Card>
            <CardHeader>
              <CardTitle>Users by Role</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid gap-4 sm:grid-cols-3">
                {Object.entries(userStats.users_by_role).map(([role, count]) => (
                  <div key={role} className="flex items-center justify-between rounded-lg border p-4">
                    <span className="font-medium capitalize">{role}</span>
                    <span className="text-2xl font-bold">{count}</span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </>
      )}

      {/* Recent Activity */}
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Recent Orders</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              {mockRecentOrders.map((order) => (
                <div
                  key={order.id}
                  className="flex items-center justify-between rounded-lg border p-4"
                >
                  <div>
                    <p className="font-medium">Order #{order.id}</p>
                    <p className="text-sm text-muted-foreground">
                      {new Date(order.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="font-medium">${order.total_amount.toFixed(2)}</p>
                    <p className="text-sm capitalize text-muted-foreground">
                      {order.status}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Top Products</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              {mockTopProducts.map((product, index) => (
                <div
                  key={product.id}
                  className="flex items-center justify-between rounded-lg border p-4"
                >
                  <div className="flex items-center gap-3">
                    <span className="flex h-8 w-8 items-center justify-center rounded-full bg-primary/10 font-bold text-primary">
                      {index + 1}
                    </span>
                    <div>
                      <p className="font-medium">{product.name}</p>
                      <p className="text-sm text-muted-foreground">
                        {product.category}
                      </p>
                    </div>
                  </div>
                  <p className="font-medium">${product.price.toFixed(2)}</p>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
