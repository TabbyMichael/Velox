import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import DataTable from "@/components/admin/DataTable";

interface TestItem {
  id: number;
  name: string;
  category: string;
  price: number;
}

const mockData: TestItem[] = [
  { id: 1, name: "Product A", category: "Category 1", price: 10 },
  { id: 2, name: "Product B", category: "Category 2", price: 20 },
  { id: 3, name: "Product C", category: "Category 1", price: 30 },
];

const columns = [
  {
    key: "name",
    header: "Name",
    cell: (item: TestItem) => item.name,
  },
  {
    key: "category",
    header: "Category",
    cell: (item: TestItem) => item.category,
  },
  {
    key: "price",
    header: "Price",
    cell: (item: TestItem) => `$${item.price}`,
  },
];

describe("DataTable", () => {
  it("renders table headers correctly", () => {
    render(
      <DataTable
        data={mockData}
        columns={columns}
        keyExtractor={(item) => item.id}
      />
    );

    expect(screen.getByText("Name")).toBeInTheDocument();
    expect(screen.getByText("Category")).toBeInTheDocument();
    expect(screen.getByText("Price")).toBeInTheDocument();
  });

  it("renders all data rows", () => {
    render(
      <DataTable
        data={mockData}
        columns={columns}
        keyExtractor={(item) => item.id}
      />
    );

    expect(screen.getByText("Product A")).toBeInTheDocument();
    expect(screen.getByText("Product B")).toBeInTheDocument();
    expect(screen.getByText("Product C")).toBeInTheDocument();
  });

  it("renders empty message when no data", () => {
    render(
      <DataTable
        data={[]}
        columns={columns}
        keyExtractor={(item) => item.id}
        emptyMessage="No products found"
      />
    );

    expect(screen.getByText("No products found")).toBeInTheDocument();
  });

  it("renders loading state", () => {
    render(
      <DataTable
        data={[]}
        columns={columns}
        keyExtractor={(item) => item.id}
        isLoading
      />
    );

    expect(screen.getByText("Loading...")).toBeInTheDocument();
  });

  it("filters data based on search query", () => {
    render(
      <DataTable
        data={mockData}
        columns={columns}
        keyExtractor={(item) => item.id}
        searchable
        searchFields={["name", "category"]}
      />
    );

    const searchInput = screen.getByPlaceholderText("Search...");
    fireEvent.change(searchInput, { target: { value: "Product A" } });

    expect(screen.getByText("Product A")).toBeInTheDocument();
    expect(screen.queryByText("Product B")).not.toBeInTheDocument();
    expect(screen.queryByText("Product C")).not.toBeInTheDocument();
  });

  it("renders actions menu button", () => {
    const mockAction = vi.fn();
    const actions = [
      {
        label: "Edit",
        onClick: mockAction,
      },
    ];

    render(
      <DataTable
        data={mockData}
        columns={columns}
        keyExtractor={(item) => item.id}
        actions={actions}
      />
    );

    // Check that action menu buttons are rendered
    const menuButtons = screen.getAllByRole("button", { name: /Open menu/i });
    expect(menuButtons.length).toBeGreaterThan(0);
  });

  it("paginates data correctly", () => {
    const onPageChange = vi.fn();
    const paginatedData = Array.from({ length: 25 }, (_, i) => ({
      id: i + 1,
      name: `Product ${i + 1}`,
      category: "Category",
      price: 10,
    }));

    render(
      <DataTable
        data={paginatedData}
        columns={columns}
        keyExtractor={(item) => item.id}
        pagination={{
          page: 1,
          perPage: 10,
          total: 25,
          onPageChange,
        }}
      />
    );

    expect(screen.getByText("Showing 1 to 10 of 25 entries")).toBeInTheDocument();
    expect(screen.getByText("Page 1 of 3")).toBeInTheDocument();

    // Navigate to next page (second button is next)
    const buttons = screen.getAllByRole("button");
    const nextButton = buttons[buttons.length - 1];
    fireEvent.click(nextButton);

    expect(onPageChange).toHaveBeenCalledWith(2);
  });

  it("disables next button on last page", () => {
    const onPageChange = vi.fn();
    const paginatedData = Array.from({ length: 25 }, (_, i) => ({
      id: i + 1,
      name: `Product ${i + 1}`,
      category: "Category",
      price: 10,
    }));

    render(
      <DataTable
        data={paginatedData}
        columns={columns}
        keyExtractor={(item) => item.id}
        pagination={{
          page: 3,
          perPage: 10,
          total: 25,
          onPageChange,
        }}
      />
    );

    // Find all buttons and check the last one (next button) is disabled
    const buttons = screen.getAllByRole("button");
    const nextButton = buttons[buttons.length - 1];
    expect(nextButton).toBeDisabled();
  });

  it("sorts data when header is clicked", () => {
    const sortableColumns = [
      { ...columns[0], sortable: true },
      columns[1],
      columns[2],
    ];

    render(
      <DataTable
        data={mockData}
        columns={sortableColumns}
        keyExtractor={(item) => item.id}
      />
    );

    const nameHeader = screen.getByText("Name");
    fireEvent.click(nameHeader);

    // Should show sort indicator
    expect(nameHeader).toHaveTextContent("Name↑");

    fireEvent.click(nameHeader);
    expect(nameHeader).toHaveTextContent("Name↓");
  });
});
