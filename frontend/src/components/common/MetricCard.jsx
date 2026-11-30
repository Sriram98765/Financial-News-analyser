function MetricCard({ title, value, subtitle, icon: Icon, trend, className = '' }) {
  return (
    <div
      className={`metric-card ${className}`}
    >
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-slate-500">{title}</span>
        {Icon && (
          <div className="feature-icon">
            <Icon size={18} />
          </div>
        )}
      </div>
      <span className="text-2xl font-bold text-slate-900">{value ?? '—'}</span>
      {(subtitle || trend != null) && (
        <div className="flex items-center gap-2 mt-0.5">
          {trend != null && (
            <span
              className={`text-xs font-semibold ${
                trend >= 0 ? 'text-green-600' : 'text-red-600'
              }`}
            >
              {trend >= 0 ? '↑' : '↓'} {Math.abs(trend).toFixed(1)}%
            </span>
          )}
          {subtitle && (
            <span className="text-xs text-slate-400">{subtitle}</span>
          )}
        </div>
      )}
    </div>
  );
}

export default MetricCard;
