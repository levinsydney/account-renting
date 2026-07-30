import React from 'react';
import { Wallet, ShoppingBag, Store, Tag } from 'lucide-react';
import type { PersonalSummary } from '../../types';

interface PersonalSummaryCardProps {
  summary: PersonalSummary;
}

export const PersonalSummaryCard: React.FC<PersonalSummaryCardProps> = ({ summary }) => {
  return (
    <div className="bg-white rounded-xl border border-slate-200/80 p-6 shadow-xs mb-8">
      <div className="flex items-center justify-between border-b border-slate-100 pb-4 mb-6">
        <h2 className="text-lg font-bold text-slate-900 flex items-center space-x-2">
          <span>Personal Workspace</span>
          <span className="text-xs px-2 py-0.5 rounded bg-teal-50 text-teal-700 font-normal">我的</span>
        </h2>
        <div className="flex items-center space-x-2 bg-emerald-50 text-emerald-800 border border-emerald-200 px-3 py-1.5 rounded-lg">
          <Wallet className="w-4 h-4 text-emerald-600" />
          <span className="text-xs font-medium">Wallet Balance:</span>
          <span className="text-base font-bold">¥{summary.balance}</span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Active Listings */}
        <div className="bg-slate-50 border border-slate-200/60 p-4 rounded-lg flex items-center justify-between">
          <div>
            <span className="text-xs font-semibold text-slate-500 block mb-1">Active Listings</span>
            <span className="text-2xl font-bold text-slate-900">{summary.active_listings_count}</span>
          </div>
          <div className="w-10 h-10 rounded-full bg-teal-100 flex items-center justify-center text-teal-600">
            <Tag className="w-5 h-5" />
          </div>
        </div>

        {/* Buyer Open Orders */}
        <div className="bg-slate-50 border border-slate-200/60 p-4 rounded-lg flex items-center justify-between">
          <div>
            <span className="text-xs font-semibold text-slate-500 block mb-1">My Orders (Buyer)</span>
            <span className="text-2xl font-bold text-slate-900">{summary.open_orders_as_buyer}</span>
          </div>
          <div className="w-10 h-10 rounded-full bg-sky-100 flex items-center justify-center text-sky-600">
            <ShoppingBag className="w-5 h-5" />
          </div>
        </div>

        {/* Seller Open Orders */}
        <div className="bg-slate-50 border border-slate-200/60 p-4 rounded-lg flex items-center justify-between">
          <div>
            <span className="text-xs font-semibold text-slate-500 block mb-1">Incoming Orders (Seller)</span>
            <span className="text-2xl font-bold text-slate-900">{summary.open_orders_as_seller}</span>
          </div>
          <div className="w-10 h-10 rounded-full bg-indigo-100 flex items-center justify-center text-indigo-600">
            <Store className="w-5 h-5" />
          </div>
        </div>
      </div>
    </div>
  );
};
