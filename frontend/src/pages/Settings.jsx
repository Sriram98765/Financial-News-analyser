import { useEffect, useState } from 'react';
import { settingsAPI } from '../services/api';

function Settings() {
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
          <section className="settings-card"><h3>News provider</h3><p className="settings-value">{settings.news_provider}</p><dl><dt>RSS configured</dt><dd>{settings.rss_configured ? 'Yes' : 'No'}</dd><dt>NewsAPI configured</dt><dd>{settings.newsapi_configured ? 'Yes' : 'No'}</dd></dl></section>
          <section className="settings-card"><h3>MongoDB persistence</h3><p className="settings-value">{settings.mongodb_configured ? 'Configured' : 'Not configured'}</p><dl><dt>Database</dt><dd>{settings.mongodb_database || 'Not configured'}</dd></dl></section>
        </div>
      )}
      <section className="settings-card privacy-card"><h3>Privacy</h3><p>CSV imports remain local to the active browser session. MongoDB credentials are read from server environment variables and are never returned to the interface.</p></section>
    </div>
  );
}

export default Settings;
