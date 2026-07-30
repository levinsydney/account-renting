export interface User {
  id: number;
  username: string;
}

export interface PersonalSummary {
  active_listings_count: number;
  open_orders_as_buyer: number;
  open_orders_as_seller: number;
  balance: string;
}

export interface Game {
  id: number;
  name: string;
  slug: string;
}

export interface ServiceType {
  id: number;
  name: string;
  code: string;
}

export interface Offering {
  id: number;
  game: Game;
  service_type: ServiceType;
}

export enum ListingStatus {
  PENDING_REVIEW = 'pending_review',
  ACTIVE = 'active',
  RENTED = 'rented',
  REJECTED = 'rejected',
  ARCHIVED = 'archived',
}

export interface Listing {
  id: number;
  title: string;
  description: string;
  rent: string;
  deposit: string;
  rental_days: number;
  status: ListingStatus;
  offering: number | Offering;
  seller: User;
  created_at: string;
}

export enum OrderStatus {
  PENDING = 'pending',
  PAID = 'paid',
  LOGIN_PUSHED = 'login_pushed',
  ASSET_VERIFICATION = 'asset_verification',
  ACTIVE_RENTAL = 'active_rental',
  COMPLETED = 'completed',
  CANCELLED = 'cancelled',
  REFUNDED = 'refunded',
}

export interface Order {
  id: number;
  listing: Listing;
  buyer: User;
  seller: User;
  rent: string;
  deposit: string;
  handling_fee_amount: string;
  pay_total: string;
  status: OrderStatus;
  paid_at: string | null;
  ends_at: string | null;
  created_at: string;
}

export const OPEN_ORDER_STATUSES: OrderStatus[] = [
  OrderStatus.PENDING,
  OrderStatus.PAID,
  OrderStatus.LOGIN_PUSHED,
  OrderStatus.ASSET_VERIFICATION,
  OrderStatus.ACTIVE_RENTAL,
];

export const TERMINAL_ORDER_STATUSES: OrderStatus[] = [
  OrderStatus.COMPLETED,
  OrderStatus.CANCELLED,
  OrderStatus.REFUNDED,
];

export function isOrderOpen(status: OrderStatus): boolean {
  return OPEN_ORDER_STATUSES.includes(status);
}

export function isOrderTerminal(status: OrderStatus): boolean {
  return TERMINAL_ORDER_STATUSES.includes(status);
}
