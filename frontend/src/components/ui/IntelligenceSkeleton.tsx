export function IntelligenceRouteSkeleton() {
  return (
    <div className="min-h-screen bg-[#070d1a] text-slate-100 p-6 space-y-6" aria-busy="true" aria-label="Loading intelligence view">
      <div className="max-w-7xl mx-auto space-y-6">
        <div className="h-8 w-72 rounded-lg bg-slate-800 animate-pulse" />
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="h-24 rounded-xl bg-slate-900/80 border border-slate-800 p-4 space-y-2">
              <div className="h-3 w-28 rounded bg-slate-800 animate-pulse" />
              <div className="h-7 w-20 rounded bg-slate-800 animate-pulse" />
            </div>
          ))}
        </div>
        <div className="h-80 rounded-xl bg-slate-900/80 border border-slate-800 animate-pulse" />
      </div>
    </div>
  );
}
