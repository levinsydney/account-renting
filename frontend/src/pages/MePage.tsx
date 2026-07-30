import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { apiErrorMessage } from '../api/client'
import { fetchMyListings, fetchMyOrders, fetchPersonalSummary } from '../api/endpoints'
import { useAuth } from '../auth/AuthContext'
import { OrderStatusBadge } from '../components/OrderStatusBadge'

export function MePage() {
  const { user } = useAuth()
  const summaryQ = useQuery({
    queryKey: ['personal-summary'],
    queryFn: fetchPersonalSummary,
    enabled: !!user,
  })
  const listingsQ = useQuery({
    queryKey: ['my-listings'],
    queryFn: fetchMyListings,
    enabled: !!user,
  })
  const buyerOrdersQ = useQuery({
    queryKey: ['my-orders', 'buyer'],
    queryFn: () => fetchMyOrders('buyer'),
    enabled: !!user,
  })
  const sellerOrdersQ = useQuery({
    queryKey: ['my-orders', 'seller'],
    queryFn: () => fetchMyOrders('seller'),
    enabled: !!user,
  })

  if (!user) return <p className="text-slate-600">Log in to view 我的.</p>

  const s = summaryQ.data

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">我的 · {user.username}</h1>
        {summaryQ.isError && (
          <p className="text-sm text-rose-600">{apiErrorMessage(summaryQ.error)}</p>
        )}
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            ['Active listings', s?.active_listings_count ?? '—'],
            ['Open as buyer', s?.open_orders_as_buyer ?? '—'],
            ['Open as seller', s?.open_orders_as_seller ?? '—'],
            ['Wallet ¥', s?.balance ?? '—'],
          ].map(([label, value]) => (
            <div
              key={label as string}
              className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
            >
              <div className="text-xs text-slate-500">{label}</div>
              <div className="mt-1 text-xl font-semibold">{value}</div>
            </div>
          ))}
        </div>
      </div>

      <section>
        <h2 className="mb-3 text-lg font-semibold">My listings</h2>
        <ul className="space-y-2">
          {(listingsQ.data ?? []).map((l) => (
            <li key={l.id}>
              <Link
                to={`/listings/${l.id}`}
                className="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm hover:border-sky-300"
              >
                <span className="font-medium">{l.title}</span>
                <span className="text-slate-500">{l.status}</span>
              </Link>
            </li>
          ))}
          {(listingsQ.data ?? []).length === 0 && (
            <p className="text-sm text-slate-500">No listings yet.</p>
          )}
        </ul>
      </section>

      <section>
        <h2 className="mb-3 text-lg font-semibold">Orders as buyer</h2>
        <OrderList orders={buyerOrdersQ.data ?? []} />
      </section>

      <section>
        <h2 className="mb-3 text-lg font-semibold">Orders as seller</h2>
        <OrderList orders={sellerOrdersQ.data ?? []} />
      </section>
    </div>
  )
}

function OrderList({ orders }: { orders: import('../types').Order[] }) {
  if (!orders.length) return <p className="text-sm text-slate-500">None.</p>
  return (
    <ul className="space-y-2">
      {orders.map((o) => (
        <li key={o.id}>
          <Link
            to={`/orders/${o.id}`}
            className="flex items-center justify-between rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm hover:border-sky-300"
          >
            <span>
              Order #{o.id} · listing {o.listing} · ¥{o.pay_total}
            </span>
            <OrderStatusBadge status={o.status} />
          </Link>
        </li>
      ))}
    </ul>
  )
}
