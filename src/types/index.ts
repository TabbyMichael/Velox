export interface Product {
  id: number;
  name: string;
  description: string;
  price: number;
  image: string;
  category: string;
  thc?: string;
  cbd?: string;
  strain?: string;
}

export interface CartItem extends Product {
  quantity: number;
}

// Admin & RBAC Types
export interface User {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  phone?: string;
  status: "active" | "suspended" | "deleted";
  role: "admin" | "staff" | "customer";
  age_verified: boolean;
  email_verified: boolean;
  created_at: string;
  updated_at?: string;
  last_login_at?: string;
}

export interface UserStatistics {
  total_users: number;
  active_users: number;
  verified_users: number;
  admin_users: number;
  recent_users: number;
  verification_rate: number;
  users_by_role: Record<string, number>;
  new_users_last_30_days: number;
}

export interface LoginCredentials {
  email: string;
  password: string;
}

export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
}

export type Permission =
  | "*"
  | "users:*"
  | "users:read"
  | "users:write"
  | "users:delete"
  | "products:*"
  | "products:read"
  | "products:write"
  | "products:delete"
  | "orders:*"
  | "orders:read"
  | "orders:write"
  | "orders:delete"
  | "inventory:*"
  | "reports:*"
  | "settings:*"
  | "admin:*";

export interface AdminDashboardStats {
  totalRevenue: number;
  totalOrders: number;
  totalProducts: number;
  totalCustomers: number;
  recentOrders: Order[];
  topProducts: Product[];
}

export interface Order {
  id: number;
  user_id: number;
  status: "pending" | "processing" | "shipped" | "delivered" | "cancelled";
  total_amount: number;
  items: OrderItem[];
  shipping_address: Address;
  created_at: string;
  updated_at?: string;
}

export interface OrderItem {
  id: number;
  product_id: number;
  quantity: number;
  price: number;
  product: Product;
}

export interface Address {
  street: string;
  city: string;
  state: string;
  zip: string;
  country: string;
}

export interface ApiResponse<T> {
  data: T;
  message?: string;
  success: boolean;
}

export interface PaginatedResponse<T> {
  data: T[];
  total: number;
  page: number;
  per_page: number;
  total_pages: number;
}

export interface UserFormData {
  email: string;
  first_name: string;
  last_name: string;
  phone?: string;
  role: "admin" | "staff" | "customer";
  status: "active" | "suspended" | "deleted";
  age_verified: boolean;
}
