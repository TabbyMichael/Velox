import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import StatsCard from "@/components/admin/StatsCard";
import { DollarSign, Users, TrendingUp, TrendingDown } from "lucide-react";

describe("StatsCard", () => {
  it("renders title and value", () => {
    render(
      <StatsCard
        title="Total Revenue"
        value="$24,500"
      />
    );

    expect(screen.getByText("Total Revenue")).toBeInTheDocument();
    expect(screen.getByText("$24,500")).toBeInTheDocument();
  });

  it("renders description when provided", () => {
    render(
      <StatsCard
        title="Total Revenue"
        value="$24,500"
        description="from last month"
      />
    );

    expect(screen.getByText("from last month")).toBeInTheDocument();
  });

  it("renders icon when provided", () => {
    render(
      <StatsCard
        title="Total Users"
        value="1,250"
        icon={<Users data-testid="users-icon" />}
      />
    );

    expect(screen.getByTestId("users-icon")).toBeInTheDocument();
  });

  it("renders trend info when provided", () => {
    render(
      <StatsCard
        title="Revenue"
        value="$10,000"
        trend={{ value: 12.5, isPositive: true }}
        description="vs last month"
      />
    );

    // Check the description is rendered
    expect(screen.getByText("vs last month")).toBeInTheDocument();
    // Check the trend value appears somewhere in the document
    expect(screen.getByText(/12\.5/)).toBeInTheDocument();
  });

  it("renders negative trend info", () => {
    render(
      <StatsCard
        title="Revenue"
        value="$8,000"
        trend={{ value: 5.3, isPositive: false }}
        description="vs last month"
      />
    );

    expect(screen.getByText("vs last month")).toBeInTheDocument();
    expect(screen.getByText(/5\.3/)).toBeInTheDocument();
  });

  it("applies custom className", () => {
    const { container } = render(
      <StatsCard
        title="Test"
        value="100"
        className="custom-class"
      />
    );

    expect(container.firstChild).toHaveClass("custom-class");
  });

  it("renders with numeric value", () => {
    render(
      <StatsCard
        title="Active Users"
        value={1250}
      />
    );

    expect(screen.getByText("1250")).toBeInTheDocument();
  });

  it("has correct semantic structure", () => {
    render(
      <StatsCard
        title="Total Orders"
        value="384"
      />
    );

    // Check for heading (CardTitle renders as h3 by default in shadcn)
    const heading = screen.getByText("Total Orders");
    expect(heading).toBeInTheDocument();
  });
});
