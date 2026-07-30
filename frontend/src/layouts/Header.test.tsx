import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { Header } from './Header';

describe('Header Layout Component', () => {
  it('renders brand logo and core navigation links', () => {
    render(
      <BrowserRouter>
        <Header balance="120.00" username="testuser" />
      </BrowserRouter>
    );

    expect(screen.getByText(/AccountRenting/i)).toBeInTheDocument();
    expect(screen.getByText(/Create Listing/i)).toBeInTheDocument();
    expect(screen.getByText(/120.00/i)).toBeInTheDocument();
    expect(screen.getByText(/testuser/i)).toBeInTheDocument();
  });
});
