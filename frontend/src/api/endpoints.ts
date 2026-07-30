import { api } from './client'
import type {
  Listing,
  Offering,
  Order,
  Payment,
  PersonalSummary,
  TokenPair,
  User,
} from '../types'

export async function register(username: string, password: string): Promise<User> {
  const { data } = await api.post<User>('/auth/register/', { username, password })
  return data
}

export async function login(username: string, password: string): Promise<TokenPair> {
  const { data } = await api.post<TokenPair>('/auth/token/', { username, password })
  return data
}

export async function fetchMe(): Promise<User> {
  const { data } = await api.get<User>('/me/')
  return data
}

export async function fetchPersonalSummary(): Promise<PersonalSummary> {
  const { data } = await api.get<PersonalSummary>('/personal/summary/')
  return data
}

export async function fetchOfferings(): Promise<Offering[]> {
  const { data } = await api.get<Offering[] | { results: Offering[] }>('/offerings/')
  return Array.isArray(data) ? data : data.results
}

export async function fetchGamesForHall(serviceType: string = 'account_rental') {
  const { data } = await api.get<import('../types').Game[] | { results: import('../types').Game[] }>(
    '/games/',
    { params: { service_type: serviceType } },
  )
  return Array.isArray(data) ? data : data.results
}

export async function fetchPublishSchema(gameId: number, serviceType: string = 'account_rental') {
  const { data } = await api.get<{
    game_id: number
    service_type: string
    fields: Array<Record<string, unknown>>
  }>('/publish-schema/', { params: { game_id: gameId, service_type: serviceType } })
  return data
}

export async function fetchListings(): Promise<Listing[]> {
  const { data } = await api.get<Listing[] | { results: Listing[] }>('/listings/')
  return Array.isArray(data) ? data : data.results
}

export async function fetchListing(id: number): Promise<Listing> {
  const { data } = await api.get<Listing>(`/listings/${id}/`)
  return data
}

export async function fetchMyListings(): Promise<Listing[]> {
  const { data } = await api.get<Listing[] | { results: Listing[] }>('/listings/mine/')
  return Array.isArray(data) ? data : data.results
}

export async function createListing(body: {
  game_id: number
  service_type?: string
  title: string
  description: string
  rent: string
  deposit: string
  rental_days: number
  attributes?: Record<string, unknown>
}): Promise<Listing> {
  const { data } = await api.post<Listing>('/listings/', body)
  return data
}

export async function placeOrder(listingId: number): Promise<Order> {
  const { data } = await api.post<Order>('/orders/', { listing_id: listingId })
  return data
}

export async function fetchOrder(id: number): Promise<Order> {
  const { data } = await api.get<Order>(`/orders/${id}/`)
  return data
}

export async function fetchMyOrders(role?: 'buyer' | 'seller'): Promise<Order[]> {
  const { data } = await api.get<Order[] | { results: Order[] }>('/orders/mine/', {
    params: role ? { role } : undefined,
  })
  return Array.isArray(data) ? data : data.results
}

export async function cancelOrder(id: number): Promise<Order> {
  const { data } = await api.post<Order>(`/orders/${id}/cancel/`)
  return data
}

export async function acknowledgeOrder(id: number): Promise<Order> {
  const { data } = await api.post<Order>(`/orders/${id}/acknowledge/`)
  return data
}

export async function confirmLogin(id: number): Promise<Order> {
  const { data } = await api.post<Order>(`/orders/${id}/confirm-login/`)
  return data
}

export async function reportAssetMismatch(id: number): Promise<Order> {
  const { data } = await api.post<Order>(`/orders/${id}/report-asset-mismatch/`)
  return data
}

export async function uploadLoginQr(id: number, file: File): Promise<{ id: number; image_url: string }> {
  const form = new FormData()
  form.append('image', file)
  const { data } = await api.post<{ id: number; image_url: string }>(
    `/orders/${id}/login-qr/`,
    form,
    { headers: { 'Content-Type': 'multipart/form-data' } },
  )
  return data
}

export async function createPayment(orderId: number): Promise<Payment> {
  const { data } = await api.post<Payment>(`/orders/${orderId}/payments/`)
  return data
}

export async function fakePaymentWebhook(paymentId: number): Promise<Payment> {
  const secret = import.meta.env.VITE_FAKE_PAYMENT_WEBHOOK_SECRET ?? ''
  const headers: Record<string, string> = {}
  if (secret) headers['X-Fake-Payment-Secret'] = secret
  const { data } = await api.post<Payment>(
    '/payments/fake/webhook/',
    { payment_id: paymentId },
    { headers },
  )
  return data
}
