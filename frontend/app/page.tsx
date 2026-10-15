"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import KineticGrid from "@/components/ui/kinetic-grid";
import { api } from "@/lib/api";
import { Brain, TrendingUp, Search, Shield, ChevronRight, Zap, BarChart3, Users } from "lucide-react";

const INDUSTRIES = [
  "Cafe / Coffee Shop", "Restaurant", "Bakery", "Retail Shop", "Fashion Boutique",
  "Beauty Salon / Spa", "Fitness Studio / Gym", "Local Service Business",
  "Healthcare / Clinic", "Education / Tutoring", "Tech / IT Services", "Other",
];

export default function HomePage() {
  const router = useRouter();
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [form, setForm] = useState({
    name: "", industry: "", location: "",
    target_customer: "", products_services: "", primary_goal: "",
    description: "", known_competitors: "", current_positioning: "",
    price_range: "", website_url: "", additional_context: "",
  });

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const business = await api.createBusiness(form);
      const runResp = await api.startAnalysis(business.id);
      router.push(`/dashboard/${business.id}/run/${runResp.run_id}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
      setLoading(false);
    }
  };

  const features = [
    { icon: Search, title: "Real Web Research", desc: "Tavily searches the live web — no hallucinated results." },
    { icon: Users, title: "Customer Intelligence", desc: "Actual review data, not invented complaints." },
    { icon: TrendingUp, title: "Competitor Discovery", desc: "Conservative, evidence-gated competitor analysis." },
    { icon: Brain, title: "Marketing Theory RAG", desc: "Kotler & Keller — retrieved, not paraphrased." },
    { icon: Shield, title: "Validated Strategy", desc: "Every recommendation passes a 6-rule quality check." },
    { icon: Zap, title: "Groq Explanations", desc: "LLM explains findings — it never invents them." },
  ];

  return (
    <KineticGrid>
      <div className="min-h-screen flex flex-col">
        {/* Nav */}
        <nav className="relative z-20 flex items-center justify-between px-8 py-5">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-blue-500/20 border border-blue-500/40 flex items-center justify-center">
              <BarChart3 className="w-4 h-4 text-blue-400" />
            </div>
            <span className="text-white font-semibold tracking-tight text-sm">AI Marketing Intelligence</span>
          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={() => router.push("/history")}
              className="text-slate-400 hover:text-white text-sm transition-colors px-4 py-2 rounded-lg hover:bg-white/5"
            >
              Run History
            </button>
            <button
              onClick={() => setShowForm(true)}
              className="bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium px-5 py-2 rounded-lg transition-all duration-200 flex items-center gap-2 shadow-lg shadow-blue-500/20"
            >
              Start Analysis <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </nav>

        {!showForm ? (
          /* Hero */
          <main className="flex-1 flex flex-col items-center justify-center px-6 text-center py-24">
            <span className="mb-6 inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-4 py-1.5 text-xs font-medium text-slate-300 tracking-wide">
              <span className="w-1.5 h-1.5 rounded-full bg-blue-400 animate-pulse" />
              Evidence-Driven · Not Generic Chatbot Advice
            </span>

            <h1 className="max-w-3xl text-5xl sm:text-6xl font-bold tracking-tight text-white leading-[1.1] mb-6">
              What should your business{" "}
              <span className="gradient-text">do next?</span>
            </h1>

            <p className="max-w-xl text-slate-400 text-lg leading-relaxed mb-10">
              Real web research. Actual customer evidence. Marketing theory from Kotler & Keller.
              Every recommendation traces back to its source.
            </p>

            <div className="flex flex-col sm:flex-row gap-4 mb-20">
              <button
                id="cta-start-analysis"
                onClick={() => setShowForm(true)}
                className="bg-blue-600 hover:bg-blue-500 text-white font-semibold px-8 py-3.5 rounded-xl transition-all duration-200 flex items-center gap-2.5 shadow-xl shadow-blue-500/25 text-sm"
              >
                Analyze My Business <ChevronRight className="w-4 h-4" />
              </button>
              <button
                onClick={() => router.push("/history")}
                className="border border-white/10 hover:border-white/20 text-slate-300 hover:text-white font-medium px-8 py-3.5 rounded-xl transition-all duration-200 text-sm bg-white/5 hover:bg-white/10"
              >
                View Past Analyses
              </button>
            </div>

            {/* Features grid */}
            <div className="grid grid-cols-2 md:grid-cols-3 gap-4 max-w-3xl w-full">
              {features.map(({ icon: Icon, title, desc }) => (
                <div key={title} className="glass-card p-5 text-left hover:border-white/12 transition-all duration-300 group">
                  <div className="w-8 h-8 rounded-lg bg-blue-500/15 border border-blue-500/25 flex items-center justify-center mb-3 group-hover:bg-blue-500/20 transition-colors">
                    <Icon className="w-4 h-4 text-blue-400" />
                  </div>
                  <h3 className="text-white text-sm font-semibold mb-1">{title}</h3>
                  <p className="text-slate-500 text-xs leading-relaxed">{desc}</p>
                </div>
              ))}
            </div>
          </main>
        ) : (
          /* Onboarding Form */
          <main className="flex-1 flex items-start justify-center px-4 py-12 overflow-y-auto">
            <div className="glass-card w-full max-w-2xl p-8 glow-blue">
              <div className="mb-8">
                <button
                  onClick={() => setShowForm(false)}
                  className="text-slate-500 hover:text-slate-300 text-sm mb-4 flex items-center gap-1 transition-colors"
                >
                  ← Back
                </button>
                <h2 className="text-2xl font-bold text-white mb-1">Tell us about your business</h2>
                <p className="text-slate-400 text-sm">We'll research your market and generate evidence-grounded recommendations.</p>
              </div>

              {error && (
                <div className="mb-6 p-4 rounded-xl bg-red-500/10 border border-red-500/30 text-red-300 text-sm">
                  {error}
                </div>
              )}

              <form onSubmit={handleSubmit} className="space-y-5">
                {/* Required fields */}
                <div className="text-xs font-semibold text-blue-400 uppercase tracking-wider mb-3">Required Information</div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label htmlFor="name" className="block text-sm text-slate-300 mb-1.5 font-medium">Business Name *</label>
                    <input id="name" name="name" required value={form.name} onChange={handleChange}
                      placeholder="e.g. Cafe Aroma" className="w-full bg-slate-800/60 border border-slate-700 rounded-lg px-3 py-2.5 text-white text-sm placeholder:text-slate-600 focus:outline-none focus:border-blue-500/60 focus:ring-1 focus:ring-blue-500/30 transition-all" />
                  </div>
                  <div>
                    <label htmlFor="industry" className="block text-sm text-slate-300 mb-1.5 font-medium">Industry *</label>
                    <select id="industry" name="industry" required value={form.industry} onChange={handleChange}
                      className="w-full bg-slate-800/60 border border-slate-700 rounded-lg px-3 py-2.5 text-white text-sm focus:outline-none focus:border-blue-500/60 focus:ring-1 focus:ring-blue-500/30 transition-all">
                      <option value="">Select industry...</option>
                      {INDUSTRIES.map(i => <option key={i} value={i.toLowerCase()}>{i}</option>)}
                    </select>
                  </div>
                </div>

                <div>
                  <label htmlFor="location" className="block text-sm text-slate-300 mb-1.5 font-medium">Location *</label>
                  <input id="location" name="location" required value={form.location} onChange={handleChange}
                    placeholder="e.g. Pune, Maharashtra, India" className="w-full bg-slate-800/60 border border-slate-700 rounded-lg px-3 py-2.5 text-white text-sm placeholder:text-slate-600 focus:outline-none focus:border-blue-500/60 focus:ring-1 focus:ring-blue-500/30 transition-all" />
                </div>

                <div>
                  <label htmlFor="target_customer" className="block text-sm text-slate-300 mb-1.5 font-medium">Target Customer *</label>
                  <input id="target_customer" name="target_customer" required value={form.target_customer} onChange={handleChange}
                    placeholder="e.g. Young professionals and college students aged 18-35" className="w-full bg-slate-800/60 border border-slate-700 rounded-lg px-3 py-2.5 text-white text-sm placeholder:text-slate-600 focus:outline-none focus:border-blue-500/60 focus:ring-1 focus:ring-blue-500/30 transition-all" />
                </div>

                <div>
                  <label htmlFor="products_services" className="block text-sm text-slate-300 mb-1.5 font-medium">Products / Services *</label>
                  <textarea id="products_services" name="products_services" required value={form.products_services} onChange={handleChange}
                    rows={2} placeholder="e.g. Specialty coffee, cold brews, pastries, light meals" className="w-full bg-slate-800/60 border border-slate-700 rounded-lg px-3 py-2.5 text-white text-sm placeholder:text-slate-600 focus:outline-none focus:border-blue-500/60 focus:ring-1 focus:ring-blue-500/30 transition-all resize-none" />
                </div>

                <div>
                  <label htmlFor="primary_goal" className="block text-sm text-slate-300 mb-1.5 font-medium">Primary Business Goal *</label>
                  <input id="primary_goal" name="primary_goal" required value={form.primary_goal} onChange={handleChange}
                    placeholder="e.g. Increase customer retention and grow online presence" className="w-full bg-slate-800/60 border border-slate-700 rounded-lg px-3 py-2.5 text-white text-sm placeholder:text-slate-600 focus:outline-none focus:border-blue-500/60 focus:ring-1 focus:ring-blue-500/30 transition-all" />
                </div>

                {/* Optional fields */}
                <div className="pt-4 border-t border-slate-800">
                  <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-4">Optional — Improves Analysis Quality</div>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label htmlFor="known_competitors" className="block text-sm text-slate-400 mb-1.5">Known Competitors</label>
                      <input id="known_competitors" name="known_competitors" value={form.known_competitors} onChange={handleChange}
                        placeholder="e.g. Starbucks, Blue Tokai" className="w-full bg-slate-800/40 border border-slate-700/60 rounded-lg px-3 py-2.5 text-white text-sm placeholder:text-slate-600 focus:outline-none focus:border-blue-500/40 transition-all" />
                    </div>
                    <div>
                      <label htmlFor="price_range" className="block text-sm text-slate-400 mb-1.5">Price Range</label>
                      <input id="price_range" name="price_range" value={form.price_range} onChange={handleChange}
                        placeholder="e.g. ₹150–₹500" className="w-full bg-slate-800/40 border border-slate-700/60 rounded-lg px-3 py-2.5 text-white text-sm placeholder:text-slate-600 focus:outline-none focus:border-blue-500/40 transition-all" />
                    </div>
                  </div>
                  <div className="mt-4">
                    <label htmlFor="website_url" className="block text-sm text-slate-400 mb-1.5">Website URL</label>
                    <input id="website_url" name="website_url" type="url" value={form.website_url} onChange={handleChange}
                      placeholder="https://your-business.com" className="w-full bg-slate-800/40 border border-slate-700/60 rounded-lg px-3 py-2.5 text-white text-sm placeholder:text-slate-600 focus:outline-none focus:border-blue-500/40 transition-all" />
                  </div>
                  <div className="mt-4">
                    <label htmlFor="additional_context" className="block text-sm text-slate-400 mb-1.5">Additional Context</label>
                    <textarea id="additional_context" name="additional_context" value={form.additional_context} onChange={handleChange}
                      rows={2} placeholder="Any other relevant information about your business, unique strengths, or challenges..." className="w-full bg-slate-800/40 border border-slate-700/60 rounded-lg px-3 py-2.5 text-white text-sm placeholder:text-slate-600 focus:outline-none focus:border-blue-500/40 transition-all resize-none" />
                  </div>
                </div>

                <button
                  id="btn-start-analysis"
                  type="submit"
                  disabled={loading}
                  className="w-full bg-blue-600 hover:bg-blue-500 disabled:bg-blue-800 disabled:cursor-not-allowed text-white font-semibold py-3.5 rounded-xl transition-all duration-200 flex items-center justify-center gap-2.5 shadow-lg shadow-blue-500/20 text-sm mt-2"
                >
                  {loading ? (
                    <>
                      <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                      Starting Analysis...
                    </>
                  ) : (
                    <>Start Analysis <ChevronRight className="w-4 h-4" /></>
                  )}
                </button>
              </form>
            </div>
          </main>
        )}
      </div>
    </KineticGrid>
  );
}
