import { CheckCircle2, Circle, Loader2, AlertCircle } from "lucide-react";

export function JobProgress({ state, error }: { state: string; error?: string | null }) {
  const steps = [
    { id: "queued", name: "Queued" },
    { id: "parsing", name: "Parsing Syntax" },
    { id: "graph_building", name: "Building Graph" },
    { id: "analyzing", name: "Semantic Analysis" },
    { id: "completed", name: "Completed" }
  ];

  // Map backend states to our progress steps if needed
  const stateIndex = steps.findIndex(s => s.id === state);
  const currentIndex = stateIndex === -1 ? (state === "failed" ? steps.length : 0) : stateIndex;

  return (
    <div className="w-full">
      <div className="flex items-center justify-between relative">
        <div className="absolute left-0 top-1/2 -translate-y-1/2 w-full h-1 bg-neutral-100 rounded-full overflow-hidden">
          <div 
            className={`h-full transition-all duration-500 ${state === 'failed' ? 'bg-red-500' : 'bg-neutral-900'}`}
            style={{ width: `${Math.max(0, Math.min(100, (currentIndex / (steps.length - 1)) * 100))}%` }}
          />
        </div>
        
        {steps.map((step, idx) => {
          const isCompleted = idx < currentIndex || state === "completed";
          const isCurrent = idx === currentIndex && state !== "completed" && state !== "failed";
          
          return (
            <div key={step.id} className="relative flex flex-col items-center group">
              <div className={`w-8 h-8 rounded-full flex items-center justify-center border-2 transition-colors bg-white relative z-10
                ${isCompleted ? 'border-neutral-900 text-neutral-900' : 
                  isCurrent ? 'border-neutral-900 text-neutral-900' : 
                  state === 'failed' && idx === currentIndex ? 'border-red-500 text-red-500' : 'border-neutral-200 text-neutral-300'}`}
              >
                {isCompleted ? (
                  <CheckCircle2 className="w-5 h-5" />
                ) : isCurrent ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : state === 'failed' && idx === currentIndex ? (
                  <AlertCircle className="w-5 h-5" />
                ) : (
                  <Circle className="w-3 h-3 fill-current" />
                )}
              </div>
              <span className={`absolute top-10 text-xs font-medium whitespace-nowrap transition-colors
                ${isCompleted || isCurrent ? 'text-neutral-900' : state === 'failed' && idx === currentIndex ? 'text-red-600' : 'text-neutral-400'}`}
              >
                {step.name}
              </span>
            </div>
          );
        })}
      </div>
      {error && (
        <div className="mt-12 bg-red-50 border border-red-100 text-red-600 p-4 rounded-lg text-sm flex items-start gap-3">
          <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Analysis Failed</p>
            <p className="mt-1">{error}</p>
          </div>
        </div>
      )}
    </div>
  );
}
