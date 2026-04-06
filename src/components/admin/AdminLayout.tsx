import { Outlet, NavLink, Navigate } from "react-router-dom";
import { useRBAC } from "@/hooks/useAuth";
import { useIsMobile } from "@/hooks/use-mobile";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import { useState } from "react";
import {
  LayoutDashboard,
  Users,
  Package,
  ShoppingCart,
  Settings,
  Menu,
  BarChart3,
  LogOut,
  Shield,
} from "lucide-react";

interface NavItem {
  to: string;
  icon: React.ReactNode;
  label: string;
  requiredPermission?: Parameters<ReturnType<typeof useRBAC>["can"]>[0];
}

const navItems: NavItem[] = [
  { to: "/admin", icon: <LayoutDashboard className="h-5 w-5" />, label: "Dashboard" },
  { to: "/admin/users", icon: <Users className="h-5 w-5" />, label: "Users", requiredPermission: "users:read" },
  { to: "/admin/products", icon: <Package className="h-5 w-5" />, label: "Products", requiredPermission: "products:read" },
  { to: "/admin/orders", icon: <ShoppingCart className="h-5 w-5" />, label: "Orders", requiredPermission: "orders:read" },
  { to: "/admin/analytics", icon: <BarChart3 className="h-5 w-5" />, label: "Analytics", requiredPermission: "reports:*" },
  { to: "/admin/settings", icon: <Settings className="h-5 w-5" />, label: "Settings", requiredPermission: "settings:*" },
];

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const { can, isAdmin } = useRBAC();
  
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center border-b px-6">
        <Shield className="mr-2 h-6 w-6 text-primary" />
        <span className="text-lg font-semibold">Velox Admin</span>
      </div>
      
      <ScrollArea className="flex-1 px-3 py-4">
        <nav className="flex flex-col gap-1">
          {navItems.map((item) => {
            // Check if user has required permission
            if (item.requiredPermission && !can(item.requiredPermission) && !isAdmin()) {
              return null;
            }
            
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/admin"}
                onClick={onNavigate}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                    isActive
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:bg-accent hover:text-accent-foreground"
                  )
                }
              >
                {item.icon}
                {item.label}
              </NavLink>
            );
          })}
        </nav>
      </ScrollArea>
      
      <div className="border-t p-4">
        <NavLink
          to="/"
          className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
        >
          <LogOut className="h-5 w-5" />
          Exit Admin
        </NavLink>
      </div>
    </div>
  );
}

export default function AdminLayout() {
  const { isStaffOrAdmin, user } = useRBAC();
  const isMobile = useIsMobile();
  const [isOpen, setIsOpen] = useState(false);

  // Redirect non-admin users
  if (!isStaffOrAdmin()) {
    return <Navigate to="/" replace />;
  }

  return (
    <div className="flex min-h-screen bg-background">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 border-r bg-card lg:block">
        <SidebarContent />
      </aside>

      {/* Mobile Sidebar */}
      <Sheet open={isOpen} onOpenChange={setIsOpen}>
        <SheetTrigger asChild className="lg:hidden">
          <Button
            variant="outline"
            size="icon"
            className="fixed left-4 top-4 z-40"
          >
            <Menu className="h-5 w-5" />
            <span className="sr-only">Toggle menu</span>
          </Button>
        </SheetTrigger>
        <SheetContent side="left" className="w-64 p-0">
          <SidebarContent onNavigate={() => setIsOpen(false)} />
        </SheetContent>
      </Sheet>

      {/* Main Content */}
      <main className="flex-1 overflow-auto">
        {/* Header */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b bg-background px-4 lg:px-8">
          <div className="flex items-center gap-4 lg:hidden">
            <span className="text-lg font-semibold">Velox Admin</span>
          </div>
          <div className="hidden items-center gap-4 lg:flex">
            <h1 className="text-lg font-semibold">
              Welcome, {user?.first_name || user?.email}
            </h1>
          </div>
          <div className="flex items-center gap-4">
            <span className="text-sm text-muted-foreground">
              Role: <span className="font-medium capitalize">{user?.role}</span>
            </span>
          </div>
        </header>

        {/* Page Content */}
        <div className="p-4 lg:p-8">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
