import { Link, NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `text-sm font-medium ${isActive ? 'text-sky-700' : 'text-slate-600 hover:text-slate-900'}`

export function AppLayout() {
  const { user, logout } = useAuth()

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 py-3">
          <div className="flex items-center gap-6">
            <Link to="/" className="text-lg font-bold text-slate-900">
              Account Renting
            </Link>
            <nav className="flex items-center gap-4">
              <NavLink to="/" end className={linkClass}>
                Marketplace
              </NavLink>
              {user && (
                <>
                  <NavLink to="/listings/new" className={linkClass}>
                    Create listing
                  </NavLink>
                  <NavLink to="/me" className={linkClass}>
                    我的
                  </NavLink>
                </>
              )}
            </nav>
          </div>
          <div className="flex items-center gap-3 text-sm">
            {user ? (
              <>
                <span className="text-slate-600">{user.username}</span>
                <button
                  type="button"
                  onClick={logout}
                  className="rounded-md border border-slate-300 px-3 py-1.5 hover:bg-slate-50"
                >
                  Log out
                </button>
              </>
            ) : (
              <>
                <Link to="/login" className="text-slate-600 hover:text-slate-900">
                  Log in
                </Link>
                <Link
                  to="/register"
                  className="rounded-md bg-sky-600 px-3 py-1.5 font-medium text-white hover:bg-sky-700"
                >
                  Register
                </Link>
              </>
            )}
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-8">
        <Outlet />
      </main>
      <footer className="mx-auto max-w-5xl px-4 pb-8 text-xs text-slate-500">
        Thin client · Manager actions (approve listing, start rental, disbursements) use{' '}
        <a className="underline" href="http://127.0.0.1:8000/admin/" target="_blank" rel="noreferrer">
          Django Admin
        </a>
        .
      </footer>
    </div>
  )
}
