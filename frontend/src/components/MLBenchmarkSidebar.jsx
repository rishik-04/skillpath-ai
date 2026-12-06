import React, { useEffect, useMemo, useState } from "react";
import {
  FlaskConical,
  Target,
  FileText,
  Sparkles,
  ChevronDown,
  ChevronUp,
  CheckCircle2,
  AlertCircle,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { api } from "../api";

export default function MLBenchmarkSidebar({ profile, roadmap }) {
  const [evalData, setEvalData] = useState(null);
  const [sampleJDs, setSampleJDs] = useState([]);
  const [jdOpen, setJdOpen] = useState(true);
  const [jdText, setJdText] = useState(
    "Looking for a Data Scientist proficient in Python, SQL, Machine Learning (scikit-learn), Statistics, and Data Visualization. Nice to have: Deep Learning with PyTorch and Docker."
  );
  const [extracted, setExtracted] = useState(null);
  const [extracting, setExtracting] = useState(false);

  useEffect(() => {
    Promise.all([api.getMLEvaluation(), api.getSampleJDs()])
      .then(([ev, jds]) => {
        setEvalData(ev);
        setSampleJDs(jds);
      })
      .catch(() => {
        // ignore
      });
  }, []);

  const handleExtract = async () => {
    if (!jdText.trim()) return;
    setExtracting(true);
    try {
      const res = await api.extractJD(jdText);
      setExtracted(res);
    } finally {
      setExtracting(false);
    }
  };

  const matchScore = Number(roadmap?.target_match_score ?? 0);
  const goodThreshold = 60;
  const strongThreshold = 78;
  const verifiedCount = (profile?.skills || []).filter((s) => s.is_verified).length;
  const pointsToStrong = Math.max(0, Number((strongThreshold - matchScore).toFixed(1)));

  const profileSkillNames = useMemo(() => {
    const map = {};
    for (const s of profile?.skills || []) {
      map[s.skill_name] = s.final_score;
    }
    return map;
  }, [profile?.skills]);

  const roadmapSkillSet = useMemo(() => {
    return new Set((roadmap?.items || []).map((i) => i.skill_name));
  }, [roadmap?.items]);

  const chartData = (evalData?.career_matching_comparison || []).map((row) => ({
    name: row.model.includes("TF-IDF")
      ? "TF-IDF"
      : row.model.includes("Semantic")
      ? "Semantic"
      : "Hybrid",
    "NDCG@3": Number((row.ndcg_at_3 * 100).toFixed(1)),
    "P@3": Number((row.precision_at_3 * 100).toFixed(1)),
  }));

  return (
    <aside className="lg:sticky lg:top-20 space-y-4">
      {/* 1. Role Readiness Benchmark */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3.5">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Target className="w-4 h-4 text-indigo-600" />
            Role Readiness Benchmark
          </h3>
          <span className="px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-700 text-xs font-bold">
            {matchScore}%
          </span>
        </div>

        <p className="text-xs text-slate-600">
          Comparing your current readiness for <strong>{roadmap?.target_job_title || "Target Role"}</strong> against entry-level benchmarks.
        </p>

        {/* Threshold Bar */}
        <div className="space-y-1.5">
          <div className="relative h-3 w-full rounded-full bg-slate-100 overflow-hidden">
            <div
              className={`h-full rounded-full transition-all ${
                matchScore >= strongThreshold
                  ? "bg-emerald-500"
                  : matchScore >= goodThreshold
                  ? "bg-sky-500"
                  : "bg-indigo-600"
              }`}
              style={{ width: `${Math.min(100, matchScore)}%` }}
            />
            {/* Good & Strong Markers */}
            <div
              className="absolute top-0 bottom-0 w-0.5 bg-amber-500"
              style={{ left: `${goodThreshold}%` }}
              title="Good Compatibility Threshold (60%)"
            />
            <div
              className="absolute top-0 bottom-0 w-0.5 bg-emerald-700"
              style={{ left: `${strongThreshold}%` }}
              title="Strong Compatibility Threshold (78%)"
            />
          </div>
          <div className="flex justify-between text-[11px] text-slate-500">
            <span>0%</span>
            <span className="text-amber-700 font-medium">Good ({goodThreshold}%)</span>
            <span className="text-emerald-700 font-medium">Strong ({strongThreshold}%)</span>
            <span>100%</span>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2.5 pt-1 text-xs">
          <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
            <div className="text-slate-500">Verified Skills</div>
            <div className="font-bold text-slate-900 text-sm mt-0.5">{verifiedCount}</div>
          </div>
          <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200">
            <div className="text-slate-500">To Strong Tier</div>
            <div className="font-bold text-indigo-700 text-sm mt-0.5">
              {pointsToStrong === 0 ? "Target Met!" : `+${pointsToStrong}% needed`}
            </div>
          </div>
        </div>
      </div>

      {/* 2. Model Evaluation Metrics (TF-IDF vs Semantic vs Hybrid) */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3.5">
        <div>
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <FlaskConical className="w-4 h-4 text-indigo-600" />
            ML Model Evaluation Metrics
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Offline benchmark ({evalData?.benchmark_profile_count || 8} expert-reviewed profiles) powering your recommendations.
          </p>
        </div>

        {evalData ? (
          <>
            <div className="h-36">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 5, right: 8, left: -22, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="P@3" fill="#6366f1" radius={[3, 3, 0, 0]} />
                  <Bar dataKey="NDCG@3" fill="#10b981" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="border-b border-slate-200 text-left text-[10px] uppercase text-slate-500">
                  <th className="py-1.5 pr-2">Model</th>
                  <th className="py-1.5 pr-2">P@3</th>
                  <th className="py-1.5 pr-2">R@3</th>
                  <th className="py-1.5">NDCG@3</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {evalData.career_matching_comparison.map((row) => (
                  <tr key={row.model}>
                    <td className="py-1.5 pr-2 font-semibold text-slate-800">
                      {row.model.replace("Model ", "")}
                    </td>
                    <td className="py-1.5 pr-2">{(row.precision_at_3 * 100).toFixed(0)}%</td>
                    <td className="py-1.5 pr-2">{(row.recall_at_3 * 100).toFixed(0)}%</td>
                    <td className="py-1.5 font-bold text-indigo-700">{(row.ndcg_at_3 * 100).toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>

            <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-between text-xs">
              <span className="text-slate-600 font-medium">NLP JD Extractor (Test Split)</span>
              <span className="font-bold text-emerald-700">
                F1: {(evalData.nlp_skill_extraction.micro_f1 * 100).toFixed(1)}%
              </span>
            </div>
          </>
        ) : (
          <div className="text-xs text-slate-400">Loading evaluation metrics...</div>
        )}
      </div>

      {/* 3. Compact Live JD Skill Extractor Drawer */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
        <button
          type="button"
          onClick={() => setJdOpen((o) => !o)}
          className="w-full flex items-center justify-between text-left"
        >
          <span className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <FileText className="w-4 h-4 text-indigo-600" />
            Live JD Skill Extractor
          </span>
          {jdOpen ? (
            <ChevronUp className="w-4 h-4 text-slate-400" />
          ) : (
            <ChevronDown className="w-4 h-4 text-slate-400" />
          )}
        </button>

        {jdOpen && (
          <div className="space-y-3 pt-1">
            <p className="text-xs text-slate-500">
              Test how well your roadmap covers real job postings.
            </p>

            {sampleJDs.length > 0 && (
              <select
                onChange={(e) => {
                  const jd = sampleJDs.find((j) => j.jd_id === e.target.value);
                  if (jd) setJdText(jd.description);
                }}
                defaultValue=""
                className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs bg-white"
              >
                <option value="" disabled>
                  Load sample JD from corpus...
                </option>
                {sampleJDs.map((j) => (
                  <option key={j.jd_id} value={j.jd_id}>
                    {j.jd_id}: {j.title} ({j.company})
                  </option>
                ))}
              </select>
            )}

            <textarea
              rows={3}
              value={jdText}
              onChange={(e) => setJdText(e.target.value)}
              className="w-full p-2.5 rounded-xl border border-slate-300 text-xs focus:ring-2 focus:ring-indigo-500 outline-none"
            />

            <button
              type="button"
              onClick={handleExtract}
              disabled={extracting}
              className="w-full inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold transition disabled:opacity-60"
            >
              <Sparkles className="w-3.5 h-3.5" />
              {extracting ? "Extracting..." : "Extract Skills & Check Coverage"}
            </button>

            {extracted && (
              <div className="space-y-2.5 pt-1 text-xs">
                <div>
                  <div className="font-bold uppercase text-[10px] text-indigo-700 mb-1">
                    Required ({extracted.required_skills.length})
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {extracted.required_skills.map((s) => {
                      const inProfile = (profileSkillNames[s.skill_name] || 0) >= 60;
                      const inRoadmap = roadmapSkillSet.has(s.skill_name);
                      return (
                        <span
                          key={s.skill_name}
                          className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md border font-medium ${
                            inProfile
                              ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                              : inRoadmap
                              ? "bg-indigo-50 border-indigo-200 text-indigo-800"
                              : "bg-amber-50 border-amber-200 text-amber-800"
                          }`}
                          title={
                            inProfile
                              ? "Covered in your current profile"
                              : inRoadmap
                              ? "Scheduled in your active roadmap"
                              : "Not yet in your profile/roadmap"
                          }
                        >
                          {inProfile ? (
                            <CheckCircle2 className="w-3 h-3" />
                          ) : (
                            <AlertCircle className="w-3 h-3" />
                          )}
                          {s.skill_name}
                        </span>
                      );
                    })}
                  </div>
                </div>

                {extracted.preferred_skills.length > 0 && (
                  <div>
                    <div className="font-bold uppercase text-[10px] text-slate-500 mb-1">
                      Preferred ({extracted.preferred_skills.length})
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {extracted.preferred_skills.map((s) => (
                        <span
                          key={s.skill_name}
                          className="px-2 py-0.5 rounded-md bg-slate-100 border border-slate-200 text-slate-700 font-medium"
                        >
                          {s.skill_name}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </aside>
  );
}
