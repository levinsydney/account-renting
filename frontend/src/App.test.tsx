import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import App from './App';

describe('App Component', () => {
  it('renders header and main layout shell', () => {
    render(<App />);
    expect(screen.getByText(/AccountRenting/i)).toBeInTheDocument();
    expect(screen.getByText(/Marketplace Catalog/i)).toBeInTheDocument();
  });
});
