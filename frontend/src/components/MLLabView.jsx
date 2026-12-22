import React, { useEffect, useMemo, useState } from "react";
import {
  FlaskConical,
  FileText,
  Sparkles,
  Target,
  CheckCircle2,
  AlertCircle,
  Plus,
  Code2,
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
} from "recharts";
import { api } from "../api";

export default function MLLabView({
  profile,
  jobs,
  skillsCatalog = [],
  onProfileUpdated,
  onSkillAddedFromMatcher,
}) {
  const [evalData, setEvalData] = useState(null);
  const [eligibleData, setEligibleData] = useState(null);
  const [sampleJDs, setSampleJDs] = useState([]);
  const [previewRoleTitle, setPreviewRoleTitle] = useState(null);
  const [showDevMetrics, setShowDevMetrics] = useState(false);

  const [jdText, setJdText] = useState(
    "Looking for a Data Scientist proficient in Python, SQL, Machine Learning (scikit-learn), Statistics, and Data Visualization. Nice to have: Deep Learning with PyTorch and Docker."
  );
  const [extracted, setExtracted] = useState(null);
  const [loadingEval, setLoadingEval] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [addingSkill, setAddingSkill] = useState("");
  const [addedSkillIds, setAddedSkillIds] = useState([]);
  const [skillNotice, setSkillNotice] = useState("");

  useEffect(() => {
    Promise.all([
      api.getSampleJDs().catch(() => []),
      api.getEligibleCareers().catch(() => null),
    ]).then(([jds, elig]) => {
      setSampleJDs(jds);
      setEligibleData(elig);
    });
  }, [profile?.profile_version, profile?.target_job_id]);

  // Lazy-load developer evaluation benchmarks only when the toggle is enabled
  useEffect(() => {
    if (!showDevMetrics || evalData) return;
    setLoadingEval(true);
    api
      .getMLEvaluation()
      .then((ev) => setEvalData(ev))
      .finally(() => setLoadingEval(false));
  }, [showDevMetrics, evalData]);

  const handleExtract = async () => {
    if (!jdText.trim()) return;
    setExtracting(true);
    setSkillNotice("");
    try {
      const res = await api.extractJD(jdText);
      setExtracted(res);
    } finally {
      setExtracting(false);
    }
  };

  const targetJob = useMemo(() => {
    if (!jobs || jobs.length === 0) return null;
    return jobs.find((j) => Number(j.job_id) === Number(profile?.target_job_id)) || jobs[0];
  }, [jobs, profile?.target_job_id]);

  const activeMatch = useMemo(() => {
    const matches = eligibleData?.matches || [];
    if (!matches.length) return null;
    if (previewRoleTitle) {
      const preview = matches.find((m) => m.job_title === previewRoleTitle);
      if (preview) return preview;
    }
    if (targetJob) {
      return matches.find((m) => m.job_title === targetJob.title) || matches[0];
    }
    return matches[0];
  }, [eligibleData, targetJob, previewRoleTitle]);

  const matchScore = Number(activeMatch?.match_score ?? 0);
  const entryThreshold = 60;
  const strongThreshold = 75;
  const verifiedCount = (profile?.skills || []).filter((s) => s.is_verified).length;
  const pointsNeeded = Math.max(0, Number((strongThreshold - matchScore).toFixed(1)));

  const profileSkillMap = useMemo(() => {
    const map = {};
    for (const s of profile?.skills || []) {
      map[s.skill_name] = s;
      map[s.skill_name.toLowerCase()] = s;
    }
    return map;
  }, [profile?.skills]);

  const skillMetaByName = useMemo(() => {
    const map = {};
    for (const s of skillsCatalog) {
      map[s.skill_name] = s;
      map[s.skill_name.toLowerCase()] = s;
    }
    return map;
  }, [skillsCatalog]);

  const handleAddSkillToProfile = async (skillName) => {
    const meta = skillMetaByName[skillName] || skillMetaByName[skillName?.toLowerCase()];
    if (!meta) {
      setSkillNotice(`Could not locate ${skillName} in skill catalog.`);
      return;
    }
    if (addedSkillIds.includes(meta.skill_id)) return;

    setAddingSkill(skillName);
    setAddedSkillIds((prev) => (prev.includes(meta.skill_id) ? prev : [...prev, meta.skill_id]));
    setSkillNotice("");
    try {
      const existing = profileSkillMap[skillName] || profileSkillMap[skillName?.toLowerCase()];
      const rating = existing && existing.self_rating > 0 ? existing.self_rating : 25;
      const updated = await api.saveSkills([
        {
          skill_id: meta.skill_id,
          self_rating: rating,
          project_experience: existing?.project_experience || "Added from job posting matcher",
        },
      ]);
      if (onProfileUpdated) {
        onProfileUpdated(updated);
      }
      if (onSkillAddedFromMatcher) {
        onSkillAddedFromMatcher();
      }
      api
        .getEligibleCareers()
        .then((elig) => {
          if (elig) setEligibleData(elig);
        })
        .catch(() => {});
      setSkillNotice(`Added ${skillName} to My Skills (Beginner 25/100). Verify it anytime in Step 2.`);
    } catch (err) {
      setAddedSkillIds((prev) => prev.filter((id) => id !== meta.skill_id));
      setSkillNotice(err?.message || `Failed to add ${skillName} to My Skills.`);
    } finally {
      setAddingSkill("");
    }
  };

  // Group extracted JD skills into Matched, Missing Required, and Bonus / Nice-to-Have
  const groupedJD = useMemo(() => {
    if (!extracted) return null;
    const matched = [];
    const missingRequired = [];
    const bonus = [];

    for (const s of extracted.required_skills || []) {
      const meta = skillMetaByName[s.skill_name] || skillMetaByName[s.skill_name?.toLowerCase()];
      const skillId = meta?.skill_id ?? s.skill_id ?? null;
      const userSk = profileSkillMap[s.skill_name] || profileSkillMap[s.skill_name?.toLowerCase()];
      const isAddedInSession = skillId != null && addedSkillIds.includes(skillId);
      const score = userSk ? Math.round(userSk.final_score) : isAddedInSession ? 25 : 0;
      if (score >= 40 || isAddedInSession) {
        matched.push({
          ...s,
          skill_id: skillId,
          score,
          isVerified: Boolean(userSk?.is_verified),
          isAddedInSession,
        });
      } else {
        missingRequired.push({
          ...s,
          skill_id: skillId,
          score,
          inProfile: Boolean(userSk && userSk.self_rating > 0),
          isAddedInSession,
        });
      }
    }

    for (const s of extracted.preferred_skills || []) {
      const userSk = profileSkillMap[s.skill_name] || profileSkillMap[s.skill_name?.toLowerCase()];
      const score = userSk ? Math.round(userSk.final_score) : 0;
      bonus.push({ ...s, score });
    }

    return { matched, missingRequired, bonus };
  }, [extracted, profileSkillMap, skillMetaByName, addedSkillIds]);

  const chartData = (evalData?.career_matching_comparison || []).map((row) => ({
    model: row.model.replace("Model ", ""),
    "Precision@3": Number((row.precision_at_3 * 100).toFixed(1)),
    "Recall@3": Number((row.recall_at_3 * 100).toFixed(1)),
    "NDCG@3": Number((row.ndcg_at_3 * 100).toFixed(1)),
    "Top-1 Acc": Number((row.top1_accuracy * 100).toFixed(1)),
  }));

  return (
    <div className="space-y-6">
      {/* Top Bar with Optional Developer / Model Accuracy Toggle */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Step 7 — Job Fit & Readiness</h2>
          <p className="text-sm text-slate-500">
            Understand how your verified skills stack up against real hiring bars and test your fit against live job postings.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowDevMetrics((v) => !v)}
          className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border text-xs font-semibold transition ${
            showDevMetrics
              ? "bg-slate-900 text-white border-slate-900"
              : "bg-white text-slate-600 border-slate-200 hover:bg-slate-100"
          }`}
        >
          <Code2 className="w-4 h-4" />
          {showDevMetrics ? "Hide Developer / Model Accuracy" : "Developer / Model Accuracy"}
        </button>
      </div>

      {/* Main Readiness Card (Full Width by default, or 2-col when Developer Metrics toggled ON) */}
      <div className={`grid grid-cols-1 ${showDevMetrics ? "lg:grid-cols-2" : ""} gap-6 items-stretch`}>
        {/* Plain-English Role Readiness Card */}
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex flex-col justify-between space-y-5">
          <div className="space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
                  <Target className="w-5 h-5 text-indigo-600" />
                  Role Readiness Overview — {activeMatch?.job_title || targetJob?.title || "Target Role"}
                </h3>
                <p className="text-xs text-slate-500 mt-1">
                  See how your current skills compare against typical entry-level (60%) and strong-candidate (75%) hiring bars.
                </p>
              </div>
              <div className="text-right">
                <div className="text-3xl font-extrabold text-indigo-600">{matchScore}%</div>
                <div className="text-xs font-semibold text-slate-500">
                  {activeMatch?.compatibility_tier || "Evaluating..."}
                </div>
              </div>
            </div>

            {previewRoleTitle && targetJob && previewRoleTitle !== targetJob.title && (
              <div className="px-3 py-2 rounded-xl bg-indigo-50 border border-indigo-200 text-xs text-indigo-800 flex items-center justify-between">
                <span>
                  Previewing readiness for <strong>{previewRoleTitle}</strong> (your target role is {targetJob.title}).
                </span>
                <button
                  type="button"
                  onClick={() => setPreviewRoleTitle(null)}
                  className="font-bold underline hover:text-indigo-950"
                >
                  Reset to Target Role
                </button>
              </div>
            )}

            {/* Progress Bar against Entry-Level Ready (60%) & Strong Candidate (75%) */}
            <div className="space-y-2 pt-1">
              <div className="relative h-4 w-full rounded-full bg-slate-100 overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all ${
                    matchScore >= strongThreshold
                      ? "bg-emerald-500"
                      : matchScore >= entryThreshold
                      ? "bg-sky-500"
                      : "bg-indigo-600"
                  }`}
                  style={{ width: `${Math.min(100, matchScore)}%` }}
                />
                <div
                  className="absolute top-0 bottom-0 w-0.5 bg-amber-500"
                  style={{ left: `${entryThreshold}%` }}
                  title="Entry-Level Ready (60%)"
                />
                <div
                  className="absolute top-0 bottom-0 w-0.5 bg-emerald-700"
                  style={{ left: `${strongThreshold}%` }}
                  title="Strong Candidate (75%)"
                />
              </div>
              <div className="flex justify-between text-xs text-slate-500">
                <span>0%</span>
                <span className="text-amber-700 font-semibold">Entry-Level Ready (60%)</span>
                <span className="text-emerald-700 font-semibold">Strong Candidate (75%)</span>
                <span>100%</span>
              </div>
            </div>

            <div className="grid sm:grid-cols-3 gap-3 text-center">
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                <div className="text-xs text-slate-500 font-medium">Test-Verified Skills</div>
                <div className="text-2xl font-bold text-slate-900 mt-0.5">{verifiedCount}</div>
              </div>
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                <div className="text-xs text-slate-500 font-medium">Required Skills Covered</div>
                <div className="text-2xl font-bold text-slate-900 mt-0.5">
                  {activeMatch?.required_coverage_pct ?? 0}%
                </div>
              </div>
              <div className="p-3.5 rounded-xl bg-indigo-50 border border-indigo-200">
                <div className="text-xs text-indigo-700 font-semibold">Points Needed to Be Job-Ready</div>
                <div className="text-2xl font-bold text-indigo-700 mt-0.5">
                  {pointsNeeded === 0 ? "Job-Ready!" : `+${pointsNeeded} pts`}
                </div>
              </div>
            </div>
          </div>

          {/* Clickable Top Matching Role Cards */}
          {eligibleData?.matches?.length > 0 && (
            <div className="pt-3 border-t border-slate-100">
              <div className="text-xs font-bold uppercase text-slate-500 mb-2">
                Click Any Top Matching Career to Preview Your Fit
              </div>
              <div className="grid sm:grid-cols-3 lg:grid-cols-4 gap-2.5 text-xs">
                {eligibleData.matches.slice(0, 4).map((m) => {
                  const isActive = activeMatch?.job_title === m.job_title;
                  return (
                    <button
                      key={m.job_title}
                      type="button"
                      onClick={() => setPreviewRoleTitle(m.job_title)}
                      className={`text-left p-3 rounded-xl border transition ${
                        isActive
                          ? "border-indigo-500 bg-indigo-50/70 ring-1 ring-indigo-300"
                          : "border-slate-200 bg-slate-50 hover:border-indigo-300"
                      }`}
                    >
                      <div className="font-semibold text-slate-900 truncate">{m.job_title}</div>
                      <div className="flex items-center justify-between mt-1">
                        <span className="text-indigo-700 font-bold">{m.match_score}% match</span>
                        <span className="text-[11px] text-slate-500">{m.required_coverage_pct}% req</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* Hidden by Default: Developer / Model Accuracy Panel */}
        {showDevMetrics && (
          <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
                  <FlaskConical className="w-5 h-5 text-indigo-600" />
                  Developer View — ML Model Accuracy
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Offline benchmark across {evalData?.benchmark_profile_count || 8} expert-reviewed held-out student profiles.
                </p>
              </div>
              {evalData && (
                <span className="px-3 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs font-bold">
                  NLP Extractor F1: {(evalData.nlp_skill_extraction.micro_f1 * 100).toFixed(1)}%
                </span>
              )}
            </div>

            {loadingEval ? (
              <div className="text-sm text-slate-500 py-8 text-center">Running evaluation benchmark...</div>
            ) : evalData && (
              <>
                <div className="h-52">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData} margin={{ top: 5, right: 10, left: -15, bottom: 5 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="model" tick={{ fontSize: 10.5 }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "11px" }} />
                      <Bar dataKey="Precision@3" fill="#6366f1" radius={[3, 3, 0, 0]} />
                      <Bar dataKey="Recall@3" fill="#0ea5e9" radius={[3, 3, 0, 0]} />
                      <Bar dataKey="NDCG@3" fill="#10b981" radius={[3, 3, 0, 0]} />
                      <Bar dataKey="Top-1 Acc" fill="#f59e0b" radius={[3, 3, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <table className="w-full text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-slate-200 text-left uppercase text-slate-500">
                      <th className="py-2 pr-3">Model</th>
                      <th className="py-2 pr-3">P@3</th>
                      <th className="py-2 pr-3">R@3</th>
                      <th className="py-2 pr-3">NDCG@3</th>
                      <th className="py-2">Top-1</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {evalData.career_matching_comparison.map((row) => (
                      <tr key={row.model}>
                        <td className="py-2 pr-3 font-semibold text-slate-900">{row.model}</td>
                        <td className="py-2 pr-3">{(row.precision_at_3 * 100).toFixed(1)}%</td>
                        <td className="py-2 pr-3">{(row.recall_at_3 * 100).toFixed(1)}%</td>
                        <td className="py-2 pr-3 font-bold text-indigo-700">{(row.ndcg_at_3 * 100).toFixed(1)}%</td>
                        <td className="py-2">{(row.top1_accuracy * 100).toFixed(1)}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            )}
          </div>
        )}
      </div>

      {/* Bottom Row: Full-Width Action-Oriented Job Posting Matcher */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
              <FileText className="w-5 h-5 text-indigo-600" />
              Check Your Fit for Any Real Job Posting
            </h3>
            <p className="text-sm text-slate-500">
              Paste a job description below (or pick a sample posting) to see which skills you already match and which required skills to add next.
            </p>
          </div>
          {sampleJDs.length > 0 && (
            <select
              onChange={(e) => {
                const jd = sampleJDs.find((j) => j.jd_id === e.target.value);
                if (jd) setJdText(jd.description);
              }}
              className="px-3.5 py-2 rounded-xl border border-slate-300 text-xs bg-white font-medium"
              defaultValue=""
            >
              <option value="" disabled>Load a sample job posting...</option>
              {sampleJDs.map((j) => (
                <option key={j.jd_id} value={j.jd_id}>
                  {j.jd_id}: {j.title} ({j.company})
                </option>
              ))}
            </select>
          )}
        </div>

        <textarea
          rows={4}
          value={jdText}
          onChange={(e) => setJdText(e.target.value)}
          className="w-full p-3.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
        />

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={handleExtract}
            disabled={extracting}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition disabled:opacity-60"
          >
            <Sparkles className="w-4 h-4" />
            {extracting ? "Checking Match..." : "Check My Match Against This Job"}
          </button>
          {skillNotice && (
            <span className="text-xs font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 px-3 py-1.5 rounded-lg">
              {skillNotice}
            </span>
          )}
        </div>

        {groupedJD && (
          <div className="grid md:grid-cols-3 gap-4 pt-2">
            {/* 1. Matched Skills */}
            <div className="p-4 rounded-xl bg-emerald-50/70 border border-emerald-200">
              <div className="text-xs font-bold uppercase text-emerald-800 mb-2">
                Matched Skills ({groupedJD.matched.length})
              </div>
              {groupedJD.matched.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {groupedJD.matched.map((s) => (
                    <span
                      key={s.skill_name}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-white border border-emerald-200 text-xs font-semibold text-emerald-900"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                      <span>{s.skill_name} · {s.score}/100</span>
                      {s.isAddedInSession && (
                        <button
                          type="button"
                          disabled
                          className="ml-1 inline-flex items-center px-2 py-0.5 rounded-md bg-emerald-100 text-emerald-800 border border-emerald-200 text-[11px] font-semibold cursor-default"
                        >
                          ✓ Added (Beginner)
                        </button>
                      )}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-emerald-800/80">No matched required skills yet — add or verify skills in Steps 1–2.</p>
              )}
            </div>

            {/* 2. Missing Required Skills (+ Add to My Skills) */}
            <div className="p-4 rounded-xl bg-rose-50/60 border border-rose-200">
              <div className="text-xs font-bold uppercase text-rose-800 mb-2">
                Missing Required Skills ({groupedJD.missingRequired.length})
              </div>
              {groupedJD.missingRequired.length > 0 ? (
                <div className="space-y-2">
                  {groupedJD.missingRequired.map((s) => (
                    <div
                      key={s.skill_name}
                      className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-white border border-rose-200 text-xs"
                    >
                      <span className="inline-flex items-center gap-1.5 font-semibold text-slate-900">
                        <AlertCircle className="w-3.5 h-3.5 text-rose-500 shrink-0" />
                        {s.skill_name}
                      </span>
                      {s.inProfile ? (
                        <span className="text-[11px] font-semibold text-amber-700">
                          {s.score}/100 (needs practice)
                        </span>
                      ) : (
                        <button
                          type="button"
                          disabled={addingSkill === s.skill_name}
                          onClick={() => handleAddSkillToProfile(s.skill_name)}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded-md bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-semibold transition"
                        >
                          <Plus className="w-3 h-3" />
                          {addingSkill === s.skill_name ? "Adding..." : "Add to My Skills"}
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-emerald-700 font-medium">You cover every required skill in this posting!</p>
              )}
            </div>

            {/* 3. Bonus / Nice-to-Have Skills */}
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-xs font-bold uppercase text-slate-600 mb-2">
                Bonus / Nice-to-Have Skills ({groupedJD.bonus.length})
              </div>
              {groupedJD.bonus.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {groupedJD.bonus.map((s) => (
                    <span
                      key={s.skill_name}
                      className="px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-xs font-semibold text-slate-800"
                    >
                      {s.skill_name}
                      {s.score > 0 ? <span className="text-emerald-700"> · {s.score}/100</span> : ""}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500">No separate bonus skills detected in this posting.</p>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
