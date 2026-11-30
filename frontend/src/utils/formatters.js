export function formatDate(dateStr) {
  if (!dateStr) return '—';
  const date = new Date(dateStr);
  if (isNaN(date.getTime())) return dateStr;
  return date.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatShortDate(dateStr) {
  if (!dateStr) return '—';
  const date = new Date(dateStr);
  if (isNaN(date.getTime())) return dateStr;
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
  });
}

export function formatNumber(num) {
  if (num == null || isNaN(num)) return '—';
  return Number(num).toLocaleString('en-US');
}

export function formatPercent(num) {
  if (num == null || isNaN(num)) return '—';
  return `${(Number(num) * 100).toFixed(1)}%`;
}

export function formatPercentRaw(num) {
  if (num == null || isNaN(num)) return '—';
  return `${Number(num).toFixed(1)}%`;
}

export function formatCurrency(num) {
  if (num == null || isNaN(num)) return '—';
  return Number(num).toLocaleString('en-US', {
    style: 'currency',
    currency: 'USD',
  });
}

export function truncateText(text, maxLen = 150) {
  if (!text) return '';
  if (text.length <= maxLen) return text;
  return text.slice(0, maxLen).trim() + '…';
}

export function sentimentColor(sentiment) {
  const s = (sentiment || '').toLowerCase();
  if (s === 'positive') return { bg: 'bg-green-50', text: 'text-green-700', border: 'border-green-200' };
  if (s === 'negative') return { bg: 'bg-red-50', text: 'text-red-700', border: 'border-red-200' };
  return { bg: 'bg-slate-100', text: 'text-slate-600', border: 'border-slate-300' };
}
