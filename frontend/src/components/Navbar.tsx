import { Link, useLocation } from 'react-router-dom'

const links = [
  { to: '/', label: 'Dashboard' },
  { to: '/suites', label: 'Suites' },
  { to: '/compare', label: 'Compare' },
  { to: '/trends', label: 'Trends' },
]

export default function Navbar() {
  const { pathname } = useLocation()
  return (
    <nav className="bg-white border-b border-gray-200 px-6 py-3 flex items-center gap-8">
      <span className="font-bold text-lg text-indigo-700">Eval Harness</span>
      <div className="flex gap-4">
        {links.map(({ to, label }) => (
          <Link
            key={to}
            to={to}
            className={`text-sm font-medium ${
              pathname === to ? 'text-indigo-600 border-b-2 border-indigo-600' : 'text-gray-600 hover:text-gray-900'
            }`}
          >
            {label}
          </Link>
        ))}
      </div>
    </nav>
  )
}
