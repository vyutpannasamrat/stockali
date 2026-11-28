export default function HomePage() {
  return (
    <main className="min-h-screen bg-background flex flex-col items-center justify-center p-8">
      <div className="max-w-2xl w-full text-center space-y-6">
        {/* Header */}
        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-100 text-blue-700 text-sm font-medium">
            <span className="w-2 h-2 rounded-full bg-blue-500 animate-pulse" />
            SYNTHETIC DATA MODE
          </div>
          <h1 className="text-4xl font-bold tracking-tight text-foreground">
            STOCKALI
          </h1>
          <p className="text-xl text-muted-foreground">
            Demand-Aware Local Commerce &amp; Retail Intelligence
          </p>
        </div>

        {/* Status cards */}
        <div className="grid grid-cols-2 gap-4 mt-8">
          <StatusCard
            title="Backend API"
            href="http://localhost:8000/docs"
            status="Click to verify"
            color="blue"
          />
          <StatusCard
            title="API Health"
            href="http://localhost:8000/api/v1/health"
            status="Click to verify"
            color="green"
          />
        </div>

        {/* Navigation preview */}
        <div className="mt-8 p-6 bg-card rounded-lg border border-border text-left space-y-3">
          <h2 className="font-semibold text-foreground">Platform Modules</h2>
          <nav className="space-y-2">
            {[
              { label: "Dashboard", path: "/dashboard", desc: "KPIs, stockout alerts" },
              { label: "Forecasts", path: "/forecasts", desc: "Demand predictions by model tier" },
              { label: "Inventory Map", path: "/map", desc: "Geospatial stock view" },
              { label: "Research", path: "/research", desc: "F2 vs F0+ model comparison" },
              { label: "Demand Signals", path: "/signals", desc: "OOS searches, notify-me trends" },
            ].map((item) => (
              <div key={item.path} className="flex items-center justify-between py-2 border-b border-border last:border-0">
                <div>
                  <span className="font-medium text-sm text-foreground">{item.label}</span>
                  <span className="text-xs text-muted-foreground ml-2">{item.desc}</span>
                </div>
                <span className="text-xs text-muted-foreground font-mono">{item.path}</span>
              </div>
            ))}
          </nav>
        </div>

        {/* Research disclaimer */}
        <p className="text-xs text-muted-foreground border border-amber-200 bg-amber-50 rounded p-3">
          <strong>Research Disclaimer:</strong> All forecasting evaluations in this platform use
          synthetically generated data. Results do not constitute evidence of real-world
          business performance.
        </p>
      </div>
    </main>
  );
}

function StatusCard({
  title,
  href,
  status,
  color,
}: {
  title: string;
  href: string;
  status: string;
  color: "blue" | "green";
}) {
  const colors = {
    blue: "bg-blue-50 border-blue-200 text-blue-700",
    green: "bg-green-50 border-green-200 text-green-700",
  };
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className={`p-4 rounded-lg border ${colors[color]} hover:opacity-80 transition-opacity block text-left`}
    >
      <div className="font-semibold text-sm">{title}</div>
      <div className="text-xs mt-1 opacity-70">{status}</div>
      <div className="text-xs mt-1 font-mono opacity-50 truncate">{href}</div>
    </a>
  );
}
