import { useState, type FormEvent } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { apiErrorMessage } from '../api/client'
import { createListing, fetchGamesForHall } from '../api/endpoints'
import { useAuth } from '../auth/AuthContext'

export function CreateListingPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const gamesQ = useQuery({
    queryKey: ['games', 'account_rental'],
    queryFn: () => fetchGamesForHall('account_rental'),
  })

  const [gameId, setGameId] = useState('')
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [rent, setRent] = useState('30.00')
  const [deposit, setDeposit] = useState('60.00')
  const [rentalDays, setRentalDays] = useState(1)

  const create = useMutation({
    mutationFn: createListing,
    onSuccess: (listing) => navigate(`/listings/${listing.id}`),
  })

  if (!user) {
    return <p className="text-slate-600">Log in to create a listing.</p>
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    create.mutate({
      game_id: Number(gameId),
      service_type: 'account_rental',
      title,
      description,
      rent,
      deposit,
      rental_days: rentalDays,
      attributes: {},
    })
  }

  return (
    <div className="mx-auto max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h1 className="mb-2 text-xl font-semibold">Create listing</h1>
      <p className="mb-4 text-sm text-slate-600">
        Submits as <code className="rounded bg-slate-100 px-1">pending_review</code>. A Manager must
        approve it in Django Admin before buyers can order.
      </p>
      <form onSubmit={onSubmit} className="space-y-3">
        <label className="block text-sm">
          <span className="text-slate-600">Game (account rental hall)</span>
          <select
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2"
            value={gameId}
            onChange={(e) => setGameId(e.target.value)}
            required
          >
            <option value="">Select…</option>
            {(gamesQ.data ?? []).map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm">
          <span className="text-slate-600">Title</span>
          <input
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
          />
        </label>
        <label className="block text-sm">
          <span className="text-slate-600">Description</span>
          <textarea
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2"
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </label>
        <div className="grid grid-cols-3 gap-3">
          <label className="block text-sm">
            <span className="text-slate-600">Rent ¥</span>
            <input
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2"
              value={rent}
              onChange={(e) => setRent(e.target.value)}
              required
            />
          </label>
          <label className="block text-sm">
            <span className="text-slate-600">Deposit ¥</span>
            <input
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2"
              value={deposit}
              onChange={(e) => setDeposit(e.target.value)}
              required
            />
          </label>
          <label className="block text-sm">
            <span className="text-slate-600">Days</span>
            <input
              type="number"
              min={1}
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2"
              value={rentalDays}
              onChange={(e) => setRentalDays(Number(e.target.value))}
              required
            />
          </label>
        </div>
        <p className="text-xs text-slate-500">Deposit must be between 1× and 5× rent.</p>
        {create.isError && (
          <p className="text-sm text-rose-600">{apiErrorMessage(create.error)}</p>
        )}
        <button
          type="submit"
          disabled={create.isPending}
          className="w-full rounded-md bg-sky-600 py-2 font-medium text-white hover:bg-sky-700 disabled:opacity-60"
        >
          {create.isPending ? 'Submitting…' : 'Submit for review'}
        </button>
      </form>
    </div>
  )
}
