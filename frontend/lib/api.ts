import type {
  Business,
  BusinessCreate,
  Competitor,
  CustomerIntelligence,
  Evidence,
  Opportunity,
  Recommendation,
  Run,
  RunListItem,
} from "@/types";

const API_BASE_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1").replace(/\/+$/, "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    try {
      const payload = await response.json() as { detail?: string; message?: string };
      message = payload.detail ?? payload.message ?? message;
    } catch {
      const text = await response.text();
      if (text) message = text;
    }
    throw new Error(message);
  }

  return response.json() as Promise<T>;
}

export const api = {
  createBusiness(payload: BusinessCreate): Promise<Business> {
    return request<Business>("/businesses/", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  startAnalysis(businessId: string): Promise<{ run_id: string; status: string; message: string }> {
    return request<{ run_id: string; status: string; message: string }>(`/runs/${businessId}/start`, {
      method: "POST",
    });
  },

  listAllRuns(): Promise<RunListItem[]> {
    return request<RunListItem[]>("/runs/all");
  },

  getBusiness(businessId: string): Promise<Business> {
    return request<Business>(`/businesses/${businessId}`);
  },

  getRunStatus(runId: string): Promise<Run> {
    return request<Run>(`/runs/${runId}/status`);
  },

  getRunSummary(runId: string): Promise<Record<string, unknown>> {
    return request<Record<string, unknown>>(`/runs/${runId}/summary`);
  },

  getCustomerIntelligence(runId: string): Promise<CustomerIntelligence> {
    return request<CustomerIntelligence>(`/runs/${runId}/customer-intelligence`);
  },

  getCompetitors(runId: string): Promise<Competitor[]> {
    return request<Competitor[]>(`/runs/${runId}/competitors`);
  },

  getOpportunities(runId: string): Promise<Opportunity[]> {
    return request<Opportunity[]>(`/runs/${runId}/opportunities`);
  },

  getRecommendations(runId: string): Promise<Recommendation[]> {
    return request<Recommendation[]>(`/runs/${runId}/recommendations`);
  },

  getEvidence(runId: string): Promise<Evidence[]> {
    return request<Evidence[]>(`/runs/${runId}/evidence`);
  },
};
