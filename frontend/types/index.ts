// Shared TypeScript types for the AI Marketing Intelligence frontend

export interface Business {
  id: string;
  name: string;
  industry: string;
  location: string;
  target_customer: string;
  products_services: string;
  primary_goal: string;
  description?: string;
  known_competitors?: string;
  current_positioning?: string;
  price_range?: string;
  constraints?: string;
  website_url?: string;
  additional_context?: string;
  created_at: string;
  updated_at: string;
}

export interface BusinessCreate {
  name: string;
  industry: string;
  location: string;
  target_customer: string;
  products_services: string;
  primary_goal: string;
  description?: string;
  known_competitors?: string;
  current_positioning?: string;
  price_range?: string;
  constraints?: string;
  website_url?: string;
  additional_context?: string;
}

export interface RunStage {
  id: string;
  stage_name: string;
  status: "pending" | "running" | "completed" | "failed" | "skipped";
  progress_pct: number;
  message?: string;
  error_detail?: string;
  started_at?: string;
  completed_at?: string;
  duration_seconds?: number;
}

export interface Run {
  id: string;
  business_id: string;
  status: "queued" | "running" | "completed" | "completed_with_warnings" | "failed" | "cancelled";
  query_count: number;
  search_result_count: number;
  source_count: number;
  fetched_source_count: number;
  evidence_count: number;
  recommendation_count: number;
  error_message?: string;
  created_at: string;
  updated_at: string;
  completed_at?: string;
  stages: RunStage[];
}

export interface RunListItem {
  id: string;
  business_id: string;
  business_name: string;
  status: Run["status"];
  evidence_count: number;
  recommendation_count: number;
  created_at: string;
  completed_at?: string;
}

export interface AspectSentiment {
  aspect: string;
  sentiment: "positive" | "negative" | "mixed" | "neutral" | "insufficient";
  mentions: number;
  summary: string;
  evidence_ids: string[];
}

export interface CustomerIntelligence {
  run_id: string;
  what_customers_like: string[];
  what_customers_dislike: string[];
  frequently_mentioned: string[];
  customer_priorities: string[];
  recurring_complaints: string[];
  aspect_sentiments: AspectSentiment[];
  business_implications: string[];
  evidence_count: number;
  confidence_label: "high" | "moderate" | "low" | "insufficient";
}

export interface Competitor {
  competitor_id: string;
  run_id: string;
  canonical_name: string;
  aliases: string[];
  location?: string;
  industry?: string;
  offerings: string[];
  confirmation_status: "confirmed" | "plausible" | "rejected";
  relevance_score: number;
  score_breakdown: Record<string, number>;
  evidence_references: string[];
  description?: string;
}

export interface Opportunity {
  opportunity_id: string;
  run_id: string;
  title: string;
  category: string;
  explanation: string;
  detection_reason: string;
  confidence_label: "high" | "medium" | "low" | "insufficient";
  limitations: string;
  suggested_actions: string[];
  supporting_evidence_ids: string[];
}

export interface Recommendation {
  recommendation_id: string;
  run_id: string;
  category: string;
  title: string;
  action: string;
  rationale: string;
  goal_alignment: string;
  supporting_evidence_ids: string[];
  marketing_theory_refs: string[];
  assumptions: string;
  limitations: string;
  confidence_label: "high" | "medium" | "low";
  validation_status: "approved" | "needs_review" | "rejected";
  validation_reasons: string[];
  groq_explanation?: string;
}

export interface Evidence {
  id: string;
  run_id: string;
  source_id?: string;
  claim: string;
  source_passage?: string;
  evidence_category: string;
  source_url?: string;
  source_category?: string;
  is_direct: boolean;
  extraction_method?: string;
  validation_status: "valid" | "uncertain" | "invalid";
  validation_reason?: string;
  confidence: number;
  is_duplicate: boolean;
}

export interface HealthStatus {
  status: string;
  groq_available: boolean;
  tavily_available: boolean;
  knowledge_base_available: boolean;
  model?: string;
}
