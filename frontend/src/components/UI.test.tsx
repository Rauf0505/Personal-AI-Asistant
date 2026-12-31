import { describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { EmptyState, ErrorBanner, Modal, StatusBadge } from "./UI";

describe("Kanso UI primitives", () => {
  it("renders status badges with readable labels", () => {
    render(<StatusBadge status="in_progress" />);
    expect(screen.getByText("in progress")).toBeInTheDocument();
  });

  it("shows an error banner only when an error is present", () => {
    const { rerender, container } = render(<ErrorBanner error="Approval required" />);
    expect(screen.getByText("Approval required")).toBeInTheDocument();
    rerender(<ErrorBanner error={null} />);
    expect(container.firstChild).toBeNull();
  });

  it("renders empty states with an optional action", () => {
    const action = vi.fn();
    render(<EmptyState title="No tasks" description="Create one" action={<button onClick={action}>Create</button>} />);
    expect(screen.getByText("No tasks")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Create"));
    expect(action).toHaveBeenCalledTimes(1);
  });

  it("opens and closes modal via close button", () => {
    const onClose = vi.fn();
    render(<Modal open onClose={onClose} title="Edit approval"><p>Payload</p></Modal>);
    expect(screen.getByText("Payload")).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText("Close"));
    expect(onClose).toHaveBeenCalled();
  });
});
