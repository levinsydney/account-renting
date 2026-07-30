import { describe, it, expect } from 'vitest';
import { OrderStatus, isOrderOpen, isOrderTerminal } from './index';

describe('Order Status Domain Helpers', () => {
  it('correctly identifies open order statuses', () => {
    expect(isOrderOpen(OrderStatus.PENDING)).toBe(true);
    expect(isOrderOpen(OrderStatus.PAID)).toBe(true);
    expect(isOrderOpen(OrderStatus.LOGIN_PUSHED)).toBe(true);
    expect(isOrderOpen(OrderStatus.ASSET_VERIFICATION)).toBe(true);
    expect(isOrderOpen(OrderStatus.ACTIVE_RENTAL)).toBe(true);
  });

  it('correctly identifies terminal order statuses', () => {
    expect(isOrderTerminal(OrderStatus.COMPLETED)).toBe(true);
    expect(isOrderTerminal(OrderStatus.CANCELLED)).toBe(true);
    expect(isOrderTerminal(OrderStatus.REFUNDED)).toBe(true);

    expect(isOrderTerminal(OrderStatus.PENDING)).toBe(false);
    expect(isOrderTerminal(OrderStatus.ACTIVE_RENTAL)).toBe(false);
  });
});
