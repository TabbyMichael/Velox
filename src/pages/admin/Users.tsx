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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Plus, Pencil, Ban, CheckCircle } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import type { User, UserFormData } from "@/types";

// Mock data - replace with actual API
const mockUsers: User[] = [
  {
    id: 1,
    email: "admin@velox.com",
    first_name: "Admin",
    last_name: "User",
    status: "active",
    role: "admin",
    age_verified: true,
    email_verified: true,
    created_at: "2024-01-01T00:00:00Z",
    last_login_at: "2024-01-15T10:00:00Z",
  },
  {
    id: 2,
    email: "staff@velox.com",
    first_name: "Staff",
    last_name: "Member",
    status: "active",
    role: "staff",
    age_verified: true,
    email_verified: true,
    created_at: "2024-01-05T00:00:00Z",
    last_login_at: "2024-01-14T09:00:00Z",
  },
  {
    id: 3,
    email: "customer@example.com",
    first_name: "John",
    last_name: "Doe",
    status: "active",
    role: "customer",
    age_verified: true,
    email_verified: true,
    created_at: "2024-01-10T00:00:00Z",
  },
];

const ROLE_OPTIONS = [
  { value: "customer", label: "Customer" },
  { value: "staff", label: "Staff" },
  { value: "admin", label: "Admin" },
];

const STATUS_OPTIONS = [
  { value: "active", label: "Active" },
  { value: "suspended", label: "Suspended" },
  { value: "deleted", label: "Deleted" },
];

function UsersContent() {
  const { isAdmin } = useRBAC();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [editingUser, setEditingUser] = useState<User | null>(null);
  const [formData, setFormData] = useState<UserFormData>({
    email: "",
    first_name: "",
    last_name: "",
    phone: "",
    role: "customer",
    status: "active",
    age_verified: false,
  });

  const { data: users = [], isLoading } = useQuery({
    queryKey: ["admin", "users"],
    queryFn: async () => {
      // const response = await fetch("/api/v1/admin/users");
      // return response.json();
      return mockUsers;
    },
  });

  const updateUserMutation = useMutation({
    mutationFn: async ({ userId, data }: { userId: number; data: Partial<User> }) => {
      // const response = await fetch(`/api/v1/admin/users/${userId}/role`, {
      //   method: "PUT",
      //   headers: { "Content-Type": "application/json" },
      //   body: JSON.stringify(data),
      // });
      // return response.json();
      return { ...data, id: userId };
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
      toast({ title: "User updated successfully" });
      setIsDialogOpen(false);
      setEditingUser(null);
    },
  });

  const handleEdit = (user: User) => {
    setEditingUser(user);
    setFormData({
      email: user.email,
      first_name: user.first_name,
      last_name: user.last_name,
      phone: user.phone || "",
      role: user.role,
      status: user.status,
      age_verified: user.age_verified,
    });
    setIsDialogOpen(true);
  };

  const handleSubmit = () => {
    if (editingUser) {
      updateUserMutation.mutate({ userId: editingUser.id, data: formData });
    }
  };

  const getStatusBadge = (status: User["status"]) => {
    const variants: Record<User["status"], "default" | "secondary" | "destructive"> = {
      active: "default",
      suspended: "secondary",
      deleted: "destructive",
    };
    return <Badge variant={variants[status]}>{status}</Badge>;
  };

  const getRoleBadge = (role: User["role"]) => {
    const variants: Record<User["role"], "default" | "secondary" | "outline"> = {
      admin: "default",
      staff: "secondary",
      customer: "outline",
    };
    return <Badge variant={variants[role]}>{role}</Badge>;
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">Users</h1>
          <p className="text-muted-foreground">
            Manage user accounts and permissions
          </p>
        </div>
        {isAdmin() && (
          <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
            <DialogTrigger asChild>
              <Button onClick={() => {
                setEditingUser(null);
                setFormData({
                  email: "",
                  first_name: "",
                  last_name: "",
                  phone: "",
                  role: "customer",
                  status: "active",
                  age_verified: false,
                });
              }}>
                <Plus className="mr-2 h-4 w-4" />
                Add User
              </Button>
            </DialogTrigger>
            <DialogContent className="sm:max-w-[425px]">
              <DialogHeader>
                <DialogTitle>{editingUser ? "Edit User" : "Add User"}</DialogTitle>
                <DialogDescription>
                  {editingUser
                    ? "Update user details and permissions."
                    : "Create a new user account."}
                </DialogDescription>
              </DialogHeader>
              <div className="grid gap-4 py-4">
                <div className="grid gap-2">
                  <Label htmlFor="email">Email</Label>
                  <Input
                    id="email"
                    type="email"
                    value={formData.email}
                    onChange={(e) =>
                      setFormData({ ...formData, email: e.target.value })
                    }
                  />
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div className="grid gap-2">
                    <Label htmlFor="firstName">First Name</Label>
                    <Input
                      id="firstName"
                      value={formData.first_name}
                      onChange={(e) =>
                        setFormData({ ...formData, first_name: e.target.value })
                      }
                    />
                  </div>
                  <div className="grid gap-2">
                    <Label htmlFor="lastName">Last Name</Label>
                    <Input
                      id="lastName"
                      value={formData.last_name}
                      onChange={(e) =>
                        setFormData({ ...formData, last_name: e.target.value })
                      }
                    />
                  </div>
                </div>
                <div className="grid gap-2">
                  <Label htmlFor="role">Role</Label>
                  <Select
                    value={formData.role}
                    onValueChange={(value: User["role"]) =>
                      setFormData({ ...formData, role: value })
                    }
                  >
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {ROLE_OPTIONS.map((option) => (
                        <SelectItem key={option.value} value={option.value}>
                          {option.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="grid gap-2">
                  <Label htmlFor="status">Status</Label>
                  <Select
                    value={formData.status}
                    onValueChange={(value: User["status"]) =>
                      setFormData({ ...formData, status: value })
                    }
                  >
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {STATUS_OPTIONS.map((option) => (
                        <SelectItem key={option.value} value={option.value}>
                          {option.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <DialogFooter>
                <Button type="submit" onClick={handleSubmit}>
                  {editingUser ? "Save Changes" : "Create User"}
                </Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        )}
      </div>

      <DataTable
        data={users}
        keyExtractor={(user) => user.id}
        isLoading={isLoading}
        searchable
        searchFields={["email", "first_name", "last_name"]}
        columns={[
          {
            key: "name",
            header: "Name",
            cell: (user) => (
              <div>
                <p className="font-medium">
                  {user.first_name} {user.last_name}
                </p>
                <p className="text-sm text-muted-foreground">{user.email}</p>
              </div>
            ),
          },
          {
            key: "role",
            header: "Role",
            cell: (user) => getRoleBadge(user.role),
          },
          {
            key: "status",
            header: "Status",
            cell: (user) => getStatusBadge(user.status),
          },
          {
            key: "age_verified",
            header: "Verified",
            cell: (user) =>
              user.age_verified ? (
                <CheckCircle className="h-4 w-4 text-green-600" />
              ) : (
                <Ban className="h-4 w-4 text-red-600" />
              ),
          },
          {
            key: "created_at",
            header: "Joined",
            cell: (user) =>
              new Date(user.created_at).toLocaleDateString(),
          },
        ]}
        actions={
          isAdmin()
            ? [
                {
                  label: "Edit",
                  onClick: handleEdit,
                  icon: <Pencil className="h-4 w-4" />,
                },
              ]
            : []
        }
      />
    </div>
  );
}

export default function Users() {
  return (
    <ProtectedRoute requiredPermission="users:read">
      <UsersContent />
    </ProtectedRoute>
  );
}
