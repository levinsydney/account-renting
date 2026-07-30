import React from 'react';
import { Link } from 'react-router-dom';
import { Clock, ShieldCheck, User } from 'lucide-react';
import type { Listing } from '../../types';

interface ListingCardProps {
  listing: Listing;
}

export const ListingCard: React.FC<ListingCardProps> = ({ listing }) => {
  return (
    <div className="bg-white rounded-xl border border-slate-200/80 shadow-xs hover:shadow-md hover:border-teal-300 transition-all flex flex-col justify-between overflow-hidden group">
      <div className="p-5">
        {/* Card Header: Title & Badges */}
        <div className="flex items-start justify-between mb-3">
          <h3 className="text-base font-semibold text-slate-900 line-clamp-1 group-hover:text-teal-600 transition-colors">
            {listing.title}
          </h3>
          <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-xs font-semibold bg-teal-50 text-teal-700 border border-teal-200">
            <Clock className="w-3 h-3 text-teal-600" />
            <span>{listing.rental_days} Days</span>
          </span>
        </div>

        <p className="text-xs text-slate-500 line-clamp-2 mb-4">
          {listing.description || 'No additional description provided.'}
        </p>

        {/* Pricing Summary */}
        <div className="flex items-baseline justify-between pt-3 border-t border-slate-100 mb-3">
          <div>
            <span className="text-xs text-slate-500 block">Rent / Day</span>
            <div className="text-lg font-bold text-teal-600">
              ¥{listing.rent}
            </div>
          </div>

          <div className="text-right">
            <span className="text-xs text-slate-500 block">Deposit</span>
            <div className="text-sm font-semibold text-slate-700">
              ¥{listing.deposit}
            </div>
          </div>
        </div>

        {/* Seller Info */}
        <div className="flex items-center text-xs text-slate-500 space-x-1.5 pt-2">
          <User className="w-3.5 h-3.5 text-slate-400" />
          <span>Seller: {listing.seller.username}</span>
          <ShieldCheck className="w-3.5 h-3.5 text-emerald-500 ml-auto" />
        </div>
      </div>

      {/* Action CTA */}
      <div className="bg-slate-50 border-t border-slate-100 p-3 text-center">
        <Link
          to={`/listings/${listing.id}`}
          className="block w-full text-xs font-semibold text-teal-700 hover:text-teal-800 bg-white hover:bg-teal-50 border border-slate-200 hover:border-teal-300 py-2 rounded-lg transition-colors shadow-xs"
        >
          View Details & Rent
        </Link>
      </div>
    </div>
  );
};
