import React from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import type { Offering } from '../../types';

const listingSchema = z
  .object({
    offering_id: z.coerce.number().min(1, 'Offering is required'),
    title: z.string().min(3, 'Title must be at least 3 characters'),
    description: z.string().optional(),
    rent: z.coerce.number().positive('Rent must be greater than 0'),
    deposit: z.coerce.number().positive('Deposit must be greater than 0'),
    rental_days: z.coerce.number().int().min(1, 'Rental days must be at least 1 day'),
  })
  .refine((data) => data.deposit >= data.rent && data.deposit <= data.rent * 5, {
    message: 'Deposit must be between 1x and 5x of rent',
    path: ['deposit'],
  });

export type ListingFormData = z.infer<typeof listingSchema>;

interface ListingFormProps {
  offerings: Offering[];
  onSubmit: (data: ListingFormData) => void;
  isSubmitting?: boolean;
}

export const ListingForm: React.FC<ListingFormProps> = ({
  offerings,
  onSubmit,
  isSubmitting = false,
}) => {
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ListingFormData>({
    resolver: zodResolver(listingSchema),
    defaultValues: {
      offering_id: offerings[0]?.id || 1,
      title: '',
      description: '',
      rent: 10,
      deposit: 20,
      rental_days: 1,
    },
  });

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-5 bg-white p-6 rounded-xl border border-slate-200 shadow-xs max-w-2xl mx-auto">
      <h2 className="text-xl font-bold text-slate-900 border-b border-slate-100 pb-3">
        Publish Game Account Listing
      </h2>

      {/* Offering Selector */}
      <div>
        <label htmlFor="offering_id" className="block text-xs font-semibold text-slate-700 mb-1">
          Game Offering
        </label>
        <select
          id="offering_id"
          {...register('offering_id')}
          className="w-full text-sm bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:ring-2 focus:ring-teal-500 focus:border-teal-500"
        >
          {offerings.map((offering) => (
            <option key={offering.id} value={offering.id}>
              {offering.game.name} — {offering.service_type.name}
            </option>
          ))}
        </select>
        {errors.offering_id && (
          <p className="text-xs text-rose-600 mt-1">{errors.offering_id.message}</p>
        )}
      </div>

      {/* Title */}
      <div>
        <label htmlFor="title" className="block text-xs font-semibold text-slate-700 mb-1">
          Title
        </label>
        <input
          id="title"
          type="text"
          placeholder="e.g. Full Arsenal Delta Force Account"
          {...register('title')}
          className="w-full text-sm bg-white border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:ring-2 focus:ring-teal-500 focus:border-teal-500"
        />
        {errors.title && <p className="text-xs text-rose-600 mt-1">{errors.title.message}</p>}
      </div>

      {/* Description */}
      <div>
        <label htmlFor="description" className="block text-xs font-semibold text-slate-700 mb-1">
          Description (Optional)
        </label>
        <textarea
          id="description"
          rows={3}
          placeholder="Details about characters, skins, weapons..."
          {...register('description')}
          className="w-full text-sm bg-white border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:ring-2 focus:ring-teal-500 focus:border-teal-500"
        />
      </div>

      {/* Rent & Deposit Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div>
          <label htmlFor="rent" className="block text-xs font-semibold text-slate-700 mb-1">
            Rent (¥ / day)
          </label>
          <input
            id="rent"
            type="number"
            step="0.01"
            {...register('rent')}
            className="w-full text-sm bg-white border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:ring-2 focus:ring-teal-500 focus:border-teal-500"
          />
          {errors.rent && <p className="text-xs text-rose-600 mt-1">{errors.rent.message}</p>}
        </div>

        <div>
          <label htmlFor="deposit" className="block text-xs font-semibold text-slate-700 mb-1">
            Deposit (¥)
          </label>
          <input
            id="deposit"
            type="number"
            step="0.01"
            {...register('deposit')}
            className="w-full text-sm bg-white border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:ring-2 focus:ring-teal-500 focus:border-teal-500"
          />
          {errors.deposit && (
            <p className="text-xs text-rose-600 mt-1">{errors.deposit.message}</p>
          )}
        </div>

        <div>
          <label htmlFor="rental_days" className="block text-xs font-semibold text-slate-700 mb-1">
            Rental Duration (Days)
          </label>
          <input
            id="rental_days"
            type="number"
            {...register('rental_days')}
            className="w-full text-sm bg-white border border-slate-300 rounded-lg px-3 py-2 text-slate-900 focus:ring-2 focus:ring-teal-500 focus:border-teal-500"
          />
          {errors.rental_days && (
            <p className="text-xs text-rose-600 mt-1">{errors.rental_days.message}</p>
          )}
        </div>
      </div>

      <div className="pt-3 border-t border-slate-100 flex justify-end">
        <button
          type="submit"
          disabled={isSubmitting}
          className="bg-teal-600 hover:bg-teal-700 text-white font-medium text-sm px-5 py-2.5 rounded-lg shadow-sm disabled:opacity-50 transition-colors"
        >
          {isSubmitting ? 'Publishing...' : 'Publish Listing'}
        </button>
      </div>
    </form>
  );
};
