import React, { useEffect, useMemo, useState } from "react";
import {
  Play,
  CheckCircle2,
  XCircle,
  Award,
  History,
  ArrowRight,
  TrendingUp,
  BarChart3,
  Shuffle,
  Sparkles,
  Info,
} from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  BarChart,
  Bar,
} from "recharts";
import { api } from "../api";

const TYPE_LABELS = {
  mcq: "MCQ",
  output_prediction: "Output Prediction",
  find_error: "Find the Error",
  code: "Code-Based",
  scenario: "Scenario-Based",
  conceptual: "Conceptual",
};

export default function AssessmentView({
  profile = null,
  jobs = [],
  skillsCatalog,
  preselectedSkill,
  onClearPreselection,
  onAssessmentCompleted,
  onNavigate,
}) {
  const testableSkills = skillsCatalog.filter((s) => s.has_assessment);

  const findMatchingSkillId = (target) => {
    if (!target || !testableSkills.length) return null;
    const byId = testableSkills.find(
      (s) => target.skillId != null && Number(s.skill_id) === Number(target.skillId)
    );
    if (byId) return String(byId.skill_id);
    if (target.skillName) {
      const lower = target.skillName.trim().toLowerCase();
      const byName = testableSkills.find((s) => s.skill_name.toLowerCase() === lower);
      if (byName) return String(byName.skill_id);
    }
    return null;
  };

  const [selectedSkillId, setSelectedSkillId] = useState(() => {
    const matched = findMatchingSkillId(preselectedSkill);
    if (matched) return matched;
    return testableSkills[0] ? String(testableSkills[0].skill_id) : "";
  });
  const [unbankedNotice, setUnbankedNotice] = useState("");
  const [difficulty, setDifficulty] = useState("Mixed");
  const [session, setSession] = useState(null);
  const [answers, setAnswers] = useState({});
  const [result, setResult] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [showWeightInfo, setShowWeightInfo] = useState(false);

  useEffect(() => {
    if (!testableSkills.length) return;
    if (preselectedSkill) {
      const matched = findMatchingSkillId(preselectedSkill);
      if (matched) {
        setSelectedSkillId(matched);
        setUnbankedNotice("");
      } else {
        setUnbankedNotice(
          `Assessment bank for ${preselectedSkill.skillName || "this skill"} is coming soon — update your self-rating in Step 1 or select another skill below.`
        );
        if (!selectedSkillId) {
          setSelectedSkillId(String(testableSkills[0].skill_id));
        }
      }
    } else if (!selectedSkillId) {
      setSelectedSkillId(String(testableSkills[0].skill_id));
    }
  }, [preselectedSkill, skillsCatalog]);

  const loadAnalyticsAndHistory = async (skillId) => {
    try {
      const [h, a] = await Promise.all([
        api.getAssessmentHistory(),
        skillId ? api.getAssessmentAnalytics(Number(skillId)) : Promise.resolve(null),
      ]);
      setHistory(h);
      setAnalytics(a);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadAnalyticsAndHistory(selectedSkillId);
  }, [selectedSkillId]);

  const handleStart = async () => {
    if (!selectedSkillId) return;
    setError("");
    setResult(null);
    setLoading(true);
    try {
      const data = await api.startAssessment(Number(selectedSkillId), difficulty);
      setSession(data);
      setAnswers({});
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async () => {
    if (!session) return;
    setError("");
    setLoading(true);
    try {
      const payload = {
        assessment_id: session.assessment_id,
        skill_id: session.skill_id,
        difficulty: session.difficulty,
        answers: session.questions.map((q) => ({
          question_id: q.question_id,
          selected_answer: answers[q.question_id] || "",
        })),
      };
      const res = await api.submitAssessment(payload);
      setResult(res);
      setSession(null);
      await loadAnalyticsAndHistory(session.skill_id);
      onAssessmentCompleted();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const selectedMeta = testableSkills.find((s) => Number(s.skill_id) === Number(selectedSkillId));

  const activeTargetJob = useMemo(() => {
    if (!jobs?.length) return null;
    return jobs.find((j) => Number(j.job_id) === Number(profile?.target_job_id)) || jobs[0];
  }, [jobs, profile?.target_job_id]);

  const recommendedNextTests = useMemo(() => {
    if (!testableSkills.length) return [];
    const testableById = new Map(testableSkills.map((s) => [Number(s.skill_id), s]));
    const verifiedIds = new Set(
      (profile?.skills || []).filter((s) => s.is_verified).map((s) => Number(s.skill_id))
    );

    const picked = [];
    const seenIds = new Set();

    if (activeTargetJob?.skills?.length) {
      const rankedTargetSkills = [...activeTargetJob.skills]
        .filter((js) => testableById.has(Number(js.skill_id)) && !verifiedIds.has(Number(js.skill_id)))
        .sort((a, b) => {
          if (Boolean(a.is_required) !== Boolean(b.is_required)) {
            return a.is_required ? -1 : 1;
          }
          if ((b.importance || 0) !== (a.importance || 0)) {
            return (b.importance || 0) - (a.importance || 0);
          }
          return (b.required_level || 0) - (a.required_level || 0);
        });

      for (const js of rankedTargetSkills) {
        const meta = testableById.get(Number(js.skill_id));
        if (meta && !seenIds.has(meta.skill_id)) {
          picked.push({
            ...meta,
            required_level: js.required_level,
            is_required: js.is_required,
          });
          seenIds.add(meta.skill_id);
          if (picked.length === 3) break;
        }
      }
    }

    if (picked.length < 3) {
      for (const sk of testableSkills) {
        if (!verifiedIds.has(Number(sk.skill_id)) && !seenIds.has(sk.skill_id)) {
          picked.push(sk);
          seenIds.add(sk.skill_id);
          if (picked.length === 3) break;
        }
      }
    }

    return picked;
  }, [testableSkills, activeTargetJob, profile?.skills]);

  return (
    <div className="space-y-6">
      {/* Start Test Panel */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 className="text-xl font-bold text-slate-900">Step 2 — Dynamic Technical Skill Assessment</h2>
            <div className="flex flex-wrap items-center gap-2 text-sm text-slate-500 mt-1">
              <span>
                Every attempt dynamically samples fresh, topic-balanced questions across MCQs, output prediction, error finding, code, scenario, and conceptual formats.
              </span>
              <div className="relative inline-block">
                <button
                  type="button"
                  onClick={() => setShowWeightInfo((v) => !v)}
                  onBlur={() => setTimeout(() => setShowWeightInfo(false), 150)}
                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-100 hover:bg-indigo-50 text-xs font-semibold text-indigo-700 transition"
                >
                  <Info className="w-3.5 h-3.5" />
                  How scores are weighted
                </button>
                {showWeightInfo && (
                  <div className="absolute left-0 top-7 z-20 w-72 p-3 rounded-xl bg-slate-900 text-white text-xs shadow-xl">
                    Updated proficiency blends self-assessment (30%) and verified test performance (70%):{" "}
                    <code className="text-emerald-300">S_final = 0.30 × S_self + 0.70 × S_test</code>.
                  </div>
                )}
              </div>
            </div>
          </div>
          {selectedMeta && (
            <div className="px-3.5 py-2 rounded-xl bg-indigo-50 border border-indigo-200 text-xs font-semibold text-indigo-700 flex items-center gap-1.5">
              <Shuffle className="w-3.5 h-3.5" />
              Bank: {selectedMeta.question_count} Qs · {selectedMeta.questions_per_attempt || selectedMeta.question_count} Qs/attempt
            </div>
          )}
        </div>

        <div className="mt-5 flex flex-wrap items-end gap-4">
          <div className="flex-1 min-w-[240px]">
            <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Skill to Assess</label>
            <select
              value={String(selectedSkillId)}
              onChange={(e) => {
                setSelectedSkillId(e.target.value);
                setUnbankedNotice("");
                if (onClearPreselection) onClearPreselection();
              }}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm bg-white"
            >
              {testableSkills.map((sk) => (
                <option key={sk.skill_id} value={String(sk.skill_id)}>
                  {sk.skill_name} ({sk.question_count} bank · {sk.questions_per_attempt || sk.question_count} per attempt)
                </option>
              ))}
            </select>
          </div>

          <div className="w-48">
            <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Difficulty</label>
            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm bg-white"
            >
              <option value="Mixed">Mixed (Balanced)</option>
              <option value="Beginner">Beginner</option>
              <option value="Intermediate">Intermediate</option>
              <option value="Advanced">Advanced</option>
            </select>
          </div>

          <button
            type="button"
            onClick={handleStart}
            disabled={loading || !selectedSkillId}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition disabled:opacity-60"
          >
            <Play className="w-4 h-4" />
            {analytics?.total_attempts > 0 ? "Retake with Fresh Questions" : "Start Assessment"}
          </button>
        </div>

        {unbankedNotice && (
          <div className="mt-4 p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-sm">
            {unbankedNotice}
          </div>
        )}

        {error && (
          <div className="mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm">
            {error}
          </div>
        )}
      </div>

      {/* Active Quiz Session */}
      {session && (
        <div className="bg-white rounded-2xl border border-indigo-200 p-6 shadow-sm space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4">
            <div>
              <h3 className="text-lg font-bold text-slate-900">
                {session.title} — Attempt #{session.attempt_number}
              </h3>
              <p className="text-xs text-slate-500">
                Difficulty: {session.difficulty} · {session.questions.length} Questions selected from {session.bank_size}-question bank · {session.fresh_question_count} unseen questions · {session.topics_covered?.length} topics covered
              </p>
            </div>
            <span className="px-3 py-1 rounded-full bg-indigo-50 text-indigo-700 text-xs font-semibold">
              {Object.keys(answers).length}/{session.questions.length} Answered
            </span>
          </div>

          {session.questions.map((q, idx) => (
            <div key={q.question_id} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-bold uppercase text-indigo-600">
                  Question {idx + 1} · {q.topic}
                </span>
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 rounded bg-white border border-slate-200 text-[11px] font-semibold text-slate-700">
                    {TYPE_LABELS[q.question_type] || q.question_type}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-indigo-50 text-[11px] font-semibold text-indigo-700">
                    {q.difficulty}
                  </span>
                </div>
              </div>
              <p className="font-medium text-slate-900 text-sm">{q.question_text}</p>
              {q.code_snippet && (
                <pre className="p-3 rounded-lg bg-slate-900 text-slate-100 text-xs overflow-x-auto">
                  <code>{q.code_snippet}</code>
                </pre>
              )}
              <div className="space-y-2">
                {q.options.map((opt) => (
                  <label
                    key={opt}
                    className={`flex items-center gap-3 p-3 rounded-lg border cursor-pointer text-sm transition ${
                      answers[q.question_id] === opt
                        ? "border-indigo-500 bg-indigo-50 text-indigo-900 font-medium"
                        : "border-slate-200 bg-white hover:border-slate-300"
                    }`}
                  >
                    <input
                      type="radio"
                      name={`q-${q.question_id}`}
                      checked={answers[q.question_id] === opt}
                      onChange={() => setAnswers({ ...answers, [q.question_id]: opt })}
                    />
                    <span>{opt}</span>
                  </label>
                ))}
              </div>
            </div>
          ))}

          <div className="flex justify-end">
            <button
              type="button"
              onClick={handleSubmit}
              disabled={loading || Object.keys(answers).length < session.questions.length}
              className="px-6 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold transition disabled:opacity-50"
            >
              Submit Attempt #{session.attempt_number} & Update Analytics
            </button>
          </div>
        </div>
      )}

      {/* Post-Submission Assessment Performance Analytics */}
      {result && (
        <div className="bg-white rounded-2xl border border-emerald-200 p-6 shadow-sm space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="p-3 rounded-xl bg-emerald-100 text-emerald-700">
                <Award className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-lg font-bold text-slate-900">
                  {result.skill_name} (Attempt #{result.attempt_number}) — Verified Proficiency: {result.final_score}/100
                </h3>
                <p className="text-sm text-slate-600">
                  Formula: <span className="font-mono font-semibold">{result.formula}</span>{" "}
                  ({result.delta >= 0 ? `+${result.delta}` : result.delta} proficiency pts · Profile v{result.profile_version})
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onNavigate("roadmap")}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700"
              >
                View Updated Roadmap
              </button>
              <button
                type="button"
                onClick={() => onNavigate("career")}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-900 text-white text-sm font-semibold hover:bg-slate-800"
              >
                View Career Matches
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Automatic ML Recalculation Banner */}
          {result.updated_career_summary?.target_job_title && (
            <div className="p-3.5 rounded-xl bg-indigo-50 border border-indigo-200 text-sm text-indigo-900 flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-indigo-600 shrink-0" />
              <span>
                ML Engine automatically recalculated your career readiness for <strong>{result.updated_career_summary.target_job_title}</strong>:{" "}
                <strong>{result.updated_career_summary.target_match_score}% match</strong>
                {result.updated_career_summary.roadmap_updated ? " and updated your learning roadmap." : "."}
              </span>
            </div>
          )}

          {/* KPI Cards: Previous Score, Current Score, Improvement %, Correct/Incorrect, Updated Proficiency */}
          <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3 text-center">
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-xs text-slate-500">Previous Test Score</div>
              <div className="text-xl font-bold text-slate-900">
                {result.previous_score !== null ? `${result.previous_score}/100` : "First Attempt"}
              </div>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-xs text-slate-500">Current Test Score</div>
              <div className="text-xl font-bold text-indigo-700">{result.test_score}/100</div>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-xs text-slate-500">Improvement</div>
              <div
                className={`text-xl font-bold ${
                  (result.improvement_points ?? 0) >= 0 ? "text-emerald-600" : "text-rose-600"
                }`}
              >
                {result.improvement_points !== null
                  ? `${result.improvement_points >= 0 ? "+" : ""}${result.improvement_points} pts (${result.improvement_pct >= 0 ? "+" : ""}${result.improvement_pct}%)`
                  : "Baseline"}
              </div>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200">
              <div className="text-xs text-slate-500">Correct / Incorrect</div>
              <div className="text-xl font-bold text-slate-900">
                <span className="text-emerald-600">{result.correct_count}</span> /{" "}
                <span className="text-rose-600">{result.incorrect_count}</span>
              </div>
            </div>
            <div className="p-3.5 rounded-xl bg-indigo-50 border border-indigo-200">
              <div className="text-xs text-indigo-600 font-semibold">Updated Proficiency</div>
              <div className="text-xl font-bold text-indigo-700">{result.final_score}/100</div>
            </div>
          </div>

          {/* Strongest & Weakest Topics */}
          <div className="grid md:grid-cols-2 gap-4">
            <div className="p-4 rounded-xl bg-emerald-50/70 border border-emerald-200">
              <div className="text-xs font-bold uppercase text-emerald-700 mb-2">Strongest Topics</div>
              {result.strongest_topics.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {result.strongest_topics.map((t) => (
                    <span key={t.topic} className="px-2.5 py-1 rounded-lg bg-white border border-emerald-200 text-xs font-semibold text-emerald-900">
                      {t.topic}: {t.accuracy}% ({t.correct}/{t.total})
                    </span>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-emerald-800">Keep practicing to build strong topics.</p>
              )}
            </div>
            <div className="p-4 rounded-xl bg-rose-50/70 border border-rose-200">
              <div className="text-xs font-bold uppercase text-rose-700 mb-2">Weakest Topics (Focus Areas)</div>
              {result.weakest_topics.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {result.weakest_topics.map((t) => (
                    <span key={t.topic} className="px-2.5 py-1 rounded-lg bg-white border border-rose-200 text-xs font-semibold text-rose-900">
                      {t.topic}: {t.accuracy}% ({t.correct}/{t.total})
                    </span>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-rose-800">No weak topics (&lt;70%) in this attempt!</p>
              )}
            </div>
          </div>

          {/* Question-by-question Explanations */}
          <div className="space-y-3">
            {result.feedback.map((item, idx) => (
              <div
                key={idx}
                className={`p-3.5 rounded-xl border text-sm ${
                  item.is_correct ? "bg-emerald-50/50 border-emerald-200" : "bg-rose-50/50 border-rose-200"
                }`}
              >
                <div className="flex items-start gap-2">
                  {item.is_correct ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 mt-0.5 shrink-0" />
                  ) : (
                    <XCircle className="w-4 h-4 text-rose-600 mt-0.5 shrink-0" />
                  )}
                  <div>
                    <div className="text-xs font-bold text-slate-500 uppercase">
                      {item.topic} · {TYPE_LABELS[item.question_type] || item.question_type} · {item.difficulty}
                    </div>
                    <div className="font-semibold text-slate-900">{item.question_text}</div>
                    <div className="text-xs text-slate-600 mt-1">
                      Your answer: <strong>{item.selected_answer}</strong> · Correct: <strong>{item.correct_answer}</strong>
                    </div>
                    <div className="text-xs text-slate-700 mt-1">{item.explanation}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Cumulative Skill Analytics Dashboard */}
      {analytics && analytics.total_attempts > 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
              <BarChart3 className="w-5 h-5 text-indigo-600" />
              {analytics.skill_name} Performance Analytics ({analytics.total_attempts} Attempt{analytics.total_attempts > 1 ? "s" : ""})
            </h3>
            <span className="px-3 py-1 rounded-full bg-indigo-50 text-indigo-700 text-xs font-semibold">
              Latest Verified Proficiency: {analytics.verified_proficiency}/100
            </span>
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            <div>
              <div className="text-xs font-bold uppercase text-slate-500 mb-2 flex items-center gap-1.5">
                <TrendingUp className="w-3.5 h-3.5 text-emerald-600" />
                Attempt Score Progression
              </div>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={analytics.attempts.map((a) => ({
                      attempt: `Attempt ${a.attempt_number}`,
                      Score: a.score,
                    }))}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="attempt" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Line type="monotone" dataKey="Score" stroke="#4f46e5" strokeWidth={2.5} dot={{ r: 4 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div>
              <div className="text-xs font-bold uppercase text-slate-500 mb-2">
                Cumulative Topic Accuracy (%)
              </div>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={analytics.topic_breakdown.map((t) => ({
                      topic: t.topic.length > 16 ? `${t.topic.slice(0, 14)}..` : t.topic,
                      Accuracy: t.accuracy,
                    }))}
                    margin={{ top: 5, right: 10, left: -15, bottom: 25 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="topic" angle={-20} textAnchor="end" interval={0} tick={{ fontSize: 10 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="Accuracy" fill="#10b981" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Full Attempt History */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
        <h3 className="text-base font-bold text-slate-900 flex items-center gap-2 mb-3">
          <History className="w-4 h-4 text-indigo-600" />
          All Saved Assessment Attempts
        </h3>
        {history.length === 0 ? (
          <div className="space-y-3">
            {recommendedNextTests.length > 0 && (
              <div className="p-3.5 rounded-xl bg-indigo-50/70 border border-indigo-200 flex flex-wrap items-center justify-between gap-3">
                <div className="text-xs font-semibold text-indigo-900">
                  Recommended Next Tests{activeTargetJob ? ` for ${activeTargetJob.title}` : ""}:
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {recommendedNextTests.map((sk) => {
                    const isSelected = Number(selectedSkillId) === Number(sk.skill_id);
                    return (
                      <button
                        key={sk.skill_id}
                        type="button"
                        onClick={() => {
                          setSelectedSkillId(String(sk.skill_id));
                          setUnbankedNotice("");
                          if (onClearPreselection) onClearPreselection();
                        }}
                        className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold border transition ${
                          isSelected
                            ? "bg-indigo-600 text-white border-indigo-600 shadow-sm"
                            : "bg-white text-indigo-700 border-indigo-200 hover:bg-indigo-100"
                        }`}
                      >
                        <span>{sk.skill_name}</span>
                        {sk.required_level ? (
                          <span className={`text-[10px] ${isSelected ? "text-indigo-100" : "text-slate-500"}`}>
                            · Target {Math.round(sk.required_level)}
                          </span>
                        ) : null}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
            <p className="text-sm text-slate-500">
              No assessments taken yet. Click a recommended skill pill above or pick a skill at the top to verify your proficiency.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
                  <th className="py-2 pr-4">Skill</th>
                  <th className="py-2 pr-4">Attempt</th>
                  <th className="py-2 pr-4">Previous</th>
                  <th className="py-2 pr-4">Score</th>
                  <th className="py-2 pr-4">Change</th>
                  <th className="py-2 pr-4">Correct / Wrong</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {history.map((h) => (
                  <tr key={h.result_id}>
                    <td className="py-2.5 pr-4 font-medium text-slate-900">{h.skill_name}</td>
                    <td className="py-2.5 pr-4 text-slate-600">Attempt #{h.attempt_number}</td>
                    <td className="py-2.5 pr-4 text-slate-500">
                      {h.previous_score !== null ? `${h.previous_score}%` : "—"}
                    </td>
                    <td className="py-2.5 pr-4 font-bold text-indigo-700">{h.score}%</td>
                    <td className="py-2.5 pr-4 font-semibold">
                      {h.improvement_points !== null ? (
                        <span className={h.improvement_points >= 0 ? "text-emerald-600" : "text-rose-600"}>
                          {h.improvement_points >= 0 ? `+${h.improvement_points}` : h.improvement_points} pts
                        </span>
                      ) : (
                        <span className="text-slate-400">Baseline</span>
                      )}
                    </td>
                    <td className="py-2.5 pr-4 text-slate-600">
                      {h.correct_count} / {h.incorrect_count} (of {h.total_questions})
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
