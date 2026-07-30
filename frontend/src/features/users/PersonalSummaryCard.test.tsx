import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { PersonalSummaryCard } from './PersonalSummaryCard';

describe('PersonalSummaryCard Component', () => {
  it('renders summary statistics correctly', () => {
    const mockSummary = {
      active_listings_count: 5,
      open_orders_as_buyer: 2,
      open_orders_as_seller: 1,
      balance: '350.50',
    };

    render(<PersonalSummaryCard summary={mockSummary} />);

    expect(screen.getByText(/350.50/i)).toBeInTheDocument();
    expect(screen.getByText('5')).toBeInTheDocument();
    expect(screen.getByText('2')).toBeInTheDocument();
    expect(screen.getByText('1')).toBeInTheDocument();
  });
});
