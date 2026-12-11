import { useEffect, useState } from 'react';
import { settingsAPI } from '../services/api';
import { useAuth } from '../context/AuthContext';

function Settings() {
  const { user } = useAuth();
  const [settings, setSettings] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    settingsAPI.get()
      .then((response) => setSettings(response.data))
      .catch((err) => setError(err.response?.data?.detail || 'Settings could not be loaded.'));
  }, []);

  return (
    <div>
      <div className="toolbar"><div><h2>Settings & connections</h2><p>Runtime configuration status. Secrets are not displayed.</p></div></div>
      {error && <div className="error-banner">{error}</div>}
      {settings && (
        <div className="settings-grid">
          <section className="settings-card"><h3>Financial newsroom</h3><p className="settings-value">Independent provider status</p><dl><dt>Financial RSS</dt><dd>{settings.rss_configured ? 'Configured' : 'Not configured'}</dd><dt>NewsAPI credentials</dt><dd>{settings.newsapi_configured ? 'Configured' : 'Not configured'}</dd><dt>NewsData.io credentials</dt><dd>{settings.newsdata_configured ? 'Configured' : 'Not configured'}</dd><dt>Company IR RSS</dt><dd>{settings.ir_rss_configured ? 'Configured' : 'Not configured'}</dd><dt>Regulatory RSS</dt><dd>{settings.regulatory_rss_configured ? 'Configured' : 'Not configured'}</dd></dl></section>
          <section className="settings-card"><h3>Market data</h3><p className="settings-value">Provider connectivity is shown after a request.</p><dl><dt>Alpaca credentials</dt><dd>{settings.alpaca_configured ? `Configured (${settings.alpaca_feed?.toUpperCase()})` : 'Not configured'}</dd><dt>NSE Bhavcopy MCP URL</dt><dd>{settings.nse_bhavcopy_configured ? 'Configured' : 'Not configured'}</dd><dt>NSE CM Market MCP URL</dt><dd>{settings.nse_cm_configured ? 'Configured' : 'Not configured'}</dd></dl></section>
          <section className="settings-card"><h3>MongoDB persistence</h3><p className="settings-value">{settings.mongodb_configured ? 'Configured' : 'Not configured'}</p><dl><dt>Database</dt><dd>{settings.mongodb_database || 'Not configured'}</dd></dl></section>
        </div>
      )}
      {user && <section className="settings-card"><h3>Your profile</h3><p className="settings-value">{user.full_name}</p><dl><dt>Email</dt><dd>{user.email}</dd><dt>Account created</dt><dd>{user.created_at ? new Date(user.created_at).toLocaleDateString() : 'Unavailable'}</dd></dl></section>}
      <section className="settings-card privacy-card"><h3>Privacy and data handling</h3><p>Provider credentials are read from server environment variables and are never returned to the interface. Newsroom content comes from provider feeds; full article text is shown only when the publisher feed supplies it.</p></section>
    </div>
  );
}

export default Settings;
