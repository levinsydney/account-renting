import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { OrderStatusBadge } from './OrderStatusBadge';
import { OrderStatus } from '../../types';

describe('OrderStatusBadge Component', () => {
  it('renders pending status badge text', () => {
    render(<OrderStatusBadge status={OrderStatus.PENDING} />);
    expect(screen.getByText(/Pending Payment/i)).toBeInTheDocument();
  });

  it('renders active rental status badge text', () => {
    render(<OrderStatusBadge status={OrderStatus.ACTIVE_RENTAL} />);
    expect(screen.getByText(/Active Rental/i)).toBeInTheDocument();
  });
});
