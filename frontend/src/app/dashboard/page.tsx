"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import useSWR from "swr";
import { fetchApi, authService } from "@/lib/api";
import { PlusCircle, Search, Clock, CheckCircle2, AlertCircle, Loader2 } from "lucide-react";
import Link from "next/link";

interface Project {
  project_id: string;
  created_at: string;
  state: string;
  source_type: string;
}

interface ProjectListResponse {
  items: Project[];
}

const fetcher = (url: string) => fetchApi<ProjectListResponse>(url);

export default function DashboardPage() {
  const router = useRouter();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
    if (!authService.isAuthenticated()) {
      router.push("/login");
    }
  }, [router]);

  const { data, error, isLoading } = useSWR<ProjectListResponse>(
    mounted && authService.isAuthenticated() ? "/projects" : null,
    fetcher
  );

  if (!mounted) return null;

  return (
    <div className="min-h-[calc(100vh-4rem)] p-8">
      <div className="max-w-6xl mx-auto space-y-8">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
          <div>
            <h1 className="text-3xl font-semibold tracking-tight text-neutral-900">Projects</h1>
            <p className="text-neutral-500 mt-1">Manage and view your architectural analyses.</p>
          </div>
          <Link
            href="/submit"
            className="inline-flex items-center justify-center rounded-lg bg-neutral-900 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-neutral-800 focus:outline-none focus:ring-2 focus:ring-neutral-900 focus:ring-offset-2 transition-all"
          >
            <PlusCircle className="mr-2 h-4 w-4" />
            New Analysis
          </Link>
        </div>

        {/* Search & Filter Bar */}
        <div className="flex gap-4">
          <div className="relative flex-1 max-w-md">
            <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
              <Search className="h-4 w-4 text-neutral-400" />
            </div>
            <input
              type="text"
              placeholder="Search projects..."
              className="block w-full rounded-lg border-0 py-2 pl-10 text-neutral-900 ring-1 ring-inset ring-neutral-200 placeholder:text-neutral-400 focus:ring-2 focus:ring-inset focus:ring-neutral-900 sm:text-sm sm:leading-6 bg-white/50 backdrop-blur-sm transition-all"
            />
          </div>
        </div>

        {/* Project List */}
        <div className="rounded-xl border border-neutral-200 bg-white shadow-sm overflow-hidden">
          {isLoading && (
            <div className="flex items-center justify-center p-12">
              <Loader2 className="h-8 w-8 animate-spin text-neutral-400" />
            </div>
          )}
          
          {error && (
            <div className="p-12 text-center">
              <AlertCircle className="mx-auto h-8 w-8 text-red-500 mb-3" />
              <h3 className="text-sm font-medium text-red-800">Failed to load projects</h3>
              <p className="mt-1 text-sm text-red-600">{error.message}</p>
            </div>
          )}

          {data && data.items.length === 0 && (
            <div className="text-center py-16 px-4 sm:px-6 lg:px-8">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-neutral-100 mb-4">
                <Clock className="h-6 w-6 text-neutral-600" />
              </div>
              <h3 className="text-sm font-medium text-neutral-900">No projects yet</h3>
              <p className="mt-1 text-sm text-neutral-500">
                Get started by creating a new analysis project.
              </p>
              <div className="mt-6">
                <Link
                  href="/submit"
                  className="inline-flex items-center rounded-md bg-neutral-900 px-3 py-2 text-sm font-semibold text-white shadow-sm hover:bg-neutral-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-neutral-900 transition-colors"
                >
                  <PlusCircle className="mr-2 -ml-0.5 h-4 w-4" />
                  New Project
                </Link>
              </div>
            </div>
          )}

          {data && data.items.length > 0 && (
            <ul role="list" className="divide-y divide-neutral-100">
              {data.items.map((project) => (
                <li
                  key={project.project_id}
                  className="group relative flex justify-between gap-x-6 p-4 sm:p-6 hover:bg-neutral-50 transition-colors"
                >
                  <div className="flex min-w-0 gap-x-4 items-center">
                    <div className="h-10 w-10 flex-none rounded-lg bg-neutral-100 flex items-center justify-center border border-neutral-200">
                      {project.state === "completed" ? (
                        <CheckCircle2 className="h-5 w-5 text-neutral-700" />
                      ) : project.state === "failed" ? (
                        <AlertCircle className="h-5 w-5 text-red-500" />
                      ) : (
                        <Loader2 className="h-5 w-5 text-neutral-500 animate-spin" />
                      )}
                    </div>
                    <div className="min-w-0 flex-auto">
                      <p className="text-sm font-semibold leading-6 text-neutral-900">
                        <Link href={`/jobs/${project.project_id}`}>
                          <span className="absolute inset-x-0 -top-px bottom-0" />
                          Project {project.project_id.substring(0, 8)}
                        </Link>
                      </p>
                      <p className="mt-1 flex text-xs leading-5 text-neutral-500">
                        Source: {project.source_type}
                      </p>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-x-4">
                    <div className="hidden sm:flex sm:flex-col sm:items-end">
                      <p className="text-sm leading-6 text-neutral-900 capitalize">{project.state.replace("_", " ")}</p>
                      <p className="mt-1 text-xs leading-5 text-neutral-500">
                        {new Date(project.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
