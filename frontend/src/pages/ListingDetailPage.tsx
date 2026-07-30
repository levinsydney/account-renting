import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { apiErrorMessage } from '../api/client'
import { fetchListing, placeOrder } from '../api/endpoints'
import { useAuth } from '../auth/AuthContext'

export function ListingDetailPage() {
  const { id } = useParams()
  const listingId = Number(id)
  const { user } = useAuth()
  const navigate = useNavigate()

  const q = useQuery({
    queryKey: ['listing', listingId],
    queryFn: () => fetchListing(listingId),
    enabled: Number.isFinite(listingId),
  })

  const rent = useMutation({
    mutationFn: () => placeOrder(listingId),
    onSuccess: (order) => navigate(`/orders/${order.id}`),
  })

  if (q.isLoading) return <p className="text-slate-600">Loading…</p>
  if (q.isError) return <p className="text-rose-600">{apiErrorMessage(q.error)}</p>
  const listing = q.data!
  const isOwn = user && listing.seller === user.id

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
        {listing.offering?.game?.name} · {listing.offering?.service_type?.name}
      </p>
      <h1 className="mt-1 text-2xl font-semibold">{listing.title}</h1>
      <p className="mt-2 text-sm text-slate-500">Status: {listing.status}</p>
      <p className="mt-4 whitespace-pre-wrap text-slate-700">{listing.description || 'No description.'}</p>
      <dl className="mt-6 grid grid-cols-3 gap-4 text-sm">
        <div>
          <dt className="text-slate-500">Rent</dt>
          <dd className="text-lg font-semibold">¥{listing.rent}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Deposit</dt>
          <dd className="text-lg font-semibold">¥{listing.deposit}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Days</dt>
          <dd className="text-lg font-semibold">{listing.rental_days}</dd>
        </div>
      </dl>
      <p className="mt-4 text-xs text-slate-500">
        Pay total at order = rent + handling fee + deposit (rates set on offering; not shown here).
      </p>
      <div className="mt-6 flex flex-wrap items-center gap-3">
        {!user && (
          <Link to="/login" className="rounded-md bg-sky-600 px-4 py-2 text-sm font-medium text-white">
            Log in to rent
          </Link>
        )}
        {user && listing.status === 'active' && !isOwn && (
          <button
            type="button"
            disabled={rent.isPending}
            onClick={() => rent.mutate()}
            className="rounded-md bg-sky-600 px-4 py-2 text-sm font-medium text-white hover:bg-sky-700 disabled:opacity-60"
          >
            {rent.isPending ? 'Placing…' : 'Rent now'}
          </button>
        )}
        {isOwn && <p className="text-sm text-amber-700">This is your listing.</p>}
        {listing.status !== 'active' && (
          <p className="text-sm text-slate-600">Not orderable (status: {listing.status}).</p>
        )}
        {rent.isError && <p className="w-full text-sm text-rose-600">{apiErrorMessage(rent.error)}</p>}
      </div>
    </div>
  )
}
