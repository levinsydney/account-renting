import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { ListingCard } from './ListingCard';
import { ListingStatus } from '../../types';

describe('ListingCard Component', () => {
  const mockListing = {
    id: 1,
    title: 'Delta Force High Tier Account',
    description: 'Full weapons skin unlocked',
    rent: '50.00',
    deposit: '100.00',
    rental_days: 3,
    status: ListingStatus.ACTIVE,
    offering: 1,
    seller: { id: 2, username: 'pro_seller' },
    created_at: '2026-07-30T00:00:00Z',
  };

  it('renders listing title, rent, deposit and seller info', () => {
    render(
      <BrowserRouter>
        <ListingCard listing={mockListing} />
      </BrowserRouter>
    );

    expect(screen.getByText(/Delta Force High Tier Account/i)).toBeInTheDocument();
    expect(screen.getByText(/50.00/i)).toBeInTheDocument();
    expect(screen.getByText(/100.00/i)).toBeInTheDocument();
    expect(screen.getByText(/pro_seller/i)).toBeInTheDocument();
    expect(screen.getByText(/3 Days/i)).toBeInTheDocument();
  });
});
