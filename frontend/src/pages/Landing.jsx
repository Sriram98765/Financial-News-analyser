import { Link } from 'react-router-dom';
import { ArrowRight, BarChart3, Newspaper, Search, ShieldCheck } from 'lucide-react';

const features = [
  [Newspaper, 'Financial News Intelligence', 'Bring coverage from configured providers into one readable newsroom.'],
  [ShieldCheck, 'FinBERT Sentiment Analysis', 'Understand article tone with the existing FinBERT pipeline.'],
  [Search, 'Company Insights', 'Connect company coverage with sourced historical market context.'],
  [BarChart3, 'Market Analysis', 'Explore price history and provider metadata without invented values.'],
];

export default function Landing() {
  return <div className="landing-page"><nav className="landing-nav"><Link className="landing-brand" to="/"><span className="brand-mark">FP</span>FinPulse</Link><div><a href="#features">Features</a><a href="#about">About</a><Link to="/login">Login</Link><Link className="primary-action" to="/register">Get started <ArrowRight size={15}/></Link></div></nav><main>
    <section className="landing-hero"><div><span className="eyebrow">FINANCIAL INTELLIGENCE PLATFORM</span><h1>Financial intelligence without the noise.</h1><p>FinPulse brings financial news, FinBERT tone analysis, company coverage, and market context into one focused workspace.</p><div className="landing-actions"><Link className="primary-action" to="/register">Get started <ArrowRight size={16}/></Link><a className="secondary-action" href="#features">Explore features</a></div></div><div className="landing-preview"><div className="preview-top"><span>MARKET BRIEF</span><span className="status-live">● Live feed</span></div><strong>Coverage, context, clarity.</strong><div className="preview-bars"><i/><i/><i/><i/><i/><i/></div><div className="preview-row"><span>FinBERT tone</span><b>Positive</b></div><div className="preview-row"><span>Latest coverage</span><b>Publisher sourced</b></div></div></section>
    <section id="features" className="landing-section"><span className="eyebrow">BUILT FOR SIGNAL</span><h2>One clear view of the financial story.</h2><div className="landing-feature-grid">{features.map(([Icon, title, text]) => <article key={title}><div className="feature-icon"><Icon size={20}/></div><h3>{title}</h3><p>{text}</p></article>)}</div></section>
    <section className="landing-section how-section"><span className="eyebrow">HOW IT WORKS</span><h2>From discovery to informed review.</h2><div className="steps"><div><b>01</b><h3>Discover</h3><p>Search financial coverage across your configured sources.</p></div><div><b>02</b><h3>Analyze</h3><p>Review FinBERT tone and company relevance.</p></div><div><b>03</b><h3>Understand</h3><p>Compare coverage with historical market movement.</p></div></div></section>
    <section id="about" className="landing-about"><span className="eyebrow">ABOUT FINPULSE</span><h2>A calmer interface for complex information.</h2><p>FinPulse is designed to make financial research easier to scan and easier to question. It keeps source details, timestamps, provider status, and model limitations visible alongside the analysis.</p></section>
  </main><footer><span>© FinPulse</span><span>Financial intelligence for research, not financial advice.</span></footer></div>;
}
