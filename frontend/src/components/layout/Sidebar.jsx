import { NavLink } from 'react-router-dom';
import {
  Home,
  Newspaper,
  Search,
  Settings,
  PanelLeftClose,
  PanelLeftOpen,
  History,
  Bot,
  FlaskConical,
} from 'lucide-react';

const navItems = [
  { to: '/app', label: 'Overview', icon: Home },
  { to: '/newsroom', label: 'Financial Newsroom', icon: Newspaper },
  { to: '/company-insights', label: 'Company Insights', icon: Search },
  { to: '/history', label: 'History', icon: History },
  { to: '/assistant', label: 'Financial Assistant', icon: Bot },
  { to: '/nlp-lab', label: 'NLP Evaluation Lab', icon: FlaskConical },
  { to: '/settings', label: 'Settings', icon: Settings },
];

function Sidebar({ collapsed, onToggle, onLogout }) {
  return (
    <aside className={`sidebar ${collapsed ? 'collapsed' : ''}`}>
      {/* Brand */}
      <div className="sidebar-brand">
        <div className="brand-mark">
          FP
        </div>
        {!collapsed && (
          <span className="brand-name">
            FinPulse
          </span>
        )}
      </div>

      {/* Nav */}
      <nav className="flex-1 py-4 overflow-y-auto scrollbar-thin">
        <ul className="space-y-1 px-2">
          {navItems.map(({ to, label, icon: Icon }) => (
            <li key={to}>
              <NavLink
                to={to}
                end={to === '/'}
                className="sidebar-link"
              >
                <Icon size={20} className="shrink-0" />
                {!collapsed && <span>{label}</span>}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      {/* Collapse toggle */}
      <div className="border-t border-slate-200 p-2">
        <button onClick={onLogout} className="sidebar-logout">Logout</button>
        <button
          onClick={onToggle}
          className="flex items-center justify-center w-full gap-2 px-3 py-2 rounded-lg text-sm text-slate-500 hover:bg-slate-50 hover:text-slate-700 transition-colors"
        >
          {collapsed ? (
            <PanelLeftOpen size={20} />
          ) : (
            <>
              <PanelLeftClose size={20} />
              <span>Collapse</span>
            </>
          )}
        </button>
      </div>
    </aside>
  );
}

export default Sidebar;
