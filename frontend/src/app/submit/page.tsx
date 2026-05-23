"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { fetchApi, authService } from "@/lib/api";
import { Github, Upload, AlertCircle, Loader2 } from "lucide-react";

export default function SubmitPage() {
  const router = useRouter();
  const [activeTab, setActiveTab] = useState<"github" | "upload">("github");
  const [repoUrl, setRepoUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
    if (!authService.isAuthenticated()) {
      router.push("/login");
    }
  }, [router]);

  if (!mounted) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setError(null);

    try {
      let response;
      if (activeTab === "github") {
        response = await fetchApi<{ job_id: string; state: string }>("/jobs", {
          method: "POST",
          body: JSON.stringify({ source_type: "github", repo_url: repoUrl }),
        });
      } else {
        if (!file) {
          throw new Error("Please select a file to upload");
        }
        const formData = new FormData();
        formData.append("file", file);
        
        response = await fetchApi<{ job_id: string; state: string }>("/jobs", {
          method: "POST",
          body: formData,
        });
      }

      router.push(`/jobs/${response.job_id}`);
    } catch (err: any) {
      if (err.status === 429) {
        setError("Daily rate limit exceeded. Please upgrade your tier or try again tomorrow.");
      } else {
        setError(err.message || "An error occurred during submission.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-4rem)] flex items-center justify-center p-4">
      <div className="w-full max-w-xl">
        <div className="text-center mb-10">
          <h1 className="text-3xl font-semibold tracking-tight text-neutral-900">New Analysis</h1>
          <p className="mt-2 text-sm text-neutral-500">
            Submit a repository or upload source code to begin the AI-driven analysis.
          </p>
        </div>

        <div className="bg-white/70 backdrop-blur-md rounded-2xl shadow-sm border border-neutral-200 overflow-hidden">
          <div className="flex border-b border-neutral-200">
            <button
              onClick={() => setActiveTab("github")}
              className={`flex-1 py-4 text-sm font-medium text-center transition-colors ${
                activeTab === "github"
                  ? "bg-white text-neutral-900 border-b-2 border-neutral-900"
                  : "bg-neutral-50 text-neutral-500 hover:text-neutral-700 hover:bg-neutral-100"
              }`}
            >
              <Github className="inline-block w-4 h-4 mr-2 mb-0.5" />
              GitHub Repository
            </button>
            <button
              onClick={() => setActiveTab("upload")}
              className={`flex-1 py-4 text-sm font-medium text-center transition-colors ${
                activeTab === "upload"
                  ? "bg-white text-neutral-900 border-b-2 border-neutral-900"
                  : "bg-neutral-50 text-neutral-500 hover:text-neutral-700 hover:bg-neutral-100"
              }`}
            >
              <Upload className="inline-block w-4 h-4 mr-2 mb-0.5" />
              File Upload
            </button>
          </div>

          <div className="p-8">
            <form onSubmit={handleSubmit} className="space-y-6">
              {activeTab === "github" ? (
                <div className="space-y-2">
                  <label htmlFor="repoUrl" className="block text-sm font-medium text-neutral-900">
                    Repository URL
                  </label>
                  <input
                    id="repoUrl"
                    type="url"
                    required
                    value={repoUrl}
                    onChange={(e) => setRepoUrl(e.target.value)}
                    placeholder="https://github.com/owner/repo"
                    className="block w-full rounded-lg border-0 py-2.5 text-neutral-900 shadow-sm ring-1 ring-inset ring-neutral-300 placeholder:text-neutral-400 focus:ring-2 focus:ring-inset focus:ring-neutral-900 sm:text-sm sm:leading-6"
                  />
                  <p className="text-xs text-neutral-500 mt-2">
                    Must be a public HTTPS GitHub repository URL.
                  </p>
                </div>
              ) : (
                <div className="space-y-2">
                  <label className="block text-sm font-medium text-neutral-900">
                    Upload Archive or File
                  </label>
                  <div className="mt-2 flex justify-center rounded-lg border border-dashed border-neutral-300 px-6 py-10 bg-neutral-50/50 transition-colors hover:bg-neutral-50">
                    <div className="text-center">
                      <Upload className="mx-auto h-12 w-12 text-neutral-300" aria-hidden="true" />
                      <div className="mt-4 flex text-sm leading-6 text-neutral-600 justify-center">
                        <label
                          htmlFor="file-upload"
                          className="relative cursor-pointer rounded-md bg-transparent font-semibold text-neutral-900 focus-within:outline-none focus-within:ring-2 focus-within:ring-neutral-900 focus-within:ring-offset-2 hover:text-neutral-700 transition-colors"
                        >
                          <span>Upload a file</span>
                          <input
                            id="file-upload"
                            name="file-upload"
                            type="file"
                            className="sr-only"
                            onChange={(e) => setFile(e.target.files?.[0] || null)}
                          />
                        </label>
                        <p className="pl-1">or drag and drop</p>
                      </div>
                      <p className="text-xs leading-5 text-neutral-500">ZIP up to 50MB</p>
                      {file && (
                        <p className="mt-2 text-sm font-medium text-neutral-900">
                          Selected: {file.name}
                        </p>
                      )}
                    </div>
                  </div>
                </div>
              )}

              {error && (
                <div className="flex items-center gap-2 text-sm text-red-600 bg-red-50 p-3 rounded-lg border border-red-100">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <p>{error}</p>
                </div>
              )}

              <button
                type="submit"
                disabled={isSubmitting || (activeTab === "github" ? !repoUrl : !file)}
                className="w-full flex justify-center py-2.5 px-4 border border-transparent rounded-lg shadow-sm text-sm font-medium text-white bg-neutral-900 hover:bg-neutral-800 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-neutral-900 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
              >
                {isSubmitting ? (
                  <>
                    <Loader2 className="w-5 h-5 mr-2 animate-spin" />
                    Submitting...
                  </>
                ) : (
                  "Start Analysis"
                )}
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
