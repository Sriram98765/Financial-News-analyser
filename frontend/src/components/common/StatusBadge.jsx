const variants = {
  live: 'status-live',
  offline: 'status-offline',
  success: 'status-live',
  warning: 'status-warning',
  error: 'status-error',
  positive: 'status-live',
  negative: 'status-error',
  neutral: 'status-offline',
};

function StatusBadge({ label, variant = 'offline', className = '' }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium ${
        variants[variant] || variants.offline
      } ${className}`}
    >
      {(variant === 'live' || variant === 'success') && (
        <span className="w-1.5 h-1.5 rounded-full bg-green-500 animate-pulse" />
      )}
      {variant === 'error' && (
        <span className="w-1.5 h-1.5 rounded-full bg-red-500" />
      )}
      {label}
    </span>
  );
}

export default StatusBadge;
