import { Outlet, Link, useLocation } from 'react-router-dom';
import { ReactNode } from 'react';

interface NavLinkProps {
  to: string;
  children: ReactNode;
}

function NavLink({ to, children }: NavLinkProps) {
  const location = useLocation();
  const isActive = location.pathname.startsWith(to);

  return (
    <Link
      to={to}
      className={`px-3 py-2 rounded-md text-sm font-medium ${
        isActive
          ? 'bg-primary-100 text-primary-700'
          : 'text-gray-600 hover:bg-gray-100 hover:text-gray-900'
      }`}
    >
      {children}
    </Link>
  );
}

export default function Layout() {
  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between h-16">
            <div className="flex">
              <div className="flex-shrink-0 flex items-center">
                <h1 className="text-xl font-bold text-primary-600">ASC 606</h1>
                <span className="ml-2 text-sm text-gray-500">Revenue Recognition Engine</span>
              </div>
              <nav className="ml-6 flex space-x-2">
                <NavLink to="/workbench">Workbench</NavLink>
                <NavLink to="/reports">Reports</NavLink>
                <NavLink to="/policy">Policy</NavLink>
                <NavLink to="/settings">Settings</NavLink>
              </nav>
            </div>
            <div className="flex items-center space-x-4">
              <span className="text-sm text-gray-500">Tenant: Demo Corp</span>
              <button className="btn btn-secondary btn-sm">Sign Out</button>
            </div>
          </div>
        </div>
      </header>

      {/* Main content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        <Outlet />
      </main>

      {/* Footer */}
      <footer className="fixed bottom-0 left-0 right-0 bg-white border-t border-gray-200 py-2">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <p className="text-sm text-gray-500 text-center">
            ASC 606 Revenue Recognition Engine v1.0.0 | © 2024 Revenue Engine Team
          </p>
        </div>
      </footer>
    </div>
  );
}