"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import type { RunListItem } from "@/types";
import { formatDate } from "@/lib/utils";
import { BarChart3, Clock, CheckCircle2, XCircle, AlertCircle, ArrowLeft, Plus } from "lucide-react";

function StatusIcon({ status }: { status: string }) {
  if (status === "completed") return <CheckCircle2 className="w-4 h-4 text-emerald-400" />;
  if (status === "completed_with_warnings") return <AlertCircle className="w-4 h-4 text-amber-400" />;
  if (status === "failed") return <XCircle className="w-4 h-4 text-red-400" />;
  return <Clock className="w-4 h-4 text-blue-400 animate-pulse" />;
}

export default function HistoryPage() {
  const router = useRouter();
  const [runs, setRuns] = useState<RunListItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.listAllRuns()
      .then(setRuns)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-[#0a0f1e]">
      <header className="border-b border-white/6 bg-[#0a0f1e]/95 backdrop-blur-xl">
        <div className="max-w-4xl mx-auto px-6 py-5 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <button onClick={() => router.push("/")} className="text-slate-500 hover:text-slate-300 transition-colors">
              <ArrowLeft className="w-4 h-4" />
            </button>
            <div>
              <h1 className="text-white font-semibold">Analysis History</h1>
              <p className="text-slate-500 text-xs">All previous analysis runs</p>
            </div>
          </div>
          <button
            id="btn-new-analysis"
            onClick={() => router.push("/")}
            className="bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium px-4 py-2 rounded-lg flex items-center gap-2 transition-all"
          >
            <Plus className="w-4 h-4" /> New Analysis
          </button>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-6 py-8">
        {loading ? (
          <div className="space-y-3">
            {[1, 2, 3].map(i => (
              <div key={i} className="glass-card p-6 shimmer h-24 rounded-xl" />
            ))}
          </div>
        ) : runs.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-32 text-center">
            <div className="w-14 h-14 rounded-2xl bg-slate-800 border border-slate-700 flex items-center justify-center mb-5">
              <BarChart3 className="w-6 h-6 text-slate-600" />
            </div>
            <h2 className="text-white font-semibold mb-2">No analyses yet</h2>
            <p className="text-slate-500 text-sm mb-6">Start your first analysis to see results here.</p>
            <button onClick={() => router.push("/")} className="bg-blue-600 hover:bg-blue-500 text-white px-6 py-2.5 rounded-lg text-sm font-medium transition-all">
              Start Analysis
            </button>
          </div>
        ) : (
          <div className="space-y-3">
            {runs.map((run) => (
              <button
                key={run.id}
                onClick={() => router.push(`/dashboard/${run.business_id}/run/${run.id}`)}
                className="w-full glass-card p-5 hover:border-blue-500/20 transition-all duration-200 text-left group"
              >
                <div className="flex items-center gap-4">
                  <StatusIcon status={run.status} />
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-0.5">
                      <span className="text-white font-semibold text-sm group-hover:text-blue-300 transition-colors">{run.business_name}</span>
                      <span className={`text-xs px-2 py-0.5 rounded-full border ${
                        run.status === "completed" ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/25" :
                        run.status === "failed" ? "bg-red-500/10 text-red-400 border-red-500/25" :
                        run.status === "completed_with_warnings" ? "bg-amber-500/10 text-amber-400 border-amber-500/25" :
                        "bg-blue-500/10 text-blue-400 border-blue-500/25"
                      }`}>
                        {run.status === "completed" || run.status === "completed_with_warnings" ? "Complete" : run.status === "failed" ? "Failed" : run.status === "running" ? "Running" : "Queued"}
                      </span>
                    </div>
                    <div className="flex items-center gap-3 text-xs text-slate-500">
                      <span>{run.evidence_count} evidence items</span>
                      <span>·</span>
                      <span>{run.recommendation_count} recommendations</span>
                      <span>·</span>
                      <span>{formatDate(run.created_at)}</span>
                    </div>
                  </div>
                  <div className="text-right hidden sm:block">
                    <div className="text-slate-500 text-xs">{formatDate(run.created_at)}</div>
                    {run.completed_at && <div className="text-slate-600 text-xs">Finished {formatDate(run.completed_at)}</div>}
                  </div>
                </div>
              </button>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
