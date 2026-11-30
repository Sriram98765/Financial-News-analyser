import { Loader2 } from 'lucide-react';

function LoadingState({ message = 'Loading…' }) {
  return (
    <div className="flex flex-col items-center justify-center py-20 gap-3">
      <Loader2 size={32} className="animate-spin text-blue-600" />
      <p className="text-sm text-slate-500">{message}</p>
    </div>
  );
}

export default LoadingState;
