import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ListingForm } from './ListingForm';

describe('ListingForm Component', () => {
  it('renders form inputs and validates deposit limits', async () => {
    const onSubmit = vi.fn();
    render(
      <ListingForm
        onSubmit={onSubmit}
        offerings={[
          {
            id: 1,
            game: { id: 1, name: 'Delta Force', slug: 'delta_force' },
            service_type: { id: 1, name: 'Account Rental', code: 'account_rental' },
          },
        ]}
      />
    );

    expect(screen.getByLabelText(/Title/i)).toBeInTheDocument();
    expect(screen.getByLabelText('Rent (¥ / day)')).toBeInTheDocument();
    expect(screen.getByLabelText('Deposit (¥)')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Title/i), { target: { value: 'High Tier Game Account' } });
    fireEvent.change(screen.getByLabelText('Rent (¥ / day)'), { target: { value: '10' } });
    fireEvent.change(screen.getByLabelText('Deposit (¥)'), { target: { value: '100' } }); // Deposit 100 > 5x rent (50)

    fireEvent.click(screen.getByRole('button', { name: /Publish Listing/i }));

    await waitFor(() => {
      expect(screen.getByText(/Deposit must be between 1x and 5x of rent/i)).toBeInTheDocument();
    });

    expect(onSubmit).not.toHaveBeenCalled();
  });
});
