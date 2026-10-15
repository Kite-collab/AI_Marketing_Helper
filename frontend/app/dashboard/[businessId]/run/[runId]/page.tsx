"use client";

import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import type { Run, Business, CustomerIntelligence, Competitor, Opportunity, Recommendation } from "@/types";
import { formatDate, formatRelative, confidenceBadgeColor, statusColor, stageStatusIcon } from "@/lib/utils";
import {
  BarChart3, Brain, Users, TrendingUp, Target, BookOpen,
  CheckCircle2, AlertCircle, Clock, XCircle, ChevronRight,
  ArrowLeft, RefreshCw, Lightbulb, Shield
} from "lucide-react";

const STAGE_LABELS: Record<string, string> = {
  query_generation: "Query Generation",
  web_search: "Web Research",
  source_classification: "Source Classification",
  source_ranking: "Source Ranking",
  page_fetching: "Page Fetching",
  evidence_extraction: "Evidence Extraction",
  evidence_validation: "Evidence Validation",
  customer_intelligence: "Customer Intelligence",
  competitor_discovery: "Competitor Discovery",
  evidence_fusion: "Evidence Fusion",
  opportunity_detection: "Opportunity Detection",
  rag_retrieval: "Marketing Theory RAG",
  strategy_generation: "Strategy Generation",
  strategy_validation: "Strategy Validation",
  groq_explanation: "AI Explanations",
};

type Tab = "progress" | "customers" | "competitors" | "opportunities" | "recommendations";

export default function RunDashboard({ params }: { params: { businessId: string; runId: string } }) {
  const { businessId, runId } = params;
  const router = useRouter();

  const [run, setRun] = useState<Run | null>(null);
  const [business, setBusiness] = useState<Business | null>(null);
  const [ci, setCi] = useState<CustomerIntelligence | null>(null);
  const [competitors, setCompetitors] = useState<Competitor[]>([]);
  const [opportunities, setOpportunities] = useState<Opportunity[]>([]);
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [activeTab, setActiveTab] = useState<Tab>("progress");
  const [polling, setPolling] = useState(true);
  const [selectedRec, setSelectedRec] = useState<Recommendation | null>(null);

  const loadRunData = useCallback(async () => {
    try {
      const [runData, bizData] = await Promise.all([
        api.getRunStatus(runId),
        api.getBusiness(businessId),
      ]);
      setRun(runData);
      setBusiness(bizData);

      if (["completed", "completed_with_warnings", "failed"].includes(runData.status)) {
        setPolling(false);
        // Load all results
        const [ciData, compData, oppData, recData] = await Promise.all([
          api.getCustomerIntelligence(runId).catch(() => null),
          api.getCompetitors(runId).catch(() => []),
          api.getOpportunities(runId).catch(() => []),
          api.getRecommendations(runId).catch(() => []),
        ]);
        if (ciData) setCi(ciData);
        setCompetitors(compData);
        setOpportunities(oppData);
        setRecommendations(recData);
        if (recData.length > 0) setActiveTab("recommendations");
      }
    } catch (err) {
      console.error("Load error:", err);
    }
  }, [runId, businessId]);

  useEffect(() => {
    loadRunData();
  }, [loadRunData]);

  useEffect(() => {
    if (!polling) return;
    const interval = setInterval(loadRunData, 3000);
    return () => clearInterval(interval);
  }, [polling, loadRunData]);

  const isComplete = run && ["completed", "completed_with_warnings"].includes(run.status);
  const isFailed = run?.status === "failed";
  const isRunning = run && ["queued", "running"].includes(run.status);

  const completedStages = run?.stages.filter(s => s.status === "completed").length || 0;
  const totalStages = run?.stages.length || 15;
  const progress = Math.round((completedStages / totalStages) * 100);

  const tabs = [
    { id: "progress" as Tab, label: "Progress", icon: BarChart3 },
    { id: "recommendations" as Tab, label: `Next Moves ${recommendations.length > 0 ? `(${recommendations.length})` : ""}`, icon: Target },
    { id: "customers" as Tab, label: "Customers", icon: Users },
    { id: "competitors" as Tab, label: `Competitors ${competitors.length > 0 ? `(${competitors.length})` : ""}`, icon: TrendingUp },
    { id: "opportunities" as Tab, label: `Opportunities ${opportunities.length > 0 ? `(${opportunities.length})` : ""}`, icon: Lightbulb },
  ];

  return (
    <div className="min-h-screen bg-[#0a0f1e]">
      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-white/6 bg-[#0a0f1e]/95 backdrop-blur-xl">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <button onClick={() => router.push("/")} className="text-slate-500 hover:text-slate-300 transition-colors">
              <ArrowLeft className="w-4 h-4" />
            </button>
            <div>
              <div className="flex items-center gap-2.5">
                <h1 className="text-white font-semibold text-sm">{business?.name || "Loading..."}</h1>
                {run && (
                  <span className={`text-xs px-2 py-0.5 rounded-full border ${
                    isComplete ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30" :
                    isFailed ? "bg-red-500/15 text-red-400 border-red-500/30" :
                    "bg-blue-500/15 text-blue-400 border-blue-500/30"
                  }`}>
                    {run.status.replace("_", " ")}
                  </span>
                )}
              </div>
              <p className="text-slate-500 text-xs mt-0.5">
                {business?.industry} · {business?.location} · Run {runId.slice(0, 8)}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {isRunning && (
              <span className="flex items-center gap-1.5 text-blue-400 text-xs">
                <RefreshCw className="w-3 h-3 animate-spin" /> Analyzing...
              </span>
            )}
            {run && (
              <div className="text-right hidden sm:block">
                <div className="text-slate-500 text-xs">Started</div>
                <div className="text-slate-300 text-xs">{formatRelative(run.created_at)}</div>
              </div>
            )}
          </div>
        </div>

        {/* Tabs */}
        <div className="max-w-7xl mx-auto px-6 flex gap-1 pb-0">
          {tabs.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setActiveTab(id)}
              disabled={!isComplete && id !== "progress"}
              className={`flex items-center gap-1.5 px-4 py-2.5 text-xs font-medium rounded-t-lg border-b-2 transition-all ${
                activeTab === id
                  ? "text-blue-400 border-blue-500 bg-blue-500/5"
                  : "text-slate-500 border-transparent hover:text-slate-300 disabled:opacity-30 disabled:cursor-not-allowed"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {label}
            </button>
          ))}
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-8">
        {/* Stats bar */}
        {run && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-8">
            {[
              { label: "Queries", value: run.query_count },
              { label: "Sources", value: run.source_count },
              { label: "Evidence Items", value: run.evidence_count },
              { label: "Recommendations", value: run.recommendation_count },
            ].map(({ label, value }) => (
              <div key={label} className="glass-card p-4 text-center">
                <div className="text-2xl font-bold text-white">{value}</div>
                <div className="text-slate-500 text-xs mt-0.5">{label}</div>
              </div>
            ))}
          </div>
        )}

        {/* Tab Content */}
        {activeTab === "progress" && <ProgressTab run={run} progress={progress} isRunning={!!isRunning} isFailed={!!isFailed} />}
        {activeTab === "recommendations" && <RecommendationsTab recommendations={recommendations} isComplete={!!isComplete} onSelect={setSelectedRec} />}
        {activeTab === "customers" && <CustomersTab ci={ci} isComplete={!!isComplete} />}
        {activeTab === "competitors" && <CompetitorsTab competitors={competitors} isComplete={!!isComplete} />}
        {activeTab === "opportunities" && <OpportunitiesTab opportunities={opportunities} isComplete={!!isComplete} />}
      </main>

      {/* Recommendation Detail Modal */}
      {selectedRec && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={() => setSelectedRec(null)} />
          <div className="relative glass-card max-w-2xl w-full p-8 max-h-[80vh] overflow-y-auto">
            <button onClick={() => setSelectedRec(null)} className="absolute top-4 right-4 text-slate-500 hover:text-white transition-colors">✕</button>
            <div className="flex items-center gap-2 mb-4">
              <span className="text-xs px-2.5 py-1 rounded-full bg-blue-500/15 text-blue-400 border border-blue-500/25 uppercase tracking-wider">{selectedRec.category}</span>
              <span className={`text-xs px-2.5 py-1 rounded-full border ${confidenceBadgeColor(selectedRec.confidence_label)}`}>{selectedRec.confidence_label} confidence</span>
            </div>
            <h3 className="text-xl font-bold text-white mb-3">{selectedRec.title}</h3>
            {selectedRec.groq_explanation && (
              <div className="p-4 rounded-xl bg-blue-500/8 border border-blue-500/15 mb-4">
                <div className="flex items-center gap-2 text-blue-400 text-xs font-semibold mb-2"><Brain className="w-3.5 h-3.5" /> AI Explanation</div>
                <p className="text-slate-300 text-sm leading-relaxed">{selectedRec.groq_explanation}</p>
              </div>
            )}
            <div className="space-y-4">
              <div><div className="text-slate-500 text-xs uppercase tracking-wider mb-1.5">Recommended Action</div><p className="text-white text-sm leading-relaxed">{selectedRec.action}</p></div>
              <div><div className="text-slate-500 text-xs uppercase tracking-wider mb-1.5">Evidence-based Rationale</div><p className="text-slate-300 text-sm leading-relaxed">{selectedRec.rationale}</p></div>
              <div><div className="text-slate-500 text-xs uppercase tracking-wider mb-1.5">Goal Alignment</div><p className="text-slate-300 text-sm">{selectedRec.goal_alignment}</p></div>
              {selectedRec.marketing_theory_refs.length > 0 && (
                <div>
                  <div className="text-slate-500 text-xs uppercase tracking-wider mb-1.5">Marketing Theory</div>
                  {selectedRec.marketing_theory_refs.map((ref, i) => (
                    <div key={i} className="text-xs text-purple-300 bg-purple-500/10 border border-purple-500/20 rounded-lg px-3 py-2 mb-1.5 flex items-center gap-2">
                      <BookOpen className="w-3 h-3 shrink-0" />{ref}
                    </div>
                  ))}
                </div>
              )}
              <div className="p-3 rounded-lg bg-amber-500/8 border border-amber-500/20">
                <div className="text-amber-400 text-xs font-semibold mb-1">Limitations</div>
                <p className="text-slate-400 text-xs">{selectedRec.limitations}</p>
              </div>
              <div><div className="text-slate-500 text-xs uppercase tracking-wider mb-1.5">Evidence References ({selectedRec.supporting_evidence_ids.length})</div>
                <div className="flex flex-wrap gap-1.5">{selectedRec.supporting_evidence_ids.map(id => (
                  <span key={id} className="text-xs font-mono bg-slate-800 text-slate-400 px-2 py-1 rounded">{id.slice(0, 8)}</span>
                ))}</div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Sub-components ─────────────────────────────────────────────────────────────

function ProgressTab({ run, progress, isRunning, isFailed }: { run: Run | null; progress: number; isRunning: boolean; isFailed: boolean }) {
  if (!run) return <div className="text-slate-500 text-sm">Loading...</div>;
  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div className="lg:col-span-1 glass-card p-6">
        <h2 className="text-white font-semibold mb-1 text-sm">Overall Progress</h2>
        <p className="text-slate-500 text-xs mb-5">{isFailed ? "Analysis failed. See error below." : isRunning ? "Analysis in progress..." : "Analysis complete"}</p>
        <div className="relative w-32 h-32 mx-auto mb-5">
          <svg className="w-32 h-32 -rotate-90" viewBox="0 0 120 120">
            <circle cx="60" cy="60" r="50" fill="none" stroke="#1e293b" strokeWidth="8" />
            <circle cx="60" cy="60" r="50" fill="none" stroke={isFailed ? "#ef4444" : "#4a9eff"} strokeWidth="8"
              strokeDasharray={`${progress * 3.14} 314`} strokeLinecap="round" className="transition-all duration-500" />
          </svg>
          <div className="absolute inset-0 flex items-center justify-center">
            <span className={`text-2xl font-bold ${isFailed ? "text-red-400" : "text-white"}`}>{progress}%</span>
          </div>
        </div>
        {isFailed && run.error_message && (
          <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/25 text-red-300 text-xs">{run.error_message}</div>
        )}
      </div>
      <div className="lg:col-span-2 glass-card p-6">
        <h2 className="text-white font-semibold mb-4 text-sm">Pipeline Stages</h2>
        <div className="space-y-2">
          {run.stages.map((stage) => (
            <div key={stage.id} className="flex items-center gap-3">
              <span className={`w-5 h-5 flex items-center justify-center text-xs shrink-0 rounded-full border ${
                stage.status === "completed" ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30" :
                stage.status === "running" ? "bg-blue-500/15 text-blue-400 border-blue-500/30 animate-pulse" :
                stage.status === "failed" ? "bg-red-500/15 text-red-400 border-red-500/30" :
                stage.status === "skipped" ? "bg-slate-700 text-slate-500 border-slate-600" :
                "border-slate-700 text-slate-600"
              }`}>{stageStatusIcon(stage.status)}</span>
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between">
                  <span className={`text-xs ${stage.status === "running" ? "text-blue-300" : stage.status === "completed" ? "text-white" : "text-slate-500"}`}>
                    {STAGE_LABELS[stage.stage_name] || stage.stage_name}
                  </span>
                  {stage.duration_seconds && <span className="text-slate-600 text-xs">{stage.duration_seconds.toFixed(1)}s</span>}
                </div>
                {stage.message && <p className="text-slate-600 text-xs truncate">{stage.message}</p>}
                {stage.error_detail && <p className="text-red-400 text-xs truncate">{stage.error_detail}</p>}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function RecommendationsTab({ recommendations, isComplete, onSelect }: { recommendations: Recommendation[]; isComplete: boolean; onSelect: (r: Recommendation) => void }) {
  if (!isComplete) return <EmptyState icon={Target} text="Recommendations will appear when the analysis completes." />;
  if (!recommendations.length) return <EmptyState icon={Shield} text="No recommendations qualified based on available evidence. More data would improve this analysis." />;
  return (
    <div className="space-y-4">
      <div className="text-slate-500 text-xs mb-2">{recommendations.length} evidence-validated recommendation{recommendations.length !== 1 ? "s" : ""}</div>
      {recommendations.map((rec) => (
        <div key={rec.recommendation_id} className="glass-card p-6 hover:border-blue-500/20 transition-all duration-300 cursor-pointer group" onClick={() => onSelect(rec)}>
          <div className="flex items-start justify-between gap-4">
            <div className="flex-1">
              <div className="flex items-center gap-2 mb-2 flex-wrap">
                <span className="text-xs px-2.5 py-0.5 rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/20 uppercase tracking-wider">{rec.category}</span>
                <span className={`text-xs px-2.5 py-0.5 rounded-full border ${confidenceBadgeColor(rec.confidence_label)}`}>{rec.confidence_label}</span>
              </div>
              <h3 className="text-white font-semibold text-base mb-2 group-hover:text-blue-300 transition-colors">{rec.title}</h3>
              {rec.groq_explanation && <p className="text-slate-400 text-sm leading-relaxed line-clamp-2">{rec.groq_explanation}</p>}
              <div className="mt-3 flex items-center gap-4 text-xs text-slate-600">
                <span>{rec.supporting_evidence_ids.length} evidence items</span>
                {rec.marketing_theory_refs.length > 0 && <span className="text-purple-500">{rec.marketing_theory_refs.length} theory refs</span>}
              </div>
            </div>
            <ChevronRight className="w-4 h-4 text-slate-600 group-hover:text-blue-400 transition-colors shrink-0 mt-1" />
          </div>
        </div>
      ))}
    </div>
  );
}

function CustomersTab({ ci, isComplete }: { ci: CustomerIntelligence | null; isComplete: boolean }) {
  if (!isComplete) return <EmptyState icon={Users} text="Customer intelligence will appear when the analysis completes." />;
  if (!ci || ci.confidence_label === "insufficient") return <EmptyState icon={Users} text="Insufficient customer voice evidence found. This could mean the business has few online reviews, or they're behind paywalls." />;
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <CISection title="What Customers Like" items={ci.what_customers_like} color="emerald" />
      <CISection title="What Customers Dislike" items={ci.what_customers_dislike} color="red" />
      <CISection title="Frequently Mentioned" items={ci.frequently_mentioned} color="blue" />
      <CISection title="Customer Priorities" items={ci.customer_priorities} color="purple" />
      {ci.business_implications.length > 0 && (
        <div className="lg:col-span-2 glass-card p-6">
          <h3 className="text-white font-semibold text-sm mb-4">Business Implications</h3>
          {ci.business_implications.map((imp, i) => (
            <div key={i} className="flex gap-3 mb-3 last:mb-0">
              <div className="w-1 shrink-0 rounded-full bg-blue-500/40 mt-1" />
              <p className="text-slate-300 text-sm leading-relaxed">{imp}</p>
            </div>
          ))}
          <div className="mt-4 pt-4 border-t border-slate-800 text-slate-600 text-xs">
            Based on {ci.evidence_count} customer voice evidence items · Confidence: {ci.confidence_label}
          </div>
        </div>
      )}
    </div>
  );
}

function CISection({ title, items, color }: { title: string; items: string[]; color: string }) {
  const colorMap: Record<string, string> = {
    emerald: "text-emerald-400 bg-emerald-500/8 border-emerald-500/20",
    red: "text-red-400 bg-red-500/8 border-red-500/20",
    blue: "text-blue-400 bg-blue-500/8 border-blue-500/20",
    purple: "text-purple-400 bg-purple-500/8 border-purple-500/20",
  };
  if (!items || items.length === 0) return null;
  return (
    <div className="glass-card p-6">
      <h3 className="text-white font-semibold text-sm mb-4">{title}</h3>
      <div className="space-y-2">
        {items.map((item, i) => (
          <div key={i} className={`text-sm rounded-lg px-3 py-2 border ${colorMap[color] || colorMap.blue}`}>{item}</div>
        ))}
      </div>
    </div>
  );
}

function CompetitorsTab({ competitors, isComplete }: { competitors: Competitor[]; isComplete: boolean }) {
  if (!isComplete) return <EmptyState icon={TrendingUp} text="Competitor analysis will appear when the analysis completes." />;
  const confirmed = competitors.filter(c => c.confirmation_status === "confirmed");
  const plausible = competitors.filter(c => c.confirmation_status === "plausible");
  if (!competitors.length) return <EmptyState icon={TrendingUp} text="No competitors identified with sufficient evidence. Try adding known competitors in the business form." />;
  return (
    <div className="space-y-6">
      {confirmed.length > 0 && (
        <div>
          <h2 className="text-white font-semibold text-sm mb-3">Confirmed Competitors <span className="text-slate-600">({confirmed.length})</span></h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {confirmed.map(c => <CompetitorCard key={c.competitor_id} competitor={c} />)}
          </div>
        </div>
      )}
      {plausible.length > 0 && (
        <div>
          <h2 className="text-white font-semibold text-sm mb-3 flex items-center gap-2">
            Businesses to Watch <span className="text-slate-600">({plausible.length})</span>
            <span className="text-xs text-slate-600 font-normal">— Need more evidence to confirm</span>
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {plausible.map(c => <CompetitorCard key={c.competitor_id} competitor={c} />)}
          </div>
        </div>
      )}
    </div>
  );
}

function CompetitorCard({ competitor: c }: { competitor: Competitor }) {
  return (
    <div className="glass-card p-5">
      <div className="flex items-start justify-between mb-2">
        <h3 className="text-white font-semibold text-sm">{c.canonical_name}</h3>
        <span className={`text-xs px-2 py-0.5 rounded-full border ${c.confirmation_status === "confirmed" ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/25" : "bg-amber-500/15 text-amber-400 border-amber-500/25"}`}>
          {c.confirmation_status}
        </span>
      </div>
      {c.location && <p className="text-slate-500 text-xs mb-2">📍 {c.location}</p>}
      {c.aliases.length > 1 && <p className="text-slate-600 text-xs mb-2">Also known as: {c.aliases.slice(1).join(", ")}</p>}
      <div className="mt-3 pt-3 border-t border-slate-800 flex items-center justify-between">
        <span className="text-slate-600 text-xs">Relevance score</span>
        <div className="flex items-center gap-2">
          <div className="w-20 h-1.5 bg-slate-800 rounded-full overflow-hidden">
            <div className="h-full bg-blue-500 rounded-full" style={{ width: `${c.relevance_score * 100}%` }} />
          </div>
          <span className="text-slate-400 text-xs">{(c.relevance_score * 100).toFixed(0)}%</span>
        </div>
      </div>
    </div>
  );
}

function OpportunitiesTab({ opportunities, isComplete }: { opportunities: Opportunity[]; isComplete: boolean }) {
  if (!isComplete) return <EmptyState icon={Lightbulb} text="Market opportunities will appear when the analysis completes." />;
  if (!opportunities.length) return <EmptyState icon={Lightbulb} text="No defensible opportunities detected with current evidence. The system requires specific evidence patterns before surfacing opportunities." />;
  return (
    <div className="space-y-4">
      {opportunities.map((opp) => (
        <div key={opp.opportunity_id} className="glass-card p-6">
          <div className="flex items-center gap-2 mb-3 flex-wrap">
            <span className="text-xs px-2.5 py-0.5 rounded-full bg-purple-500/10 text-purple-400 border border-purple-500/20 uppercase tracking-wider">{opp.category}</span>
            <span className={`text-xs px-2.5 py-0.5 rounded-full border ${confidenceBadgeColor(opp.confidence_label)}`}>{opp.confidence_label}</span>
          </div>
          <h3 className="text-white font-semibold mb-2">{opp.title}</h3>
          <p className="text-slate-400 text-sm leading-relaxed mb-4">{opp.explanation}</p>
          {opp.suggested_actions.length > 0 && (
            <div>
              <div className="text-slate-600 text-xs uppercase tracking-wider mb-2">Suggested Next Steps</div>
              {opp.suggested_actions.map((action, i) => (
                <div key={i} className="flex items-start gap-2 text-slate-300 text-sm mb-1.5">
                  <span className="text-blue-500 mt-0.5">→</span> {action}
                </div>
              ))}
            </div>
          )}
          <div className="mt-4 pt-4 border-t border-slate-800">
            <p className="text-slate-600 text-xs italic">{opp.limitations}</p>
          </div>
        </div>
      ))}
    </div>
  );
}

function EmptyState({ icon: Icon, text }: { icon: React.ComponentType<{ className?: string }>; text: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-20 text-center">
      <div className="w-12 h-12 rounded-xl bg-slate-800 border border-slate-700 flex items-center justify-center mb-4">
        <Icon className="w-5 h-5 text-slate-600" />
      </div>
      <p className="text-slate-500 text-sm max-w-sm leading-relaxed">{text}</p>
    </div>
  );
}
