import React, { useEffect, useState } from "react";
import {
  Target,
  Compass,
  AlertTriangle,
  Info,
  TrendingUp,
  ArrowRight,
  ClipboardCheck,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
  LineChart,
  Line,
} from "recharts";
import { api } from "../api";

function tierBadgeClass(tier) {
  if (tier === "Strong compatibility") return "bg-emerald-100 text-emerald-800 border-emerald-200";
  if (tier === "Good compatibility") return "bg-sky-100 text-sky-800 border-sky-200";
  if (tier === "Needs improvement") return "bg-amber-100 text-amber-800 border-amber-200";
  return "bg-rose-100 text-rose-800 border-rose-200";
}

export default function CareerDashboardView({
  profile,
  jobs,
  skillsCatalog,
  onProfileUpdated,
  onStartTestForSkill,
  onNavigate,
}) {
  const [selectedJobId, setSelectedJobId] = useState(
    profile.target_job_id || (jobs[0]?.job_id ?? "")
  );
  const [evaluation, setEvaluation] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [showRankTip, setShowRankTip] = useState(false);

  const skillIdByName = {};
  for (const s of skillsCatalog) {
    skillIdByName[s.skill_name] = s;
  }

  const runEvaluation = async (jobId) => {
    if (!jobId) return;
    const numericId = Number(jobId);
    onProfileUpdated((prev) => (prev ? { ...prev, target_job_id: numericId } : prev));
    setLoading(true);
    try {
      const res = await api.evaluateCareer(numericId);
      setEvaluation(res);
      const [hist, updatedProf] = await Promise.all([
        api.getCareerHistory(),
        api.getProfile(),
      ]);
      setHistory(hist);
      onProfileUpdated(updatedProf);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const activeId = profile.target_job_id || (jobs[0]?.job_id ?? "");
    if (activeId) {
      setSelectedJobId(activeId);
      if (
        !evaluation ||
        Number(evaluation.target_job_id) !== Number(activeId) ||
        Number(evaluation.profile_version) !== Number(profile.profile_version)
      ) {
        runEvaluation(activeId);
      }
    }
  }, [profile.target_job_id, profile.profile_version]);

  const activeSkillsCount = (profile?.skills || []).filter(
    (s) => Number(s.self_rating) > 0 || s.is_verified
  ).length;

  const targetEval = evaluation?.target_evaluation;
  const allRoles = targetEval
    ? [targetEval, ...(evaluation?.alternative_roles || [])].sort((a, b) => b.match_score - a.match_score)
    : [];
  const gaps = evaluation?.skill_gaps || [];

  const gapChartData = gaps.map((g) => ({
    name: g.skill_name.length > 14 ? `${g.skill_name.slice(0, 12)}..` : g.skill_name,
    Current: g.current_score,
    Required: g.required_score,
  }));

  const roleChartData = allRoles.map((r) => ({
    role: r.job_title,
    Score: r.match_score,
  }));

  const historyRoles = history.length > 0 ? Object.keys(history[0].scores || {}).slice(0, 4) : [];
  const lineColors = ["#4f46e5", "#10b981", "#f59e0b", "#0ea5e9"];

  return (
    <div className="space-y-6">
      {activeSkillsCount === 0 && (
        <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 text-amber-900 flex flex-wrap items-center justify-between gap-3 shadow-sm">
          <div className="flex items-start gap-2.5 text-sm">
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
            <span>
              You haven&apos;t added or rated any skills yet. Go to <strong>1. My Skills</strong> to rate your skills or upload your resume to calculate real career match scores.
            </span>
          </div>
          <button
            type="button"
            onClick={() => onNavigate("skills")}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold transition shrink-0"
          >
            Go to 1. My Skills
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Step 3 Target Job Selection */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="flex-1 min-w-[260px]">
            <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <Target className="w-5 h-5 text-indigo-600" />
              Steps 3 & 4 — Target Job & ML Career Evaluation
            </h2>
            <p className="text-sm text-slate-500 mt-1">
              Select your target role to compute hybrid compatibility, alternative eligible roles, and prioritized skill gaps.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={selectedJobId}
              onChange={(e) => {
                setSelectedJobId(e.target.value);
                runEvaluation(e.target.value);
              }}
              className="px-4 py-2.5 rounded-xl border border-slate-300 text-sm font-semibold bg-white"
            >
              {jobs.map((j) => (
                <option key={j.job_id} value={j.job_id}>
                  {j.title} ({j.category})
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => runEvaluation(selectedJobId)}
              disabled={loading}
              className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition"
            >
              {loading ? "Evaluating..." : "Re-evaluate Now"}
            </button>
            <button
              type="button"
              onClick={() => onNavigate("roadmap")}
              disabled={loading}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold transition disabled:opacity-60"
            >
              Step 5: Build Roadmap
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {targetEval && (
        <>
          {/* Target Evaluation Summary + Explainable ML Breakdown */}
          <div className="grid lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">
                    Target Role Compatibility
                  </span>
                  <h3 className="text-2xl font-bold text-slate-900">{targetEval.job_title}</h3>
                </div>
                <div className="text-right">
                  <div className="text-3xl font-extrabold text-indigo-600">{targetEval.match_score}%</div>
                  <span
                    className={`inline-block mt-1 px-3 py-0.5 rounded-full text-xs font-semibold border ${tierBadgeClass(
                      targetEval.compatibility_tier
                    )}`}
                  >
                    {targetEval.compatibility_tier}
                  </span>
                </div>
              </div>

              {/* Explainable ML Sub-scores */}
              <div className="grid sm:grid-cols-4 gap-3 pt-2">
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Skill Attainment</div>
                  <div className="text-lg font-bold text-slate-900">
                    {targetEval.component_scores.weighted_attainment}%
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Vector Cosine</div>
                  <div className="text-lg font-bold text-slate-900">
                    {targetEval.component_scores.skill_vector_cosine}%
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Required Coverage</div>
                  <div className="text-lg font-bold text-slate-900">{targetEval.required_coverage_pct}%</div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Test Confidence</div>
                  <div className="text-lg font-bold text-slate-900">{targetEval.verified_confidence_pct}%</div>
                </div>
              </div>

              {/* Non-skill expectations & explicit disclaimer */}
              <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1">
                <div className="font-semibold flex items-center gap-1.5">
                  <Info className="w-4 h-4 shrink-0" />
                  Important Eligibility Context (Not a Hiring Guarantee)
                </div>
                <p>{targetEval.disclaimer}</p>
                <p>
                  <strong>Expected Education:</strong> {targetEval.education_req} ·{" "}
                  <strong>Experience:</strong> {targetEval.experience_level}
                </p>
              </div>
            </div>

            {/* Current Job Eligibility Ranking */}
            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2 mb-3">
                <Compass className="w-4 h-4 text-emerald-600" />
                Current Role Eligibility (All 10 Roles)
              </h3>
              <div className="space-y-2.5 max-h-[300px] overflow-y-auto pr-1">
                {allRoles.map((r) => (
                  <div
                    key={r.job_title}
                    className={`p-2.5 rounded-xl border text-xs ${
                      r.job_title === targetEval.job_title
                        ? "border-indigo-400 bg-indigo-50/50"
                        : "border-slate-200 bg-slate-50/50"
                    }`}
                  >
                    <div className="flex items-center justify-between font-semibold text-slate-900">
                      <span>{r.job_title}</span>
                      <span>{r.match_score}%</span>
                    </div>
                    <div className="flex items-center justify-between mt-1 text-slate-500">
                      <span>{r.compatibility_tier}</span>
                      <span>Req cov: {r.required_coverage_pct}%</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Charts Row */}
          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
              <h3 className="text-base font-bold text-slate-900 mb-4">
                Target Skill Gap Comparison ({targetEval.job_title})
              </h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={gapChartData} margin={{ top: 5, right: 10, left: -15, bottom: 25 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" angle={-25} textAnchor="end" interval={0} tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend verticalAlign="top" />
                    <Bar dataKey="Current" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Required" fill="#cbd5e1" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
              <h3 className="text-base font-bold text-slate-900 mb-4">
                Alternative Career Match Scores
              </h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={roleChartData} layout="vertical" margin={{ top: 5, right: 20, left: 40, bottom: 5 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <YAxis dataKey="role" type="category" width={115} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="Score" fill="#10b981" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Student-Facing Prioritized Skill Gap Table */}
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div className="flex flex-wrap items-center gap-2.5">
                <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
                  <AlertTriangle className="w-5 h-5 text-amber-500" />
                  What to Learn Next (Ranked by Job Importance)
                </h3>
                <div className="relative inline-block">
                  <button
                    type="button"
                    onClick={() => setShowRankTip((v) => !v)}
                    onBlur={() => setTimeout(() => setShowRankTip(false), 150)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-indigo-50 text-xs font-semibold text-slate-600 hover:text-indigo-700 transition"
                  >
                    <Info className="w-3.5 h-3.5" />
                    How we rank skills
                  </button>
                  {showRankTip && (
                    <div className="absolute left-0 top-8 z-20 w-72 p-3 rounded-xl bg-slate-900 text-white text-xs leading-relaxed shadow-xl">
                      Skills are ranked from highest to lowest impact using job importance weights and your remaining gap (
                      <code className="text-emerald-300">Priority = Gap × Importance</code>), with Must-Have skills prioritized first.
                    </div>
                  )}
                </div>
              </div>
              <span className="text-xs text-slate-500">
                {gaps.filter((g) => g.gap_score > 0).length} skills to improve for {targetEval.job_title}
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
                    <th className="py-3 pr-3 w-12">Rank</th>
                    <th className="py-3 pr-4">Skill</th>
                    <th className="py-3 pr-4">Importance</th>
                    <th className="py-3 pr-4 min-w-[210px]">Progress &amp; Gap</th>
                    <th className="py-3 pr-4">Guidance</th>
                    <th className="py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {gaps.map((g, idx) => {
                    const skMeta = skillIdByName[g.skill_name];
                    const reqScore = Math.max(1, Number(g.required_score || 0));
                    const curScore = Number(g.current_score || 0);
                    const gapPts = Math.round(Number(g.gap_score || 0));
                    const pct = Math.min(100, Math.round((curScore / reqScore) * 100));

                    const badge =
                      g.is_required && Number(g.importance) >= 0.9
                        ? { label: "Must-Have", cls: "bg-rose-50 text-rose-700 border border-rose-200" }
                        : g.is_required
                        ? { label: "Required", cls: "bg-indigo-50 text-indigo-700 border border-indigo-200" }
                        : { label: "Nice to Have", cls: "bg-slate-100 text-slate-600 border border-slate-200" };

                    return (
                      <tr key={g.skill_name} className="hover:bg-slate-50/70">
                        <td className="py-3 pr-3 font-bold text-slate-400 text-xs">#{idx + 1}</td>
                        <td className="py-3 pr-4">
                          <div className="font-semibold text-slate-900">{g.skill_name}</div>
                          {!g.is_verified && curScore > 0 && (
                            <span className="text-[11px] font-medium text-amber-600">Unverified self-rating</span>
                          )}
                        </td>
                        <td className="py-3 pr-4">
                          <span className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-semibold whitespace-nowrap ${badge.cls}`}>
                            {badge.label}
                          </span>
                        </td>
                        <td className="py-3 pr-4">
                          <div className="space-y-1.5 max-w-[240px]">
                            <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
                              <div
                                className={`h-full rounded-full transition-all ${
                                  gapPts === 0 ? "bg-emerald-500" : "bg-indigo-600"
                                }`}
                                style={{ width: `${pct}%` }}
                              />
                            </div>
                            <div className="text-xs font-medium text-slate-700">
                              <span className="font-bold text-slate-900">{Math.round(curScore)}</span> / {Math.round(reqScore)}
                              {" · "}
                              {gapPts === 0 ? (
                                <span className="text-emerald-700 font-semibold">Target Met</span>
                              ) : (
                                <span className="text-rose-600 font-semibold">{gapPts} pts needed</span>
                              )}
                            </div>
                          </div>
                        </td>
                        <td className="py-3 pr-4 text-xs text-slate-600 max-w-xs">{g.recommendation}</td>
                        <td className="py-3 text-right whitespace-nowrap">
                          {skMeta?.has_assessment ? (
                            <button
                              type="button"
                              onClick={() =>
                                onStartTestForSkill({ skillId: skMeta.skill_id, skillName: skMeta.skill_name })
                              }
                              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-indigo-50 hover:bg-indigo-100 text-indigo-700 text-xs font-semibold transition"
                            >
                              <ClipboardCheck className="w-3.5 h-3.5" />
                              Assess
                            </button>
                          ) : (
                            <button
                              type="button"
                              onClick={() => onNavigate("roadmap")}
                              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold transition"
                            >
                              Start Learning
                              <ArrowRight className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Profile Version Progress Chart */}
          {history.length > 1 && (
            <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2 mb-4">
                <TrendingUp className="w-4 h-4 text-indigo-600" />
                Dynamic Compatibility Evolution Across Profile Versions
              </h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={history.map((h) => ({
                      version: `v${h.profile_version}`,
                      ...h.scores,
                    }))}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="version" />
                    <YAxis domain={[0, 100]} />
                    <Tooltip />
                    <Legend />
                    {historyRoles.map((roleName, i) => (
                      <Line
                        key={roleName}
                        type="monotone"
                        dataKey={roleName}
                        stroke={lineColors[i % lineColors.length]}
                        strokeWidth={2}
                      />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
