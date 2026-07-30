import { useState } from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Header } from './layouts/Header';
import { ListingCard } from './features/catalog/ListingCard';
import { ListingForm } from './features/listings/ListingForm';
import { PersonalSummaryCard } from './features/users/PersonalSummaryCard';
import { ListingStatus } from './types';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

const sampleListings = [
  {
    id: 101,
    title: '三角洲行动 — 满配武器/全干员高质号',
    description: '包含金皮武器，账号安全稳妥，适合高端局上分。',
    rent: '45.00',
    deposit: '150.00',
    rental_days: 3,
    status: ListingStatus.ACTIVE,
    offering: 1,
    seller: { id: 1, username: 'delta_pro' },
    created_at: new Date().toISOString(),
  },
  {
    id: 102,
    title: '三角洲行动 — 顶级典藏皮/哈夫币大亨',
    description: '随租随用，秒发登号二维码，全天在线对接。',
    rent: '60.00',
    deposit: '200.00',
    rental_days: 2,
    status: ListingStatus.ACTIVE,
    offering: 1,
    seller: { id: 2, username: 'game_master' },
    created_at: new Date().toISOString(),
  },
];

function MarketplaceCatalogPage() {
  return (
    <div className="space-y-6">
      <div className="bg-gradient-to-r from-teal-600 to-emerald-600 text-white rounded-2xl p-8 shadow-sm">
        <h1 className="text-3xl font-extrabold tracking-tight mb-2">
          三角洲行动 游戏账号出租
        </h1>
        <p className="text-teal-100 text-sm max-w-xl">
          安全透明的零门槛租号体验。即刻租用高价值游戏账号，享受顶级战术射击对决。
        </p>
      </div>

      <div className="flex items-center justify-between border-b border-slate-200 pb-3">
        <h2 className="text-lg font-bold text-slate-800">Available Listings</h2>
        <span className="text-xs text-slate-500">{sampleListings.length} Active Accounts</span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {sampleListings.map((listing) => (
          <ListingCard key={listing.id} listing={listing} />
        ))}
      </div>
    </div>
  );
}

function PersonalPage() {
  const sampleSummary = {
    active_listings_count: 2,
    open_orders_as_buyer: 1,
    open_orders_as_seller: 1,
    balance: '280.00',
  };

  return (
    <div>
      <PersonalSummaryCard summary={sampleSummary} />
    </div>
  );
}

function CreateListingPage() {
  return (
    <div>
      <ListingForm
        offerings={[
          {
            id: 1,
            game: { id: 1, name: '三角洲行动', slug: 'delta_force' },
            service_type: { id: 1, name: '账号出租', code: 'account_rental' },
          },
        ]}
        onSubmit={(data) => {
          alert(`Listing Created: ${JSON.stringify(data)}`);
        }}
      />
    </div>
  );
}

export function App() {
  const [balance] = useState('280.00');
  const [username] = useState('demo_user');

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
          <Header balance={balance} username={username} />

          <main className="flex-1 max-w-7xl w-full mx-auto px-6 py-8">
            <Routes>
              <Route path="/" element={<MarketplaceCatalogPage />} />
              <Route path="/me" element={<PersonalPage />} />
              <Route path="/listings/new" element={<CreateListingPage />} />
            </Routes>
          </main>
        </div>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
