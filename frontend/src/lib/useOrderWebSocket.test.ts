import { describe, it, expect, vi, beforeEach } from 'vitest';
import { renderHook } from '@testing-library/react';
import { useOrderWebSocket } from './useOrderWebSocket';

describe('useOrderWebSocket hook', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('initializes disconnected state when orderId is provided', () => {
    const onStatusUpdate = vi.fn();
    const { result } = renderHook(() =>
      useOrderWebSocket({ orderId: 101, onStatusUpdate })
    );

    expect(result.current.isConnected).toBe(false);
  });
});
