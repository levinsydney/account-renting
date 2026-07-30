export type OrderStatus =
  | 'pending'
  | 'paid'
  | 'login_pushed'
  | 'asset_verification'
  | 'active_rental'
  | 'completed'
  | 'cancelled'
  | 'refunded'

export type ListingStatus =
  | 'pending_review'
  | 'active'
  | 'rented'
  | 'rejected'
  | 'archived'

export interface User {
  id: number
  username: string
  is_staff: boolean
  date_joined: string
}

export interface Game {
  id: number
  slug: string
  name: string
  is_active: boolean
}

export interface ServiceType {
  id: number
  code: string
  name: string
  is_active: boolean
}

export interface Offering {
  id: number
  game: Game
  service_type: ServiceType
  is_active: boolean
  notes: string
}

export interface Listing {
  id: number
  seller: number
  offering: Offering
  game?: { id: number; slug: string; name: string }
  service_type?: { id: number; code: string; name: string }
  title: string
  description: string
  rent: string
  deposit: string
  rental_days: number
  attributes?: Record<string, unknown>
  status: ListingStatus
  created_at: string
  updated_at: string
}

export interface Order {
  id: number
  listing: number
  buyer: number
  seller: number
  rent: string
  deposit: string
  handling_fee_amount: string
  pay_total: string
  rental_days: number
  status: OrderStatus
  paid_at: string | null
  ends_at: string | null
  seller_acked_at: string | null
  buyer_confirmed_at: string | null
  seller_confirmed_at: string | null
  asset_verification_started_at: string | null
  login_deadline_at: string | null
  login_qr_url: string | null
  force_cancel_reason: string | null
  refunded_at: string | null
  created_at: string
  updated_at: string
}

export interface Payment {
  id: number
  order: number
  provider: string
  amount: string
  currency: string
  status: string
  external_id: string
  client_payload: Record<string, unknown>
  created_at: string
  updated_at: string
  succeeded_at: string | null
}

export interface PersonalSummary {
  active_listings_count: number
  open_orders_as_buyer: number
  open_orders_as_seller: number
  balance: string
}

export interface TokenPair {
  access: string
  refresh: string
}
