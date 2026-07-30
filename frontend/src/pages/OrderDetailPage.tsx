import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { apiErrorMessage } from '../api/client'
import {
  acknowledgeOrder,
  cancelOrder,
  confirmLogin,
  createPayment,
  fakePaymentWebhook,
  fetchOrder,
  reportAssetMismatch,
  uploadLoginQr,
} from '../api/endpoints'
import { useAuth } from '../auth/AuthContext'
import { OrderStatusBadge } from '../components/OrderStatusBadge'

const FAKE_PAY = import.meta.env.VITE_ENABLE_FAKE_PAY !== 'false'

export function OrderDetailPage() {
  const { id } = useParams()
  const orderId = Number(id)
  const { user } = useAuth()
  const qc = useQueryClient()
  const fileRef = useRef<HTMLInputElement>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  const q = useQuery({
    queryKey: ['order', orderId],
    queryFn: () => fetchOrder(orderId),
    enabled: Number.isFinite(orderId) && !!user,
    refetchInterval: 8000,
  })

  function invalidate() {
    void qc.invalidateQueries({ queryKey: ['order', orderId] })
    void qc.invalidateQueries({ queryKey: ['personal-summary'] })
    void qc.invalidateQueries({ queryKey: ['my-orders'] })
  }

  const run = useMutation({
    mutationFn: async (fn: () => Promise<unknown>) => fn(),
    onSuccess: () => {
      setErr(null)
      invalidate()
    },
    onError: (e) => setErr(apiErrorMessage(e)),
  })

  if (!user) return <p className="text-slate-600">Log in to view this order.</p>
  if (q.isLoading) return <p className="text-slate-600">Loading order…</p>
  if (q.isError) return <p className="text-rose-600">{apiErrorMessage(q.error)}</p>

  const order = q.data!
  const isBuyer = order.buyer === user.id
  const isSeller = order.seller === user.id
  const busy = run.isPending

  async function payAndSimulate() {
    setMsg(null)
    setErr(null)
    const payment = await createPayment(orderId)
    setMsg(`Payment #${payment.id} created (${payment.provider}, ¥${payment.amount}).`)
    if (FAKE_PAY && payment.provider === 'fake') {
      await fakePaymentWebhook(payment.id)
      setMsg(`Payment #${payment.id} simulated succeeded (Fake webhook).`)
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-semibold">Order #{order.id}</h1>
          <OrderStatusBadge status={order.status} />
        </div>
        <p className="mt-1 text-sm text-slate-500">
          Role: {isBuyer ? 'Buyer' : isSeller ? 'Seller' : 'Participant'} · Listing #{order.listing} ·
          Polls every 8s
        </p>

        <dl className="mt-4 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
          <Money label="Rent" value={order.rent} />
          <Money label="Handling fee" value={order.handling_fee_amount} />
          <Money label="Deposit" value={order.deposit} />
          <Money label="Pay total" value={order.pay_total} highlight />
        </dl>

        <div className="mt-4 grid gap-1 text-xs text-slate-500 sm:grid-cols-2">
          <span>paid_at: {fmt(order.paid_at)}</span>
          <span>ends_at: {fmt(order.ends_at)}</span>
          <span>login_deadline_at: {fmt(order.login_deadline_at)}</span>
          <span>seller_acked_at: {fmt(order.seller_acked_at)}</span>
          <span>buyer_confirmed_at: {fmt(order.buyer_confirmed_at)}</span>
          <span>seller_confirmed_at: {fmt(order.seller_confirmed_at)}</span>
          {order.force_cancel_reason && (
            <span className="text-rose-600">force_cancel_reason: {order.force_cancel_reason}</span>
          )}
          {order.refunded_at && <span>refunded_at: {fmt(order.refunded_at)}</span>}
        </div>
      </div>

      {order.login_qr_url && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <h2 className="mb-2 text-sm font-semibold">Login QR</h2>
          <img
            src={order.login_qr_url}
            alt="Login QR"
            className="max-h-64 rounded border border-slate-200"
          />
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="mb-3 text-lg font-semibold">Actions</h2>
        <div className="flex flex-wrap gap-2">
          {isBuyer && order.status === 'pending' && (
            <>
              <Btn
                disabled={busy}
                onClick={() =>
                  run.mutate(async () => {
                    await payAndSimulate()
                  })
                }
              >
                {FAKE_PAY ? 'Pay + simulate (Fake)' : 'Start payment'}
              </Btn>
              <Btn
                tone="muted"
                disabled={busy}
                onClick={() => run.mutate(() => cancelOrder(orderId))}
              >
                Cancel order
              </Btn>
            </>
          )}

          {isSeller && order.status === 'paid' && (
            <Btn
              disabled={busy}
              onClick={() => run.mutate(() => acknowledgeOrder(orderId))}
            >
              Acknowledge (→ login_pushed)
            </Btn>
          )}

          {isBuyer && order.status === 'login_pushed' && (
            <>
              <input
                ref={fileRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0]
                  if (!file) return
                  run.mutate(async () => {
                    await uploadLoginQr(orderId, file)
                    setMsg('QR uploaded.')
                  })
                }}
              />
              <Btn disabled={busy} onClick={() => fileRef.current?.click()}>
                Upload login QR
              </Btn>
              <Btn
                disabled={busy}
                onClick={() => run.mutate(() => confirmLogin(orderId))}
              >
                Confirm login
              </Btn>
            </>
          )}

          {isSeller && order.status === 'login_pushed' && (
            <Btn
              disabled={busy}
              onClick={() => run.mutate(() => confirmLogin(orderId))}
            >
              Confirm login
            </Btn>
          )}

          {isBuyer && order.status === 'asset_verification' && (
            <Btn
              tone="danger"
              disabled={busy}
              onClick={() => {
                if (!confirm('Report asset mismatch? This cancels with full refund path.')) return
                run.mutate(() => reportAssetMismatch(orderId))
              }}
            >
              Report asset mismatch
            </Btn>
          )}
        </div>

        {(order.status === 'asset_verification' ||
          order.status === 'active_rental' ||
          order.status === 'completed') && (
          <p className="mt-4 text-sm text-slate-600">
            Manager: start rental / complete / approve disbursements in{' '}
            <a
              className="text-sky-700 underline"
              href="http://127.0.0.1:8000/admin/"
              target="_blank"
              rel="noreferrer"
            >
              Django Admin
            </a>
            .
          </p>
        )}

        {order.status === 'paid' && isBuyer && (
          <p className="mt-4 text-sm text-slate-600">Waiting for seller to acknowledge…</p>
        )}

        {msg && <p className="mt-3 text-sm text-emerald-700">{msg}</p>}
        {err && <p className="mt-3 text-sm text-rose-600">{err}</p>}
      </div>
    </div>
  )
}

function Money({
  label,
  value,
  highlight,
}: {
  label: string
  value: string
  highlight?: boolean
}) {
  return (
    <div>
      <dt className="text-slate-500">{label}</dt>
      <dd className={highlight ? 'text-lg font-semibold text-sky-800' : 'font-medium'}>¥{value}</dd>
    </div>
  )
}

function Btn({
  children,
  onClick,
  disabled,
  tone = 'primary',
}: {
  children: React.ReactNode
  onClick: () => void
  disabled?: boolean
  tone?: 'primary' | 'muted' | 'danger'
}) {
  const cls =
    tone === 'primary'
      ? 'bg-sky-600 text-white hover:bg-sky-700'
      : tone === 'danger'
        ? 'bg-rose-600 text-white hover:bg-rose-700'
        : 'border border-slate-300 bg-white text-slate-800 hover:bg-slate-50'
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onClick}
      className={`rounded-md px-3 py-2 text-sm font-medium disabled:opacity-60 ${cls}`}
    >
      {children}
    </button>
  )
}

function fmt(v: string | null): string {
  if (!v) return '—'
  try {
    return new Date(v).toLocaleString()
  } catch {
    return v
  }
}
