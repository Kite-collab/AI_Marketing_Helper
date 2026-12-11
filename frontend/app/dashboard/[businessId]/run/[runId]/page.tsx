"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import type {
  Run, Business, CustomerIntelligence, Competitor,
  Opportunity, Recommendation, Evidence,
} from "@/types";
import { formatDate } from "@/lib/utils";
import {
  BarChart3, Brain, Users, TrendingUp, Target, BookOpen,
  CheckCircle2, AlertCircle, XCircle, ChevronRight,
  ArrowLeft, RefreshCw, Lightbulb, Shield, ExternalLink,
  ChevronDown, ChevronUp, MapPin, Building2, Calendar,
  ThumbsUp, ThumbsDown, MessageSquare, Star, Info,
} from "lucide-react";

// ── Text helpers ─────────────────────────────────────────────────────────────

/** Strip Markdown artifacts for display */
function cleanText(text: string): string {
  if (!text) return "";
  return text
    .replace(/^#+\s*/gm, "")
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/\*(.*?)\*/g, "$1")
    .replace(/`(.*?)`/g, "$1")
    .replace(/\[(.*?)\]\(.*?\)/g, "$1")
    .replace(/^[-*]\s+/gm, "")
    .trim();
}

function humanizeCategory(cat: string): string {
  if (!cat) return "";
  return cat.toLowerCase().replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function extractDomain(url?: string): string | null {
  if (!url) return null;
  try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return null; }
}

function isValidUrl(s?: string): boolean {
  if (!s) return false;
  try { new URL(s); return true; } catch { return false; }
}

// ── Cross-business attribution filter ────────────────────────────────────────
//
// Purpose: Prevent customer insights that were clearly written about a *different*
// named business from appearing as feedback for the selected business.
//
// Design constraints (per product spec):
// - Frontend-only safeguard — does NOT modify backend data or evidence records.
// - Does NOT fabricate replacements for excluded items.
// - Does NOT exclude industry-wide research or competitor mentions in general context.
// - Only excludes claims that contain first-person customer language referencing a
//   *specific other business by name* (e.g. "I love shopping at Azpire Fashion Studio").
// - Uncertain cases are kept (false negatives are safer than false positives here).
// - Applied consistently to all businesses, not hardcoded for any one business.

/** Tokenise a business name into meaningful lowercase words (≥3 chars, non-stopwords). */
function nameTokens(name: string): Set<string> {
  // Generic words that appear in many business names and cannot discriminate one from another
  const STOP = new Set([
    // Articles / prepositions
    "the", "and", "for", "of", "in", "at", "a", "by", "to",
    // Legal suffixes
    "pvt", "ltd", "llp", "inc", "co", "corp", "group", "associates",
    // Generic business-type words — too common across business names to be discriminating
    "studio", "studios", "solutions", "services", "digital", "fashion",
    "boutique", "shop", "store", "mart", "hub", "zone", "point", "place",
    "center", "centre", "works", "labs", "lab", "tech", "technologies",
    "agency", "media", "creative", "design", "designs", "enterprise",
    "enterprises", "ventures", "global", "india", "private",
  ]);
  return new Set(
    name.toLowerCase()
      .replace(/[^a-z0-9\s]/g, " ")
      .split(/\s+/)
      .filter(w => w.length >= 3 && !STOP.has(w))
  );
}


/**
 * Returns true when the claim string appears to be a first-person customer review
 * that explicitly names a specific *other* business (not the target business).
 *
 * Detection strategy:
 * 1. Look for first-person sentiment phrases ("I love", "I hate", "I visited", etc.)
 *    followed by a business reference ("at X", "from X", "by X", "@X").
 * 2. Also look for possessive patterns ("<Business Name>'s service/food/products").
 * 3. Extract the candidate business name from the pattern.
 * 4. Compare candidate name tokens with target business tokens.
 *    If there is zero significant token overlap → the claim is about another business.
 * 5. If we cannot confidently identify a specific other business → keep the claim.
 */
function isCrossBusinessClaim(claim: string, targetBusinessName: string): boolean {
  const text = claim.toLowerCase();
  const targetTokens = nameTokens(targetBusinessName);

  // ── Pattern 1: "I [verb] [prep] <Business Name>" ─────────────────────────
  // e.g. "I love shopping at Azpire Fashion Studio"
  //      "I had dinner at The Blue Tokai Café"
  //      "Visited Nexora Digital Solutions and was impressed"
  const firstPersonPattern = /(?:i\s+(?:love|hate|visited|went|tried|ordered|shopped|bought|ate|had|found|saw|used|checked|recommend|prefer|enjoy|like)\s+(?:\w+\s+){0,3}(?:at|from|in|with|@)\s+)([a-z][a-z0-9\s&'.,-]{3,60}?)(?:\s*[.!?,;]|$)/gi;

  // ── Pattern 2: "shopping/dining/service at <Business Name>" ───────────────
  const actionAtPattern = /(?:shopping|dining|service|food|delivery|experience|visit)\s+(?:at|from|in|with)\s+([a-z][a-z0-9\s&'.,-]{3,60}?)(?:\s*[.!?,;]|$)/gi;

  // ── Pattern 3: "<Business Name>'s [noun]" ─────────────────────────────────
  // e.g. "Azpire Fashion Studio's collection is amazing"
  const possessivePattern = /([a-z][a-z0-9\s&'.]{3,50}?)'s\s+(?:staff|service|food|products|collection|quality|prices|team|menu|delivery|support|ambiance|design|website|app)\b/gi;

  for (const pattern of [firstPersonPattern, actionAtPattern, possessivePattern]) {
    let match: RegExpExecArray | null;
    // Reset lastIndex
    pattern.lastIndex = 0;
    while ((match = pattern.exec(text)) !== null) {
      const candidate = match[1].trim();
      if (!candidate || candidate.length < 4) continue;

      const candidateTokens = nameTokens(candidate);
      if (candidateTokens.size === 0) continue;

      // Calculate overlap between candidate tokens and target tokens
      const overlap = Array.from(candidateTokens).filter(tok => targetTokens.has(tok)).length;

      // If zero meaningful token overlap and candidate has ≥1 specific token
      // (generic words like "studio", "solutions" are already stripped by nameTokens stoplist,
      //  so any remaining token is a meaningful proper-name identifier)
      if (overlap === 0 && candidateTokens.size >= 1) {
        return true; // Clearly about a different named business
      }
    }
  }

  return false; // Cannot confidently attribute to another business → keep
}

export interface CIFilterResult {
  filtered: string[];
  excludedCount: number;
}

/** Strip scraped review-widget chrome (e.g. Report Copy, [email protected], Helpful counts) from customer quotes. */
function cleanCustomerInsight(raw: string): string {
  let s = cleanText(raw).replace(/\s+/g, " ").trim();
  if (!s) return "";

  const hadChrome =
    /\b(?:report\s+copy|write\s+a\s+comment|found\s+this\s+helpful|\[email\s+protected\])\b/i.test(s);

  s = s.replace(/\[email\s+protected\]/gi, " ");

  if (/\breport\s+copy\b/i.test(s)) {
    const parts = s.split(/\breport\s+copy\b/i);
    s = (parts[parts.length - 1] ?? "").trim();
  }

  s = s.replace(
    /^(?:Helpful\s+\d+\s+other\s+people\s+found\s+this\s+review\s+helpful\s*|\d+\s+other\s+people\s+found\s+this\s+review\s+helpful\s*|\d+\s+found\s+this\s+helpful\s*|Found\s+this\s+helpful\??\s*|Helpful\s+(?=Found\s+this\s+helpful|\d+\s+other|\d+\s+found|$)|Helpful\s*$|Write\s+a\s+comment\s*)+/i,
    ""
  ).trim();

  if (hadChrome) {
    s = s
      .replace(
        /^(?:[A-Z]\s+)?[A-Za-z0-9_.*@-]+\s+from\s+[A-Za-z][A-Za-z\s,.-]{1,40}?\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}\s*/i,
        ""
      )
      .replace(/\s+Address:\s*.*$/i, "")
      .replace(/(?<=[a-z]{2})\s+[A-Z]$/, "")
      .trim();
  }

  return s
    .replace(/^(?:(?:Read|See|Show)\s+more\s*(?:\[\.\.\.\]|…|\.\.\.)?\s*|\[\.\.\.\]\s*)+/i, "")
    .replace(/\s+/g, " ")
    .trim();
}

function isNoiseCustomerInsight(text: string): boolean {
  if (!text) return true;
  const lower = text.toLowerCase();
  if (
    /found this helpful|other people found this review helpful|file a complaint|submit a complaint|write a comment|write a review|rank\s*#\s*\d+/i.test(
      lower
    )
  ) {
    return true;
  }
  if (/\b\d+\s+complaints?\b/i.test(lower) && /\bpvt\s+ltd|submit|rank\b/i.test(lower)) {
    return true;
  }
  const hasFeedbackWord = /\b(?:food|taste|momo|coffee|tea|quality|fresh|stale|cold|staff|service|rude|polite|slow|fast|delay|late|wait|price|cost|dirty|bad|worst|poor|good|great|best|love|delicious|tasty|ambience|atmosphere|product)\b/i.test(
    lower
  );
  if (
    /^(?:[A-Z]\s+)?[A-Za-z0-9_.*@-]+(?:\s+[A-Za-z0-9_.*@-]+){0,3}\s+from\s+[A-Za-z][A-Za-z\s,.-]{1,40}[,.]?$/.test(
      text
    ) &&
    !hasFeedbackWord
  ) {
    return true;
  }
  if (/\b(?:registered|filed|lodged)\s+(?:this\s+|a\s+|the\s+)?complaint\b/i.test(lower) && !hasFeedbackWord) {
    return true;
  }
  return false;
}

/** Apply UI-noise cleanup and cross-business attribution filter to a CI string array. */
function applyAttributionFilter(items: string[], businessName: string): CIFilterResult {
  let excludedCount = 0;
  const filtered: string[] = [];
  for (const raw of items) {
    const item = cleanCustomerInsight(raw);
    if (!item || isNoiseCustomerInsight(item)) continue;
    if (businessName && isCrossBusinessClaim(item, businessName)) {
      excludedCount++;
      continue;
    }
    filtered.push(item);
  }
  return { filtered, excludedCount };
}

// ── Pipeline stage groups ─────────────────────────────────────────────────────

const PROGRESS_GROUPS = [
  { label: "Understanding your business", stageKeys: ["query_generation"] },
  { label: "Researching the market", stageKeys: ["web_search", "source_classification", "source_ranking", "page_fetching"] },
  { label: "Analysing customer insights", stageKeys: ["evidence_extraction", "evidence_validation", "customer_intelligence"] },
  { label: "Evaluating competitors", stageKeys: ["competitor_discovery", "evidence_fusion", "opportunity_detection"] },
  { label: "Preparing recommendations", stageKeys: ["rag_retrieval", "strategy_generation", "strategy_validation", "groq_explanation"] },
];

const FSLABELS: Record<string, string> = {
  query_generation: "Understanding your business",
  web_search: "Researching the market",
  source_classification: "Evaluating sources",
  source_ranking: "Prioritising evidence",
  page_fetching: "Reading market signals",
  evidence_extraction: "Analysing customer insights",
  evidence_validation: "Validating findings",
  customer_intelligence: "Building customer profile",
  competitor_discovery: "Evaluating competitors",
  evidence_fusion: "Synthesising evidence",
  opportunity_detection: "Identifying opportunities",
  rag_retrieval: "Applying marketing theory",
  strategy_generation: "Generating recommendations",
  strategy_validation: "Validating recommendations",
  groq_explanation: "Preparing explanations",
};

type Tab = "overview" | "recommendations" | "customers" | "competitors" | "opportunities";

// ── Main component ────────────────────────────────────────────────────────────

export default function RunDashboard({ params }: { params: { businessId: string; runId: string } }) {
  const { businessId, runId } = params;
  const router = useRouter();

  const [run, setRun] = useState<Run | null>(null);
  const [business, setBusiness] = useState<Business | null>(null);
  const [ci, setCi] = useState<CustomerIntelligence | null>(null);
  const [competitors, setCompetitors] = useState<Competitor[]>([]);
  const [opportunities, setOpportunities] = useState<Opportunity[]>([]);
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [runSummary, setRunSummary] = useState<Record<string, unknown> | null>(null);
  const [activeTab, setActiveTab] = useState<Tab>("overview");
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
        const [ciData, compData, oppData, recData, evData, sumData] = await Promise.all([
          api.getCustomerIntelligence(runId).catch(() => null),
          api.getCompetitors(runId).catch(() => []),
          api.getOpportunities(runId).catch(() => []),
          api.getRecommendations(runId).catch(() => []),
          api.getEvidence(runId).catch(() => []),
          api.getRunSummary(runId).catch(() => null),
        ]);
        if (ciData) setCi(ciData);
        setCompetitors(compData);
        setOpportunities(oppData);
        setRecommendations(recData);
        setEvidence(evData);
        if (sumData) setRunSummary(sumData);
        if (recData.length > 0) setActiveTab("recommendations");
      }
    } catch (err) {
      console.error("Load error:", err);
    }
  }, [runId, businessId]);

  useEffect(() => { loadRunData(); }, [loadRunData]);
  useEffect(() => {
    if (!polling) return;
    const iv = setInterval(loadRunData, 3000);
    return () => clearInterval(iv);
  }, [polling, loadRunData]);

  const isComplete = run && ["completed", "completed_with_warnings"].includes(run.status);
  const isFailed = run?.status === "failed";
  const isRunning = run && ["queued", "running"].includes(run.status);
  const completedStages = run?.stages.filter(s => s.status === "completed" || s.status === "skipped").length ?? 0;
  const totalStages = run?.stages.length || 15;
  const progress = Math.round((completedStages / totalStages) * 100);
  const evidenceMap = new Map<string, Evidence>(evidence.map(e => [e.id, e]));
  const validComps = competitors.filter(c => c.confirmation_status !== "rejected");

  const tabs = [
    { id: "overview" as Tab, label: "Overview", icon: BarChart3 },
    { id: "recommendations" as Tab, label: `Next Moves${recommendations.length > 0 ? ` (${recommendations.length})` : ""}`, icon: Target },
    { id: "customers" as Tab, label: "Customers", icon: Users },
    { id: "competitors" as Tab, label: `Competitors${validComps.length > 0 ? ` (${validComps.length})` : ""}`, icon: TrendingUp },
    { id: "opportunities" as Tab, label: `Opportunities${opportunities.length > 0 ? ` (${opportunities.length})` : ""}`, icon: Lightbulb },
  ];

  return (
    <div className="min-h-screen bg-[#0a0f1e]">
      {/* Sticky header */}
      <header className="sticky top-0 z-30 border-b border-white/6 bg-[#0a0f1e]/95 backdrop-blur-xl">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="py-3.5 flex items-center justify-between gap-4">
            <div className="flex items-center gap-3 min-w-0">
              <button onClick={() => router.push("/")} className="text-slate-500 hover:text-slate-300 transition-colors flex-shrink-0 p-1 -ml-1" aria-label="Back to home">
                <ArrowLeft className="w-4 h-4" />
              </button>
              <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <h1 className="text-white font-semibold text-sm leading-tight truncate">{business?.name ?? "Loading…"}</h1>
                  {run && <StatusBadge status={run.status} />}
                </div>
                {business && (
                  <p className="text-slate-500 text-xs mt-0.5 flex items-center gap-1.5 flex-wrap">
                    <span>{humanizeCategory(business.industry)}</span>
                    {business.location && <><span className="text-slate-700">·</span><span className="flex items-center gap-0.5"><MapPin className="w-2.5 h-2.5" />{business.location}</span></>}

                  </p>
                )}
              </div>
            </div>
            <div className="flex items-center gap-2 flex-shrink-0">
              {isRunning && <span className="flex items-center gap-1.5 text-blue-400 text-xs"><RefreshCw className="w-3 h-3 animate-spin" /><span className="hidden sm:inline">Analysing…</span></span>}
              <button onClick={() => router.push("/history")} className="text-slate-500 hover:text-slate-300 text-xs transition-colors px-2 py-1 rounded hover:bg-white/5">History</button>
            </div>
          </div>
          {/* Tabs */}
          <div className="flex gap-0.5 overflow-x-auto">
            {tabs.map(({ id, label, icon: Icon }) => (
              <button key={id} onClick={() => setActiveTab(id)}
                disabled={!isComplete && !isFailed && id !== "overview"}
                className={`flex items-center gap-1.5 px-3.5 py-2.5 text-xs font-medium rounded-t-lg border-b-2 transition-all whitespace-nowrap flex-shrink-0 ${activeTab === id ? "text-blue-400 border-blue-500 bg-blue-500/5" : "text-slate-500 border-transparent hover:text-slate-300 disabled:opacity-30 disabled:cursor-not-allowed"
                  }`}>
                <Icon className="w-3.5 h-3.5" />{label}
              </button>
            ))}
          </div>
        </div>
      </header>

      {/* Main */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-6 sm:py-8">
        {activeTab === "overview" && (
          <OverviewTab run={run} progress={progress} isRunning={!!isRunning} isFailed={!!isFailed}
            isComplete={!!isComplete} runSummary={runSummary} ci={ci} competitors={competitors}
            opportunities={opportunities} recommendations={recommendations} onTabChange={setActiveTab}
            businessName={business?.name ?? ""} />
        )}
        {activeTab === "recommendations" && <RecommendationsTab recommendations={recommendations} isComplete={!!isComplete} onSelect={setSelectedRec} />}
        {activeTab === "customers" && <CustomersTab ci={ci} isComplete={!!isComplete} businessName={business?.name ?? ""} />}
        {activeTab === "competitors" && <CompetitorsTab competitors={competitors} isComplete={!!isComplete} />}
        {activeTab === "opportunities" && <OpportunitiesTab opportunities={opportunities} isComplete={!!isComplete} />}
      </main>

      {selectedRec && <RecDrawer rec={selectedRec} evidenceMap={evidenceMap} onClose={() => setSelectedRec(null)} />}
    </div>
  );
}

// ── StatusBadge ───────────────────────────────────────────────────────────────

function StatusBadge({ status }: { status: Run["status"] }) {
  const styles: Record<Run["status"], string> = {
    completed: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
    completed_with_warnings: "bg-amber-500/15 text-amber-400 border-amber-500/30",
    failed: "bg-red-500/15 text-red-400 border-red-500/30",
    running: "bg-blue-500/15 text-blue-400 border-blue-500/30",
    queued: "bg-slate-500/15 text-slate-400 border-slate-500/30",
    cancelled: "bg-slate-500/15 text-slate-400 border-slate-500/30",
  };
  const labels: Record<Run["status"], string> = {
    completed: "Complete", completed_with_warnings: "Complete",
    failed: "Failed", running: "Running", queued: "Queued", cancelled: "Cancelled",
  };
  return <span className={`text-xs px-2 py-0.5 rounded-full border flex-shrink-0 ${styles[status]}`}>{labels[status]}</span>;
}

// ── OverviewTab ───────────────────────────────────────────────────────────────

function OverviewTab({ run, progress, isRunning, isFailed, isComplete, runSummary, ci, competitors, opportunities, recommendations, onTabChange, businessName }: {
  run: Run | null; progress: number; isRunning: boolean; isFailed: boolean; isComplete: boolean;
  runSummary: Record<string, unknown> | null; ci: CustomerIntelligence | null; competitors: Competitor[];
  opportunities: Opportunity[]; recommendations: Recommendation[]; onTabChange: (t: Tab) => void;
  businessName: string;
}) {
  const [showDiag, setShowDiag] = useState(false);

  if (!run) return (
    <div className="flex items-center justify-center py-24">
      <div className="flex items-center gap-2 text-slate-500 text-sm"><RefreshCw className="w-4 h-4 animate-spin" />Loading analysis…</div>
    </div>
  );

  // Running / queued
  if (isRunning || (!isComplete && !isFailed)) {
    const stages = run.stages ?? [];
    return (
      <div className="max-w-lg mx-auto py-12">
        <div className="glass-card p-8 text-center">
          <div className="relative w-28 h-28 mx-auto mb-6">
            <svg className="w-28 h-28 -rotate-90" viewBox="0 0 120 120">
              <circle cx="60" cy="60" r="50" fill="none" stroke="#1e293b" strokeWidth="8" />
              <circle cx="60" cy="60" r="50" fill="none" stroke="#4a9eff" strokeWidth="8"
                strokeDasharray={`${progress * 3.14} 314`} strokeLinecap="round" className="transition-all duration-700" />
            </svg>
            <div className="absolute inset-0 flex items-center justify-center">
              <span className="text-xl font-bold text-white">{progress}%</span>
            </div>
          </div>
          <h2 className="text-white font-semibold text-base mb-1">Analysing your market…</h2>
          <p className="text-slate-500 text-sm mb-8">This typically takes 2–3 minutes. Results are saved automatically.</p>
          <div className="space-y-3 text-left">
            {PROGRESS_GROUPS.map((group) => {
              const gs = stages.filter(s => group.stageKeys.includes(s.stage_name));
              const allDone = gs.length > 0 && gs.every(s => s.status === "completed" || s.status === "skipped");
              const anyRunning = gs.some(s => s.status === "running");
              const anyFailed = gs.some(s => s.status === "failed");
              return (
                <div key={group.label} className="flex items-center gap-3">
                  {allDone ? (
                    <span className="w-5 h-5 rounded-full bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center text-emerald-400 text-xs">✓</span>
                  ) : anyRunning ? (
                    <span className="w-5 h-5 rounded-full bg-blue-500/15 border border-blue-500/30 flex items-center justify-center">
                      <RefreshCw className="w-3 h-3 text-blue-400 animate-spin" />
                    </span>
                  ) : anyFailed ? (
                    <span className="w-5 h-5 rounded-full bg-red-500/15 border border-red-500/30 flex items-center justify-center text-red-400 text-xs">×</span>
                  ) : (
                    <span className="w-5 h-5 rounded-full border border-slate-700 bg-slate-800 flex items-center justify-center">
                      <span className="w-1.5 h-1.5 rounded-full bg-slate-700" />
                    </span>
                  )}
                  <span className={`text-sm ${allDone ? "text-white" : anyRunning ? "text-blue-300" : "text-slate-600"}`}>{group.label}</span>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    );
  }

  // Failed
  if (isFailed) return (
    <div className="max-w-lg mx-auto py-12">
      <div className="glass-card p-8 text-center">
        <div className="w-14 h-14 rounded-2xl bg-red-500/10 border border-red-500/20 flex items-center justify-center mx-auto mb-4">
          <XCircle className="w-6 h-6 text-red-400" />
        </div>
        <h2 className="text-white font-semibold text-base mb-2">Analysis failed</h2>
        <p className="text-slate-400 text-sm mb-4">The analysis could not be completed.</p>
        {run.error_message && <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/25 text-red-300 text-xs text-left mb-4">{run.error_message}</div>}
        <button onClick={() => { window.location.href = "/"; }} className="bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium px-5 py-2 rounded-lg transition-all">
          Start New Analysis
        </button>
      </div>
    </div>
  );

  // Complete summary
  const confirmedComps = competitors.filter(c => c.confirmation_status === "confirmed");
  const plausibleComps = competitors.filter(c => c.confirmation_status === "plausible");
  const topRecs = recommendations.slice(0, 2);
  return (
    <div className="space-y-6">
      {/* Stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {[
          { label: "Sources reviewed", value: run.source_count ?? 0, sub: `${run.evidence_count ?? 0} evidence items` },
          { label: "Recommendations", value: run.recommendation_count ?? 0, sub: "validated by evidence" },
          { label: "Competitors found", value: confirmedComps.length + plausibleComps.length, sub: `${confirmedComps.length} confirmed` },
          { label: "Opportunities", value: opportunities.length, sub: "market gaps detected" },
        ].map(({ label, value, sub }) => (
          <div key={label} className="glass-card p-4 text-center">
            <div className="text-2xl font-bold text-white">{value}</div>
            <div className="text-slate-400 text-xs mt-0.5 font-medium">{label}</div>
            <div className="text-slate-600 text-xs mt-0.5">{sub}</div>
          </div>
        ))}
      </div>

      {/* Top recs */}
      {topRecs.length > 0 && (
        <div className="glass-card p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-white font-semibold text-sm flex items-center gap-2"><Target className="w-4 h-4 text-blue-400" />Top Recommendations</h2>
            <button onClick={() => onTabChange("recommendations")} className="text-blue-400 hover:text-blue-300 text-xs transition-colors flex items-center gap-1">View all <ChevronRight className="w-3 h-3" /></button>
          </div>
          <div className="space-y-3">
            {topRecs.map((rec) => (
              <div key={rec.recommendation_id} className="flex items-start gap-3 p-3 rounded-lg bg-white/3 border border-white/5">
                <div className="min-w-0">
                  <p className="text-white text-sm font-medium leading-snug">{rec.title}</p>
                  <p className="text-slate-500 text-xs mt-0.5">{humanizeCategory(rec.category)}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Customer snippet — attribution-filtered */}
      {ci && ci.confidence_label !== "insufficient" && (() => {
        const bizName = businessName;
        const filteredLikes = applyAttributionFilter(ci.what_customers_like, bizName).filtered;
        const filteredDislikes = applyAttributionFilter(ci.what_customers_dislike, bizName).filtered;
        if (filteredLikes.length === 0 && filteredDislikes.length === 0) return null;
        return (
          <div className="glass-card p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-white font-semibold text-sm flex items-center gap-2"><Users className="w-4 h-4 text-purple-400" />Customer Insights</h2>
              <button onClick={() => onTabChange("customers")} className="text-blue-400 hover:text-blue-300 text-xs transition-colors flex items-center gap-1">Full analysis <ChevronRight className="w-3 h-3" /></button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {filteredLikes.slice(0, 2).map((item, i) => (
                <div key={i} className="flex items-start gap-2 text-sm text-slate-300 bg-emerald-500/5 border border-emerald-500/15 rounded-lg px-3 py-2.5">
                  <ThumbsUp className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0 mt-0.5" /><span>{cleanText(item)}</span>
                </div>
              ))}
              {filteredDislikes.slice(0, 2).map((item, i) => (
                <div key={i} className="flex items-start gap-2 text-sm text-slate-300 bg-red-500/5 border border-red-500/15 rounded-lg px-3 py-2.5">
                  <ThumbsDown className="w-3.5 h-3.5 text-red-400 flex-shrink-0 mt-0.5" /><span>{cleanText(item)}</span>
                </div>
              ))}
            </div>
          </div>
        );
      })()}

      {/* Warnings */}
      {run.status === "completed_with_warnings" && Array.isArray(runSummary?.warnings) && (runSummary.warnings as string[]).length > 0 && (
        <div className="p-4 rounded-xl bg-amber-500/8 border border-amber-500/20">
          <div className="flex items-center gap-2 text-amber-400 text-xs font-semibold mb-2"><AlertCircle className="w-3.5 h-3.5" />Analysis completed with notes</div>
          <ul className="space-y-1">{(runSummary.warnings as string[]).map((w, i) => <li key={i} className="text-slate-400 text-xs">{w}</li>)}</ul>
        </div>
      )}

      {/* Diagnostics toggle */}
      <div>
        <button onClick={() => setShowDiag(v => !v)} className="flex items-center gap-2 text-slate-600 hover:text-slate-400 text-xs transition-colors">
          {showDiag ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}Technical diagnostics
        </button>
        {showDiag && (
          <div className="mt-3 glass-card p-5">
            <h3 className="text-slate-500 text-xs font-semibold uppercase tracking-wider mb-3">Pipeline Stages</h3>
            <div className="space-y-1.5">
              {run.stages.map((stage) => (
                <div key={stage.id} className="flex items-center gap-2.5">
                  <span className={`w-4 h-4 flex items-center justify-center text-xs flex-shrink-0 rounded-full border ${stage.status === "completed" ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/30" :
                    stage.status === "running" ? "bg-blue-500/15 text-blue-400 border-blue-500/30 animate-pulse" :
                      stage.status === "failed" ? "bg-red-500/15 text-red-400 border-red-500/30" :
                        stage.status === "skipped" ? "bg-slate-700 text-slate-500 border-slate-600" :
                          "border-slate-700 text-slate-600"
                    }`}>
                    {stage.status === "completed" ? "✓" : stage.status === "failed" ? "×" : stage.status === "skipped" ? "⊘" : stage.status === "running" ? "⟳" : "○"}
                  </span>
                  <span className={`text-xs flex-1 ${stage.status === "completed" ? "text-slate-400" : stage.status === "running" ? "text-blue-300" : "text-slate-600"}`}>
                    {FSLABELS[stage.stage_name] ?? stage.stage_name}
                  </span>
                  {stage.duration_seconds != null && <span className="text-slate-700 text-xs">{stage.duration_seconds.toFixed(1)}s</span>}
                </div>
              ))}
            </div>
            <div className="mt-3 pt-3 border-t border-slate-800 text-slate-700 text-xs">
              Run ID: <span className="font-mono">{run.id}</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// ── RecommendationsTab ────────────────────────────────────────────────────────

function RecommendationsTab({ recommendations, isComplete, onSelect }: {
  recommendations: Recommendation[]; isComplete: boolean; onSelect: (r: Recommendation) => void;
}) {
  if (!isComplete) return <EmptyState icon={Target} text="Recommendations will appear when the analysis completes." />;
  if (!recommendations.length) return <EmptyState icon={Shield} text="No recommendations qualified based on available evidence. More data sources would improve this analysis." />;
  return (
    <div className="space-y-3">
      <p className="text-slate-500 text-xs">{recommendations.length} evidence-validated recommendation{recommendations.length !== 1 ? "s" : ""} · Click any card to see full details</p>
      {recommendations.map((rec) => (
        <button key={rec.recommendation_id} onClick={() => onSelect(rec)}
          className="w-full glass-card p-5 hover:border-blue-500/20 transition-all duration-200 cursor-pointer group text-left">
          <div className="flex items-start justify-between gap-4">
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-2 flex-wrap">
                <span className="text-xs px-2.5 py-0.5 rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/20">{humanizeCategory(rec.category)}</span>
              </div>
              <h3 className="text-white font-semibold text-sm sm:text-base mb-2 group-hover:text-blue-300 transition-colors leading-snug">{rec.title}</h3>
              {rec.groq_explanation && <p className="text-slate-400 text-sm leading-relaxed line-clamp-2">{cleanText(rec.groq_explanation)}</p>}
              <div className="mt-3 flex items-center gap-4 text-xs text-slate-600">
                {rec.supporting_evidence_ids.length > 0 && <span>{rec.supporting_evidence_ids.length} supporting sources</span>}
                {rec.marketing_theory_refs.length > 0 && <span className="text-purple-500/80">{rec.marketing_theory_refs.length} theory ref{rec.marketing_theory_refs.length !== 1 ? "s" : ""}</span>}
              </div>
            </div>
            <ChevronRight className="w-4 h-4 text-slate-600 group-hover:text-blue-400 transition-colors flex-shrink-0 mt-1" />
          </div>
        </button>
      ))}
    </div>
  );
}

// ── RecDrawer ─────────────────────────────────────────────────────────────────

function RecDrawer({ rec, evidenceMap, onClose }: {
  rec: Recommendation; evidenceMap: Map<string, Evidence>; onClose: () => void;
}) {
  const [showAllEv, setShowAllEv] = useState(false);
  const [showTheoryNote, setShowTheoryNote] = useState(false);
  const drawerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const h = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", h);
    return () => document.removeEventListener("keydown", h);
  }, [onClose]);

  const resolvedEv = rec.supporting_evidence_ids
    .map(id => evidenceMap.get(id))
    .filter((e): e is Evidence => !!e && e.validation_status !== "invalid");
  const visibleEv = showAllEv ? resolvedEv : resolvedEv.slice(0, 3);

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />
      <div ref={drawerRef}
        className="relative w-full sm:max-w-2xl max-h-[92vh] sm:max-h-[85vh] overflow-y-auto rounded-t-2xl sm:rounded-2xl"
        style={{ background: "rgba(10,15,30,0.98)", border: "1px solid rgba(255,255,255,0.08)" }}>
        {/* Drawer header */}
        <div className="sticky top-0 px-6 pt-5 pb-4 border-b border-white/6" style={{ background: "rgba(10,15,30,0.98)" }}>
          <button onClick={onClose} className="absolute top-4 right-4 text-slate-500 hover:text-white transition-colors text-lg leading-none" aria-label="Close">×</button>
          <div className="flex items-center gap-2 mb-3 flex-wrap pr-6">
            <span className="text-xs px-2.5 py-1 rounded-full bg-blue-500/15 text-blue-400 border border-blue-500/25">{humanizeCategory(rec.category)}</span>
          </div>
          <h3 className="text-white font-bold text-base sm:text-lg leading-snug pr-6">{rec.title}</h3>
        </div>
        <div className="p-6 space-y-5">
          {rec.groq_explanation && (
            <div className="p-4 rounded-xl bg-blue-500/8 border border-blue-500/15">
              <div className="flex items-center gap-2 text-blue-400 text-xs font-semibold mb-2"><Brain className="w-3.5 h-3.5" />AI Explanation</div>
              <p className="text-slate-300 text-sm leading-relaxed">{cleanText(rec.groq_explanation)}</p>
            </div>
          )}
          <Sec label="Recommended Action"><p className="text-white text-sm leading-relaxed">{cleanText(rec.action)}</p></Sec>
          <Sec label="Evidence-Based Rationale"><p className="text-slate-300 text-sm leading-relaxed">{cleanText(rec.rationale)}</p></Sec>
          <Sec label="Goal Alignment"><p className="text-slate-300 text-sm leading-relaxed">{cleanText(rec.goal_alignment)}</p></Sec>
          {rec.marketing_theory_refs.length > 0 && (
            <Sec label="Marketing Theory">
              <div className="space-y-2">
                {rec.marketing_theory_refs.map((ref, i) => (
                  <div key={i} className="flex items-start gap-2.5 p-3 rounded-lg bg-purple-500/8 border border-purple-500/20">
                    <BookOpen className="w-3.5 h-3.5 text-purple-400 flex-shrink-0 mt-0.5" />
                    <p className="text-purple-200 text-xs leading-relaxed">{cleanText(ref)}</p>
                  </div>
                ))}
                <button onClick={() => setShowTheoryNote(v => !v)} className="text-slate-600 hover:text-slate-400 text-xs flex items-center gap-1 transition-colors">
                  {showTheoryNote ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}{showTheoryNote ? "Hide note" : "About these references"}
                </button>
                {showTheoryNote && <p className="text-slate-600 text-xs leading-relaxed">Retrieved from the Kotler &amp; Keller marketing textbook using semantic search. These provide academic grounding, not a prediction of outcomes.</p>}
              </div>
            </Sec>
          )}
          <div className="p-3 rounded-lg bg-amber-500/8 border border-amber-500/20">
            <div className="text-amber-400 text-xs font-semibold mb-1.5 flex items-center gap-1.5"><Info className="w-3 h-3" />Limitations</div>
            <p className="text-slate-400 text-xs leading-relaxed">{cleanText(rec.limitations)}</p>
          </div>
          {rec.supporting_evidence_ids.length > 0 && (
            <Sec label={`Supporting evidence (${rec.supporting_evidence_ids.length})`}>
              {resolvedEv.length === 0 ? (
                <p className="text-slate-600 text-xs">Evidence details not available in this view.</p>
              ) : (
                <div className="space-y-2">
                  {visibleEv.map((ev) => <EvidenceRow key={ev.id} evidence={ev} />)}
                  {resolvedEv.length > 3 && (
                    <button onClick={() => setShowAllEv(v => !v)} className="text-blue-400 hover:text-blue-300 text-xs transition-colors flex items-center gap-1 mt-1">
                      {showAllEv ? <><ChevronUp className="w-3 h-3" />Show fewer</> : <><ChevronDown className="w-3 h-3" />View all {resolvedEv.length} sources</>}
                    </button>
                  )}
                </div>
              )}
            </Sec>
          )}
        </div>
      </div>
    </div>
  );
}

function Sec({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="text-slate-500 text-xs font-semibold uppercase tracking-wider mb-2">{label}</div>
      {children}
    </div>
  );
}

function EvidenceRow({ evidence: ev }: { evidence: Evidence }) {
  const domain = extractDomain(ev.source_url);
  const validUrl = isValidUrl(ev.source_url);
  const claim = cleanText(ev.claim);
  const passage = ev.source_passage ? cleanText(ev.source_passage) : null;
  return (
    <div className="p-3 rounded-lg bg-white/3 border border-white/6">
      <p className="text-slate-300 text-xs leading-relaxed mb-1.5">{claim}</p>
      {passage && passage !== claim && <p className="text-slate-600 text-xs italic leading-relaxed mb-1.5 line-clamp-2">"{passage}"</p>}
      {domain && (
        <div className="flex items-center gap-1.5">
          {validUrl ? (
            <a href={ev.source_url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 text-blue-400 hover:text-blue-300 text-xs transition-colors">
              <ExternalLink className="w-2.5 h-2.5" />{domain}
            </a>
          ) : <span className="text-slate-600 text-xs">{domain}</span>}
          {ev.evidence_category && <span className="text-slate-700 text-xs">· {humanizeCategory(ev.evidence_category)}</span>}
        </div>
      )}
    </div>
  );
}

// ── CustomersTab ──────────────────────────────────────────────────────────────

function CustomersTab({ ci, isComplete, businessName }: { ci: CustomerIntelligence | null; isComplete: boolean; businessName: string }) {
  if (!isComplete) return <EmptyState icon={Users} text="Customer intelligence will appear when the analysis completes." />;
  if (!ci || ci.confidence_label === "insufficient") return <EmptyState icon={Users} text="Insufficient customer voice evidence was found. This may be because the business has few online reviews, or they are behind paywalls." />;

  // Apply cross-business attribution filter to each section
  const likesResult = applyAttributionFilter(ci.what_customers_like, businessName);
  const dislikesResult = applyAttributionFilter(ci.what_customers_dislike, businessName);
  const mentionedResult = applyAttributionFilter(ci.frequently_mentioned, businessName);
  const prioritiesResult = applyAttributionFilter(ci.customer_priorities, businessName);
  const totalExcluded = likesResult.excludedCount + dislikesResult.excludedCount +
    mentionedResult.excludedCount + prioritiesResult.excludedCount;

  const hasAnyContent = [
    likesResult.filtered, dislikesResult.filtered,
    mentionedResult.filtered, prioritiesResult.filtered,
  ].some(arr => arr.length > 0);

  if (!hasAnyContent) {
    return (
      <div className="space-y-4">
        <EmptyState
          icon={Users}
          text="No sufficiently attributable customer feedback was found for this business yet. The available evidence appears to reference other businesses and has been excluded from this view."
        />
        <div className="p-3 rounded-lg bg-amber-500/8 border border-amber-500/20 max-w-xl mx-auto">
          <p className="text-amber-300/80 text-xs leading-relaxed text-center">
            <Info className="w-3 h-3 inline mr-1 mb-0.5" />
            This is a presentation safeguard, not a correction to the research pipeline.
            Running another analysis or adding more business context may improve attribution.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <p className="text-slate-500 text-xs">Based on {ci.evidence_count} customer voice evidence items</p>
      </div>
      {totalExcluded > 0 && (
        <div className="px-3 py-2.5 rounded-lg bg-amber-500/8 border border-amber-500/20 flex items-start gap-2">
          <Info className="w-3.5 h-3.5 text-amber-400 flex-shrink-0 mt-0.5" />
          <p className="text-amber-300/80 text-xs leading-relaxed">
            {totalExcluded} insight{totalExcluded !== 1 ? "s were" : " was"} excluded because the available evidence
            appears to reference a different business by name. Only feedback attributable to
            &ldquo;{businessName}&rdquo; is shown here.
          </p>
        </div>
      )}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <CISection title="What Customers Like" items={likesResult.filtered} icon={ThumbsUp} colorClass="emerald" businessName={businessName} />
        <CISection title="What Customers Dislike" items={dislikesResult.filtered} icon={ThumbsDown} colorClass="red" businessName={businessName} />
        <CISection title="Frequently Mentioned" items={mentionedResult.filtered} icon={MessageSquare} colorClass="blue" businessName={businessName} />
        <CISection title="Customer Priorities" items={prioritiesResult.filtered} icon={Star} colorClass="purple" businessName={businessName} />
      </div>
      {ci.business_implications.length > 0 && (
        <div className="glass-card p-6">
          <h3 className="text-white font-semibold text-sm mb-4 flex items-center gap-2"><Brain className="w-4 h-4 text-blue-400" />Business Implications</h3>
          <div className="space-y-3">
            {ci.business_implications.map((imp, i) => (
              <div key={i} className="flex gap-3">
                <div className="w-1 shrink-0 rounded-full bg-blue-500/40 mt-1.5" />
                <p className="text-slate-300 text-sm leading-relaxed">{cleanText(imp)}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

type ColorClass = "emerald" | "red" | "blue" | "purple";

function CISection({ title, items, icon: Icon, colorClass, businessName }: { title: string; items: string[]; icon: React.ComponentType<{ className?: string }>; colorClass: ColorClass; businessName: string }) {
  const [expanded, setExpanded] = useState(false);
  const cm: Record<ColorClass, { bg: string; border: string; ic: string }> = {
    emerald: { bg: "bg-emerald-500/5", border: "border-emerald-500/15", ic: "text-emerald-400" },
    red: { bg: "bg-red-500/5", border: "border-red-500/15", ic: "text-red-400" },
    blue: { bg: "bg-blue-500/5", border: "border-blue-500/15", ic: "text-blue-400" },
    purple: { bg: "bg-purple-500/5", border: "border-purple-500/15", ic: "text-purple-400" },
  };
  const c = cm[colorClass];
  // Deduplicate and clean — attribution filter already applied upstream by CustomersTab
  const cleaned = Array.from(new Set(items.map(cleanText).filter(t => t.length > 5 && t.length < 300)));
  if (!cleaned.length) return null;
  const LIMIT = 4;
  const visible = expanded ? cleaned : cleaned.slice(0, LIMIT);
  return (
    <div className="glass-card p-5">
      <h3 className="text-white font-semibold text-sm mb-3 flex items-center gap-2"><Icon className={`w-4 h-4 ${c.ic}`} />{title}</h3>
      <div className="space-y-2">
        {visible.map((item, i) => <div key={i} className={`text-sm rounded-lg px-3 py-2.5 border text-white leading-relaxed ${c.bg} ${c.border}`}>{item}</div>)}
      </div>
      {cleaned.length > LIMIT && (
        <button onClick={() => setExpanded(v => !v)} className="mt-2 text-slate-600 hover:text-slate-400 text-xs flex items-center gap-1 transition-colors">
          {expanded ? <><ChevronUp className="w-3 h-3" />Show less</> : <><ChevronDown className="w-3 h-3" />+{cleaned.length - LIMIT} more</>}
        </button>
      )}
    </div>
  );
}

// ── CompetitorsTab ────────────────────────────────────────────────────────────

function CompetitorsTab({ competitors, isComplete }: { competitors: Competitor[]; isComplete: boolean }) {
  if (!isComplete) return <EmptyState icon={TrendingUp} text="Competitor analysis will appear when the analysis completes." />;
  const valid = competitors.filter(c => c.confirmation_status !== "rejected");
  const confirmed = valid.filter(c => c.confirmation_status === "confirmed");
  const plausible = valid.filter(c => c.confirmation_status === "plausible");
  if (!valid.length) return <EmptyState icon={TrendingUp} text="No competitors were identified with sufficient evidence. Try adding known competitors in the business form to improve discovery." />;
  return (
    <div className="space-y-6">
      {confirmed.length > 0 && (
        <div>
          <h2 className="text-white font-semibold text-sm mb-3 flex items-center gap-2"><CheckCircle2 className="w-4 h-4 text-emerald-400" />Confirmed Competitors <span className="text-slate-600 font-normal">({confirmed.length})</span></h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">{confirmed.map(c => <CompetitorCard key={c.competitor_id} competitor={c} />)}</div>
        </div>
      )}
      {plausible.length > 0 && (
        <div>
          <h2 className="text-white font-semibold text-sm mb-1 flex items-center gap-2"><AlertCircle className="w-4 h-4 text-amber-400" />Businesses to Watch <span className="text-slate-600 font-normal">({plausible.length})</span></h2>
          <p className="text-slate-600 text-xs mb-3">These candidates need more evidence to be confirmed as direct competitors.</p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">{plausible.map(c => <CompetitorCard key={c.competitor_id} competitor={c} />)}</div>
        </div>
      )}
    </div>
  );
}

function CompetitorCard({ competitor: c }: { competitor: Competitor }) {
  const isConf = c.confirmation_status === "confirmed";
  return (
    <div className="glass-card p-5">
      <div className="flex items-start justify-between gap-3 mb-2">
        <div className="min-w-0">
          <h3 className="text-white font-semibold text-sm leading-snug truncate">{c.canonical_name}</h3>
          {c.aliases.length > 1 && <p className="text-slate-600 text-xs mt-0.5 truncate">Also known as: {c.aliases.slice(1).join(", ")}</p>}
        </div>
        <span className={`text-xs px-2 py-0.5 rounded-full border flex-shrink-0 ${isConf ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/25" : "bg-amber-500/15 text-amber-400 border-amber-500/25"}`}>{isConf ? "Confirmed" : "Candidate"}</span>
      </div>
      {(c.location || c.industry) && (
        <div className="flex items-center gap-3 text-xs text-slate-500 mb-2 flex-wrap">
          {c.location && <span className="flex items-center gap-1"><MapPin className="w-3 h-3" />{c.location}</span>}
          {c.industry && <span className="flex items-center gap-1"><Building2 className="w-3 h-3" />{c.industry}</span>}
        </div>
      )}
      {c.description && <p className="text-slate-400 text-xs leading-relaxed mb-3 line-clamp-2">{cleanText(c.description)}</p>}
      {c.offerings.length > 0 && (
        <div className="flex flex-wrap gap-1 mb-3">
          {c.offerings.slice(0, 3).map((o, i) => <span key={i} className="text-xs px-2 py-0.5 rounded-full bg-slate-800 text-slate-400 border border-slate-700">{o}</span>)}
        </div>
      )}
      <div className="pt-3 border-t border-slate-800 flex items-center gap-2">
        <span className="text-slate-600 text-xs flex-shrink-0">Relevance</span>
        <div className="flex-1 h-1.5 bg-slate-800 rounded-full overflow-hidden">
          <div className={`h-full rounded-full ${isConf ? "bg-blue-500" : "bg-amber-500/60"}`} style={{ width: `${Math.round(c.relevance_score * 100)}%` }} />
        </div>
        <span className="text-slate-500 text-xs">{Math.round(c.relevance_score * 100)}%</span>
      </div>
    </div>
  );
}

// ── OpportunitiesTab ──────────────────────────────────────────────────────────

function OpportunitiesTab({ opportunities, isComplete }: { opportunities: Opportunity[]; isComplete: boolean }) {
  if (!isComplete) return <EmptyState icon={Lightbulb} text="Market opportunities will appear when the analysis completes." />;
  if (!opportunities.length) return <EmptyState icon={Lightbulb} text="No defensible opportunities were detected with current evidence. The system requires specific evidence patterns before surfacing opportunities." />;
  return <div className="space-y-4">{opportunities.map((opp) => <OpportunityCard key={opp.opportunity_id} opp={opp} />)}</div>;
}

function OpportunityCard({ opp }: { opp: Opportunity }) {
  const [showLimits, setShowLimits] = useState(false);
  const isHyp = opp.confidence_label === "low" || opp.confidence_label === "insufficient";
  return (
    <div className="glass-card p-6">
      <div className="flex items-center gap-2 mb-3 flex-wrap">
        <span className="text-xs px-2.5 py-0.5 rounded-full bg-purple-500/10 text-purple-400 border border-purple-500/20">{humanizeCategory(opp.category)}</span>
        {isHyp && <span className="text-xs px-2.5 py-0.5 rounded-full bg-slate-700/50 text-slate-400 border border-slate-600/50">Hypothesis — needs validation</span>}
      </div>
      <h3 className="text-white font-semibold text-base mb-2 leading-snug">{opp.title}</h3>
      <p className="text-slate-400 text-sm leading-relaxed mb-4">{cleanText(opp.explanation)}</p>
      {opp.suggested_actions.length > 0 && (
        <div className="mb-4">
          <p className="text-slate-600 text-xs uppercase tracking-wider mb-2">Suggested next steps</p>
          <div className="space-y-1.5">
            {opp.suggested_actions.map((action, i) => (
              <div key={i} className="flex items-start gap-2 text-slate-300 text-sm">
                <span className="text-blue-500 mt-0.5 flex-shrink-0">→</span><span>{cleanText(action)}</span>
              </div>
            ))}
          </div>
        </div>
      )}
      <button onClick={() => setShowLimits(v => !v)} className="flex items-center gap-1.5 text-slate-600 hover:text-slate-400 text-xs transition-colors">
        {showLimits ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}{showLimits ? "Hide limitations" : "Show limitations & caveats"}
      </button>
      {showLimits && <div className="mt-3 p-3 rounded-lg bg-amber-500/6 border border-amber-500/15"><p className="text-slate-500 text-xs leading-relaxed italic">{cleanText(opp.limitations)}</p></div>}
    </div>
  );
}

// ── Shared ────────────────────────────────────────────────────────────────────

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
