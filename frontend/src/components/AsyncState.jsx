export function LoadingState({ label = "Loading..." }) {
  return (
    <div className="flex items-center justify-center py-12 text-slate-500 text-sm" role="status">
      <span className="animate-pulse">{label}</span>
    </div>
  );
}

export function ErrorState({ message = "Something went wrong.", onRetry = null }) {
  return (
    <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700" role="alert">
      <p>{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-2 font-semibold underline hover:text-red-900"
        >
          Try again
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title = "No items found", description = "" }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-200 p-8 text-center text-slate-500">
      <p className="font-semibold text-slate-700">{title}</p>
      {description && <p className="mt-1 text-sm">{description}</p>}
    </div>
  );
}
