import { useEffect, useState } from 'react';
import { Outlet } from 'react-router-dom';
import Sidebar from './Sidebar';
import Header from './Header';
import { useAuth } from '../../context/AuthContext';

function MainLayout() {
  const { logout } = useAuth();
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('finpulse-sidebar') === 'collapsed');

  useEffect(() => {
    localStorage.setItem('finpulse-sidebar', collapsed ? 'collapsed' : 'expanded');
  }, [collapsed]);

  return (
    <div className="min-h-screen bg-app text-primary">
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed((c) => !c)} onLogout={logout} />

      <div className={`main-shell ${collapsed ? 'sidebar-collapsed' : ''}`}>
        <Header />
        <main className="page-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export default MainLayout;
