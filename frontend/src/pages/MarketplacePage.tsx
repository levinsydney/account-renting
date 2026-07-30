import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchListings } from '../api/endpoints'
import { apiErrorMessage } from '../api/client'

export function MarketplacePage() {
  const q = useQuery({ queryKey: ['listings'], queryFn: fetchListings })

  if (q.isLoading) return <p className="text-slate-600">Loading listings…</p>
  if (q.isError) return <p className="text-rose-600">{apiErrorMessage(q.error)}</p>

  const listings = q.data ?? []

  return (
    <div>
      <div className="mb-6 flex items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Marketplace</h1>
          <p className="text-sm text-slate-600">Active account-rental listings</p>
        </div>
      </div>
      {listings.length === 0 ? (
        <p className="rounded-lg border border-dashed border-slate-300 bg-white p-8 text-center text-slate-600">
          No active listings. Create one (then approve in Django Admin).
        </p>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2">
          {listings.map((l) => (
            <li key={l.id}>
              <Link
                to={`/listings/${l.id}`}
                className="block rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-sky-300 hover:shadow"
              >
                <div className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">
                  {l.offering?.game?.name ?? 'Game'} · {l.offering?.service_type?.name ?? 'service'}
                </div>
                <h2 className="text-lg font-semibold text-slate-900">{l.title}</h2>
                <p className="mt-2 line-clamp-2 text-sm text-slate-600">{l.description || '—'}</p>
                <div className="mt-3 flex flex-wrap gap-3 text-sm">
                  <span>
                    Rent <strong>¥{l.rent}</strong>
                  </span>
                  <span>
                    Deposit <strong>¥{l.deposit}</strong>
                  </span>
                  <span>
                    <strong>{l.rental_days}</strong> day(s)
                  </span>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
