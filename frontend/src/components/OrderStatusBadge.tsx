import clsx from 'clsx'
import type { OrderStatus } from '../types'

const STYLES: Record<OrderStatus, string> = {
  pending: 'bg-amber-100 text-amber-900',
  paid: 'bg-sky-100 text-sky-900',
  login_pushed: 'bg-indigo-100 text-indigo-900',
  asset_verification: 'bg-violet-100 text-violet-900',
  active_rental: 'bg-emerald-100 text-emerald-900',
  completed: 'bg-slate-200 text-slate-800',
  cancelled: 'bg-rose-100 text-rose-900',
  refunded: 'bg-teal-100 text-teal-900',
}

export function OrderStatusBadge({ status }: { status: OrderStatus }) {
  return (
    <span
      className={clsx(
        'inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold tracking-wide',
        STYLES[status] ?? 'bg-slate-100 text-slate-700',
      )}
    >
      {status}
    </span>
  )
}
