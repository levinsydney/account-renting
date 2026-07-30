import React from 'react';
import { OrderStatus } from '../../types';

interface OrderStatusBadgeProps {
  status: OrderStatus;
}

const statusConfig: Record<
  OrderStatus,
  { label: string; className: string }
> = {
  [OrderStatus.PENDING]: {
    label: 'Pending Payment',
    className: 'bg-amber-100 text-amber-800 border-amber-200',
  },
  [OrderStatus.PAID]: {
    label: 'Paid (Awaiting Ack)',
    className: 'bg-sky-100 text-sky-800 border-sky-200',
  },
  [OrderStatus.LOGIN_PUSHED]: {
    label: 'Login Pushed',
    className: 'bg-blue-100 text-blue-800 border-blue-200',
  },
  [OrderStatus.ASSET_VERIFICATION]: {
    label: 'Asset Verification (10m)',
    className: 'bg-indigo-100 text-indigo-800 border-indigo-200',
  },
  [OrderStatus.ACTIVE_RENTAL]: {
    label: 'Active Rental',
    className: 'bg-emerald-100 text-emerald-800 border-emerald-200 font-semibold',
  },
  [OrderStatus.COMPLETED]: {
    label: 'Completed',
    className: 'bg-slate-100 text-slate-700 border-slate-200',
  },
  [OrderStatus.CANCELLED]: {
    label: 'Cancelled',
    className: 'bg-rose-100 text-rose-800 border-rose-200',
  },
  [OrderStatus.REFUNDED]: {
    label: 'Refunded',
    className: 'bg-purple-100 text-purple-800 border-purple-200',
  },
};

export const OrderStatusBadge: React.FC<OrderStatusBadgeProps> = ({ status }) => {
  const config = statusConfig[status] || {
    label: status,
    className: 'bg-gray-100 text-gray-800 border-gray-200',
  };

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${config.className}`}
    >
      {config.label}
    </span>
  );
};
