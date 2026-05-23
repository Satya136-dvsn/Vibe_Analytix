"use client";

import { useState, useEffect } from "react";
import { useParams, useRouter } from "next/navigation";
import useSWR from "swr";
import { fetchApi, authService } from "@/lib/api";
import { JobProgress } from "@/components/JobProgress";
import { ExplanationViewer } from "@/components/ExplanationViewer";
import { LayoutDashboard, AlertCircle, Loader2 } from "lucide-react";
import Link from "next/link";

const fetcher = (url: string) => fetchApi(url);

export default function JobViewerPage() {
  const params = useParams();
  const router = useRouter();
  const jobId = params.id as string;
  const [mounted, setMounted] = useState(false);
  const [activeTab, setActiveTab] = useState<"overview" | "structure" | "diagrams" | "flow">("overview");

  useEffect(() => {
    setMounted(true);
    if (!authService.isAuthenticated()) {
      router.push("/login");
    }
  }, [router]);

  // Polling logic: fetch status every 3 seconds if not completed/failed
  const { data: statusData, error: statusError } = useSWR<any>(
    mounted && authService.isAuthenticated() ? `/jobs/${jobId}/status` : null,
    fetcher,
    { refreshInterval: (data) => (data?.state === "completed" || data?.state === "failed" ? 0 : 3000) }
  );

  // Once completed or has partial results, fetch explanations
  const shouldFetchExplanations = mounted && authService.isAuthenticated() && 
    (statusData?.state === "completed" || statusData?.has_partial_results);

  const { data: explanationData, error: explanationError } = useSWR<any>(
    shouldFetchExplanations ? `/jobs/${jobId}/explanations` : null,
    fetcher
  );

  if (!mounted) return null;

  return (
    <div className="min-h-[calc(100vh-4rem)] p-8">
      <div className="max-w-5xl mx-auto space-y-10">
        
        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <div className="flex items-center gap-3">
              <Link href="/dashboard" className="text-neutral-500 hover:text-neutral-900 transition-colors">
                <LayoutDashboard className="w-5 h-5" />
              </Link>
              <h1 className="text-2xl font-semibold tracking-tight text-neutral-900">
                Analysis: {jobId.substring(0, 8)}
              </h1>
            </div>
            {statusData && (
              <p className="text-sm text-neutral-500 mt-2 ml-8">
                Created on {new Date(statusData.created_at).toLocaleString()}
              </p>
            )}
          </div>
        </div>

        {/* Status & Progress */}
        <div className="bg-white p-8 rounded-2xl shadow-sm border border-neutral-200">
          {statusError ? (
            <div className="flex items-center gap-3 text-red-600">
              <AlertCircle className="w-5 h-5" />
              <p>Failed to load job status: {statusError.message}</p>
            </div>
          ) : !statusData ? (
            <div className="flex items-center justify-center py-4">
              <Loader2 className="w-6 h-6 animate-spin text-neutral-400" />
            </div>
          ) : (
            <div className="pt-8 pb-12 px-4 sm:px-12">
              <JobProgress state={statusData.state} error={statusData.error_message} />
            </div>
          )}
        </div>

        {/* Results Area */}
        {shouldFetchExplanations && (
          <div className="space-y-8">
            {/* Tabs */}
            <div className="flex border-b border-neutral-200">
              {(["overview", "structure", "diagrams", "flow"] as const).map((tab) => (
                <button
                  key={tab}
                  onClick={() => setActiveTab(tab)}
                  className={`px-6 py-4 text-sm font-medium capitalize transition-colors border-b-2 ${
                    activeTab === tab
                      ? "border-neutral-900 text-neutral-900"
                      : "border-transparent text-neutral-500 hover:text-neutral-700 hover:border-neutral-300"
                  }`}
                >
                  {tab}
                </button>
              ))}
            </div>

            {/* Viewer */}
            <div className="min-h-[400px]">
              {explanationError ? (
                <div className="bg-red-50 p-6 rounded-xl border border-red-100 flex items-start gap-3 text-red-600">
                  <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-medium">Failed to load explanations</p>
                    <p className="text-sm mt-1">{explanationError.message}</p>
                  </div>
                </div>
              ) : !explanationData ? (
                <div className="flex flex-col items-center justify-center py-24 text-neutral-400">
                  <Loader2 className="w-8 h-8 animate-spin mb-4" />
                  <p>Loading analysis results...</p>
                </div>
              ) : (
                <ExplanationViewer data={explanationData} activeTab={activeTab} />
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
