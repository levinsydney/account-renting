import React from 'react';
import { Link } from 'react-router-dom';
import { Shield, PlusCircle, Wallet, User as UserIcon, LogOut } from 'lucide-react';
import { clearTokens } from '../api/client';

interface HeaderProps {
  balance?: string | null;
  username?: string | null;
}

export const Header: React.FC<HeaderProps> = ({ balance, username }) => {
  const handleLogout = () => {
    clearTokens();
    window.location.href = '/login';
  };

  return (
    <header className="sticky top-0 z-50 bg-white/95 backdrop-blur-md border-b border-slate-200 shadow-xs">
      <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
        {/* Brand & Main Nav */}
        <div className="flex items-center space-x-8">
          <Link to="/" className="flex items-center space-x-2 text-teal-600 font-bold text-xl tracking-tight hover:opacity-90 transition-opacity">
            <Shield className="w-7 h-7 text-teal-600" />
            <span>AccountRenting</span>
            <span className="text-xs px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-semibold uppercase">PC</span>
          </Link>

          <nav className="flex items-center space-x-6 text-sm font-medium text-slate-600">
            <Link to="/" className="hover:text-teal-600 transition-colors">
              Marketplace Catalog
            </Link>
          </nav>
        </div>

        {/* Action Controls & User Summary */}
        <div className="flex items-center space-x-4">
          <Link
            to="/listings/new"
            className="inline-flex items-center space-x-1.5 bg-teal-600 hover:bg-teal-700 text-white text-sm font-medium px-4 py-2 rounded-lg shadow-sm transition-all"
          >
            <PlusCircle className="w-4 h-4" />
            <span>Create Listing</span>
          </Link>

          {username ? (
            <div className="flex items-center space-x-3 pl-4 border-l border-slate-200">
              <div className="inline-flex items-center space-x-1.5 px-3 py-1 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded-full text-xs font-semibold">
                <Wallet className="w-3.5 h-3.5 text-emerald-600" />
                <span>¥{balance || '0.00'}</span>
              </div>

              <Link
                to="/me"
                className="inline-flex items-center space-x-1.5 text-slate-700 hover:text-teal-600 font-medium text-sm transition-colors"
              >
                <UserIcon className="w-4 h-4 text-slate-500" />
                <span>{username}</span>
              </Link>

              <button
                onClick={handleLogout}
                title="Logout"
                className="text-slate-400 hover:text-rose-600 p-1 rounded-md transition-colors"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <div className="flex items-center space-x-3 pl-4 border-l border-slate-200 text-sm">
              <Link to="/login" className="text-slate-600 hover:text-teal-600 font-medium">
                Log In
              </Link>
              <Link
                to="/register"
                className="bg-slate-900 hover:bg-slate-800 text-white px-3.5 py-1.5 rounded-md font-medium transition-colors"
              >
                Register
              </Link>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};
