import React, { useEffect, useMemo, useState } from "react";
import { Save, ShieldAlert, ShieldCheck, ClipboardCheck, Search, ArrowRight, Info, FileUp, X, RotateCcw, Trash2 } from "lucide-react";
import { api } from "../api";
import ResumeUploadModal from "./ResumeUploadModal";

const LEVELS = [
  { label: "Not learned", score: 0 },
  { label: "Beginner", score: 25 },
  { label: "Intermediate", score: 50 },
  { label: "Advanced", score: 75 },
  { label: "Expert", score: 100 },
];

export default function SkillsView({ profile, skillsCatalog, onProfileUpdated, onStartTestForSkill, onNavigate }) {
  const initialDraft = useMemo(() => {
    const map = {};
    for (const us of profile.skills || []) {
      map[us.skill_id] = {
        self_rating: us.self_rating,
        project_experience: us.project_experience || "",
        source: us.source || "manual",
      };
    }
    return map;
  }, [profile.skills]);

  const [draft, setDraft] = useState(initialDraft);
  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("All");
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState("");
  const [confirmResetUnverified, setConfirmResetUnverified] = useState(false);
  const [notice, setNotice] = useState("");
  const [showFormulaTip, setShowFormulaTip] = useState(false);
  const [skipPromptOpen, setSkipPromptOpen] = useState(false);
  const [resumeModalOpen, setResumeModalOpen] = useState(false);

  useEffect(() => {
    setDraft(initialDraft);
  }, [initialDraft]);

  const profileSkillMap = useMemo(() => {
    const m = {};
    for (const s of profile.skills || []) {
      m[s.skill_id] = s;
    }
    return m;
  }, [profile.skills]);

  const categories = useMemo(
    () => ["All", ...Array.from(new Set(skillsCatalog.map((s) => s.category)))],
    [skillsCatalog]
  );

  const filteredSkills = useMemo(() => {
    return skillsCatalog.filter((s) => {
      const catOk = selectedCategory === "All" || s.category === selectedCategory;
      const q = search.trim().toLowerCase();
      const searchOk = !q || s.skill_name.toLowerCase().includes(q) || s.category.toLowerCase().includes(q);
      return catOk && searchOk;
    });
  }, [skillsCatalog, selectedCategory, search]);

  const unverifiedRatedCount = useMemo(() => {
    return (profile.skills || []).filter((s) => s.self_rating > 0 && !s.is_verified).length;
  }, [profile.skills]);

  const resumeSeededCount = useMemo(() => {
    return (profile.skills || []).filter(
      (s) => s.source === "resume" && !s.is_verified && (Number(s.self_rating) > 0 || Boolean(s.project_experience))
    ).length;
  }, [profile.skills]);

  const unverifiedResettableCount = useMemo(() => {
    return (profile.skills || []).filter(
      (s) => !s.is_verified && (Number(s.self_rating) > 0 || Boolean(s.project_experience))
    ).length;
  }, [profile.skills]);

  const updateRating = (skillId, score) => {
    setDraft((prev) => ({
      ...prev,
      [skillId]: {
        self_rating: Number(score),
        project_experience: prev[skillId]?.project_experience || "",
        source: "manual",
      },
    }));
  };

  const updateProject = (skillId, text) => {
    setDraft((prev) => ({
      ...prev,
      [skillId]: {
        self_rating: prev[skillId]?.self_rating ?? 0,
        project_experience: text,
        source: "manual",
      },
    }));
  };

  const handleSaveAll = async () => {
    setSaving(true);
    setNotice("");
    try {
      const payload = Object.entries(draft).map(([skill_id, val]) => ({
        skill_id: Number(skill_id),
        self_rating: val.self_rating,
        project_experience: val.project_experience || "",
        source: val.source || "manual",
      }));
      const updated = await api.saveSkills(payload);
      onProfileUpdated(updated);
      setNotice(`Self-ratings saved (Profile v${updated.profile_version}). Existing test scores were preserved.`);
    } finally {
      setSaving(false);
    }
  };

  const handleResetResumeSeeded = async () => {
    setResetting("resume");
    setNotice("");
    try {
      const updated = await api.resetResumeSeededSkills();
      onProfileUpdated(updated);
      setConfirmResetUnverified(false);
      setNotice(updated.message || "Reset resume-seeded skills (manual & verified skills preserved).");
    } finally {
      setResetting("");
    }
  };

  const handleResetUnverified = async () => {
    setResetting("unverified");
    setNotice("");
    try {
      const updated = await api.resetUnverifiedSkills();
      onProfileUpdated(updated);
      setConfirmResetUnverified(false);
      setNotice(updated.message || "Reset all unverified skills (verified test scores preserved).");
    } finally {
      setResetting("");
    }
  };

  const handleSkipClick = () => {
    if (unverifiedRatedCount > 0) {
      setSkipPromptOpen(true);
    } else {
      onNavigate("career");
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
          <div>
            <h2 className="text-xl font-bold text-slate-900">Step 1 — Self-Assessment & Current Skills</h2>
            <p className="text-sm text-slate-500 mt-1">
              Rate your perceived proficiency (0–100). Unassessed skills stay marked <strong>Unverified</strong>—never treated as zero knowledge.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setResumeModalOpen(true)}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-indigo-200 bg-white hover:bg-indigo-50 text-indigo-700 text-sm font-semibold transition"
            >
              <FileUp className="w-4 h-4" />
              Upload Resume (PDF/DOCX)
            </button>
            <button
              type="button"
              onClick={handleSaveAll}
              disabled={saving}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition"
            >
              <Save className="w-4 h-4" />
              {saving ? "Saving..." : "Save Self-Ratings"}
            </button>
            <button
              type="button"
              onClick={() => onNavigate("assessment")}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold transition"
            >
              Next: Verify Skills
              <ArrowRight className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={handleSkipClick}
              className="px-3 py-2 text-xs font-semibold text-slate-500 hover:text-slate-800 underline underline-offset-2"
            >
              Skip to Career Evaluation
            </button>
          </div>
        </div>

        {skipPromptOpen && (
          <div className="mb-4 p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-sm flex flex-wrap items-center justify-between gap-3">
            <div>
              <strong>{unverifiedRatedCount} rated skill{unverifiedRatedCount > 1 ? "s are" : " is"} still unverified.</strong>{" "}
              Skipping Step 2 (Skill Tests) keeps test confidence low when computing career matches.
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setSkipPromptOpen(false);
                  onNavigate("assessment");
                }}
                className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold"
              >
                Verify Skills First
              </button>
              <button
                type="button"
                onClick={() => {
                  setSkipPromptOpen(false);
                  onNavigate("career");
                }}
                className="px-3.5 py-1.5 rounded-lg bg-white border border-amber-300 hover:bg-amber-100 text-amber-900 text-xs font-semibold"
              >
                Proceed Anyway
              </button>
            </div>
          </div>
        )}

        {notice && (
          <div className="mb-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm">
            {notice}
          </div>
        )}

        {/* Filters & Reset Action Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
          <div className="flex flex-wrap items-center gap-3 flex-1 min-w-[280px]">
            <div className="relative flex-1 min-w-[220px]">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search skills (e.g., Python, SQL, Power BI, Docker)..."
                className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <select
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="px-3.5 py-2 rounded-xl border border-slate-300 text-sm bg-white"
            >
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {resumeSeededCount > 0 && (
              <button
                type="button"
                disabled={Boolean(resetting)}
                onClick={handleResetResumeSeeded}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-amber-300 bg-amber-50 hover:bg-amber-100 text-amber-800 text-xs font-semibold transition disabled:opacity-50"
                title="Reset only skills imported from your resume (keeps manual ratings and verified test scores)"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                {resetting === "resume"
                  ? "Resetting..."
                  : `Undo Resume Seed (${resumeSeededCount})`}
              </button>
            )}

            {unverifiedResettableCount > 0 && (
              confirmResetUnverified ? (
                <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-rose-50 border border-rose-200 text-xs">
                  <span className="font-semibold text-rose-800">
                    Reset {unverifiedResettableCount} unverified skill{unverifiedResettableCount === 1 ? "" : "s"}?
                  </span>
                  <button
                    type="button"
                    disabled={Boolean(resetting)}
                    onClick={handleResetUnverified}
                    className="px-2.5 py-1 rounded-lg bg-rose-600 hover:bg-rose-700 text-white font-semibold disabled:opacity-50"
                  >
                    {resetting === "unverified" ? "Resetting..." : "Confirm"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmResetUnverified(false)}
                    className="px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-slate-600 hover:bg-slate-100 font-semibold"
                  >
                    Cancel
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  disabled={Boolean(resetting)}
                  onClick={() => setConfirmResetUnverified(true)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-rose-200 bg-white hover:bg-rose-50 text-rose-600 text-xs font-semibold transition disabled:opacity-50"
                  title="Reset all unverified self-ratings and notes while preserving Verified Test scores"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  Reset Unverified
                </button>
              )
            )}
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-sm border-collapse">
            <thead>
              <tr className="border-b border-slate-200 text-left text-xs uppercase text-slate-500">
                <th className="py-3 pr-4">Skill</th>
                <th className="py-3 pr-4">Self-Reported Level</th>
                <th className="py-3 pr-4">Verified Test</th>
                <th className="py-3 pr-4 relative">
                  <button
                    type="button"
                    onClick={() => setShowFormulaTip((v) => !v)}
                    onBlur={() => setTimeout(() => setShowFormulaTip(false), 150)}
                    className="inline-flex items-center gap-1 uppercase hover:text-indigo-600 transition"
                    title="How scores are weighted"
                  >
                    Final Score
                    <Info className="w-3.5 h-3.5 text-indigo-500" />
                  </button>
                  {showFormulaTip && (
                    <div className="absolute left-0 top-9 z-20 w-64 p-3 rounded-xl bg-slate-900 text-white text-[11px] normal-case font-normal shadow-xl">
                      <div className="font-semibold text-indigo-300 mb-1">How scores are weighted</div>
                      Verified skills combine self-rating and test score:{" "}
                      <code className="text-emerald-300">0.30 × Self + 0.70 × Test</code>. Unverified skills keep your self-rating until assessed.
                    </div>
                  )}
                </th>
                <th className="py-3 pr-4">Project Experience</th>
                <th className="py-3 text-right">Verify</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredSkills.map((sk) => {
                const existing = profileSkillMap[sk.skill_id];
                const currentSelf = draft[sk.skill_id]?.self_rating ?? 0;
                const currentProj = draft[sk.skill_id]?.project_experience ?? "";
                const verifiedScore = existing?.verified_score;
                const isVerified = existing?.is_verified;
                const finalScore = isVerified
                  ? (0.3 * currentSelf + 0.7 * verifiedScore).toFixed(1)
                  : currentSelf;

                return (
                  <tr key={sk.skill_id} className="hover:bg-slate-50/80">
                    <td className="py-3 pr-4">
                      <div className="font-semibold text-slate-900">{sk.skill_name}</div>
                      <div className="text-xs text-slate-500">{sk.category}</div>
                    </td>
                    <td className="py-3 pr-4">
                      <select
                        value={currentSelf}
                        onChange={(e) => updateRating(sk.skill_id, e.target.value)}
                        className="px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs font-medium bg-white"
                      >
                        {LEVELS.map((lvl) => (
                          <option key={lvl.score} value={lvl.score}>
                            {lvl.label} ({lvl.score})
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="py-3 pr-4">
                      {isVerified ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-semibold">
                          <ShieldCheck className="w-3.5 h-3.5" />
                          {verifiedScore}/100
                        </span>
                      ) : currentSelf > 0 ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-50 text-amber-700 text-xs font-semibold">
                          <ShieldAlert className="w-3.5 h-3.5" />
                          Unverified
                        </span>
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </td>
                    <td className="py-3 pr-4 font-bold text-slate-900">
                      {finalScore}/100
                    </td>
                    <td className="py-3 pr-4">
                      <div className="relative flex items-center w-52">
                        <input
                          type="text"
                          value={currentProj}
                          onChange={(e) => updateProject(sk.skill_id, e.target.value)}
                          placeholder="Optional project note..."
                          className="w-full pl-2.5 pr-7 py-1.5 rounded-lg border border-slate-200 text-xs"
                        />
                        {currentProj && (
                          <button
                            type="button"
                            onClick={() => updateProject(sk.skill_id, "")}
                            aria-label={`Clear project experience for ${sk.skill_name}`}
                            title="Clear project note"
                            className="absolute right-1.5 p-0.5 rounded text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition"
                          >
                            <X className="w-3.5 h-3.5" />
                          </button>
                        )}
                      </div>
                    </td>
                    <td className="py-3 text-right">
                      {sk.has_assessment ? (
                        <button
                          type="button"
                          onClick={() => onStartTestForSkill({ skillId: sk.skill_id, skillName: sk.skill_name })}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-50 hover:bg-indigo-100 text-indigo-700 text-xs font-semibold transition"
                        >
                          <ClipboardCheck className="w-3.5 h-3.5" />
                          {isVerified ? "Retake Test" : "Take Test"}
                        </button>
                      ) : (
                        <span
                          className="inline-flex items-center gap-1 text-xs text-slate-400 cursor-help"
                          title="Assessment bank coming soon — self-rating will be used"
                        >
                          No quiz yet
                          <Info className="w-3.5 h-3.5" />
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      <ResumeUploadModal
        isOpen={resumeModalOpen}
        onClose={() => setResumeModalOpen(false)}
        onProfileUpdated={onProfileUpdated}
        onSeeded={(count, updated) => {
          setNotice(
            `Seeded ${count} skill${count === 1 ? "" : "s"} from resume (Profile v${updated.profile_version}). Higher ratings and verified test scores were protected.`
          );
        }}
      />
    </div>
  );
}
