import { FileText, Cpu, Waypoints, Box, Info, AlertTriangle } from "lucide-react";
import { MermaidRenderer } from "./MermaidRenderer";

interface ExplanationData {
  repository_summary: string;
  architecture_summary: string;
  dependency_explanation: string;
  entrypoint_explanation: string;
  module_explanations: Record<string, string>;
  diagram_references: Array<{
    diagram_type: string;
    title?: string;
    mermaid_preview: string;
    notes?: string;
  }>;
  learning_notes: string[];
  warnings: string[];
  provider?: string;
  model?: string;
}

interface ExplanationViewerProps {
  data: ExplanationData;
  activeTab: "overview" | "structure" | "diagrams" | "flow";
}

export function ExplanationViewer({ data, activeTab }: ExplanationViewerProps) {
  if (activeTab === "overview") {
    return (
      <div className="space-y-8 animate-in fade-in slide-in-from-bottom-2 duration-500">
        <section className="bg-white p-8 rounded-2xl border border-neutral-200 shadow-sm">
          <div className="flex items-center gap-3 mb-4">
            <div className="p-2 bg-neutral-100 rounded-lg">
              <FileText className="w-5 h-5 text-neutral-700" />
            </div>
            <h2 className="text-xl font-semibold text-neutral-900">Repository Summary</h2>
          </div>
          <p className="text-neutral-600 leading-relaxed whitespace-pre-wrap">{data.repository_summary}</p>
        </section>

        {data.learning_notes && data.learning_notes.length > 0 && (
          <section className="bg-blue-50/50 p-8 rounded-2xl border border-blue-100 shadow-sm">
            <div className="flex items-center gap-3 mb-4">
              <div className="p-2 bg-blue-100 text-blue-700 rounded-lg">
                <Info className="w-5 h-5" />
              </div>
              <h2 className="text-xl font-semibold text-neutral-900">Key Learnings</h2>
            </div>
            <ul className="space-y-3">
              {data.learning_notes.map((note, i) => (
                <li key={i} className="flex gap-3 text-neutral-700">
                  <span className="text-blue-500 mt-1">•</span>
                  <span className="leading-relaxed">{note}</span>
                </li>
              ))}
            </ul>
          </section>
        )}

        {data.warnings && data.warnings.length > 0 && (
          <section className="bg-amber-50/50 p-8 rounded-2xl border border-amber-100 shadow-sm">
            <div className="flex items-center gap-3 mb-4">
              <div className="p-2 bg-amber-100 text-amber-700 rounded-lg">
                <AlertTriangle className="w-5 h-5" />
              </div>
              <h2 className="text-xl font-semibold text-neutral-900">Warnings & Considerations</h2>
            </div>
            <ul className="space-y-3">
              {data.warnings.map((warning, i) => (
                <li key={i} className="flex gap-3 text-neutral-700">
                  <span className="text-amber-500 mt-1">•</span>
                  <span className="leading-relaxed">{warning}</span>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    );
  }

  if (activeTab === "structure") {
    return (
      <div className="space-y-8 animate-in fade-in slide-in-from-bottom-2 duration-500">
        <section className="bg-white p-8 rounded-2xl border border-neutral-200 shadow-sm">
          <div className="flex items-center gap-3 mb-4">
            <div className="p-2 bg-neutral-100 rounded-lg">
              <Box className="w-5 h-5 text-neutral-700" />
            </div>
            <h2 className="text-xl font-semibold text-neutral-900">Architecture Summary</h2>
          </div>
          <p className="text-neutral-600 leading-relaxed whitespace-pre-wrap">{data.architecture_summary}</p>
        </section>

        <section className="bg-white p-8 rounded-2xl border border-neutral-200 shadow-sm">
          <div className="flex items-center gap-3 mb-4">
            <div className="p-2 bg-neutral-100 rounded-lg">
              <Waypoints className="w-5 h-5 text-neutral-700" />
            </div>
            <h2 className="text-xl font-semibold text-neutral-900">Dependencies</h2>
          </div>
          <p className="text-neutral-600 leading-relaxed whitespace-pre-wrap">{data.dependency_explanation}</p>
        </section>
        
        {data.module_explanations && Object.keys(data.module_explanations).length > 0 && (
          <section className="bg-white p-8 rounded-2xl border border-neutral-200 shadow-sm">
            <h2 className="text-xl font-semibold text-neutral-900 mb-6">Module Breakdown</h2>
            <div className="space-y-6">
              {Object.entries(data.module_explanations).map(([module, expl]) => (
                <div key={module} className="border-b border-neutral-100 last:border-0 pb-6 last:pb-0">
                  <h3 className="text-lg font-medium text-neutral-800 mb-2 font-mono text-sm">{module}</h3>
                  <p className="text-neutral-600 leading-relaxed">{expl}</p>
                </div>
              ))}
            </div>
          </section>
        )}
      </div>
    );
  }

  if (activeTab === "flow") {
    return (
      <div className="space-y-8 animate-in fade-in slide-in-from-bottom-2 duration-500">
        <section className="bg-white p-8 rounded-2xl border border-neutral-200 shadow-sm">
          <div className="flex items-center gap-3 mb-4">
            <div className="p-2 bg-neutral-100 rounded-lg">
              <Cpu className="w-5 h-5 text-neutral-700" />
            </div>
            <h2 className="text-xl font-semibold text-neutral-900">Execution Flow & Entrypoints</h2>
          </div>
          <p className="text-neutral-600 leading-relaxed whitespace-pre-wrap">{data.entrypoint_explanation}</p>
        </section>
      </div>
    );
  }

  if (activeTab === "diagrams") {
    return (
      <div className="space-y-8 animate-in fade-in slide-in-from-bottom-2 duration-500">
        {!data.diagram_references || data.diagram_references.length === 0 ? (
          <div className="text-center py-12 bg-white rounded-2xl border border-neutral-200">
            <p className="text-neutral-500">No diagrams were generated for this repository.</p>
          </div>
        ) : (
          data.diagram_references.map((diagram, i) => (
            <section key={i} className="bg-white p-8 rounded-2xl border border-neutral-200 shadow-sm space-y-6">
              <div>
                <h3 className="text-lg font-semibold text-neutral-900 capitalize">
                  {diagram.title || `${diagram.diagram_type.replace('_', ' ')} Diagram`}
                </h3>
                {diagram.notes && <p className="mt-2 text-sm text-neutral-600">{diagram.notes}</p>}
              </div>
              <MermaidRenderer chart={diagram.mermaid_preview} />
            </section>
          ))
        )}
      </div>
    );
  }

  return null;
}
