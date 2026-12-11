import { Component } from 'react';

export default class AppErrorBoundary extends Component {
  state = { error: null };

  static getDerivedStateFromError(error) {
    return { error };
  }

  render() {
    if (!this.state.error) return this.props.children;
    return <main className="app-error"><h1>FinPulse could not load</h1><p>{this.state.error.message || 'Unexpected application error.'}</p><button className="primary-action" onClick={() => window.location.reload()}>Reload application</button></main>;
  }
}
