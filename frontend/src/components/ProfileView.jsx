import React, { useState } from "react";
import { Save, CheckCircle2, ArrowRight, UserCheck, FileUp } from "lucide-react";
import { api } from "../api";
import ResumeUploadModal from "./ResumeUploadModal";

export default function ProfileView({ profile, jobs, onProfileUpdated, onNavigate }) {
  const [form, setForm] = useState({
    name: profile.name || "",
    education: profile.education || "",
    branch: profile.branch || "",
    year: profile.year || "",
    interests: profile.interests || "",
    experience_years: profile.experience_years ?? 0,
    target_job_id: profile.target_job_id || "",
  });
  const [saving, setSaving] = useState(false);
  const [justSaved, setJustSaved] = useState(false);
  const [savedMsg, setSavedMsg] = useState("");
  const [resumeModalOpen, setResumeModalOpen] = useState(false);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setJustSaved(false);
    setSavedMsg("");
    try {
      const updated = await api.updateProfile({
        ...form,
        experience_years: Number(form.experience_years) || 0,
        target_job_id: form.target_job_id ? Number(form.target_job_id) : null,
      });
      onProfileUpdated(updated);
      const timeStr = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
      setSavedMsg(`Saved (Profile v${updated.profile_version}) · ${timeStr}`);
      setJustSaved(true);
      setTimeout(() => setJustSaved(false), 1800);
    } finally {
      setSaving(false);
    }
  };

  const verifiedCount = (profile.skills || []).filter((s) => s.is_verified).length;
  const totalSkills = (profile.skills || []).length;

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
          <div>
            <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <UserCheck className="w-5 h-5 text-indigo-600" />
              Student Registration & Academic Profile
            </h2>
            <p className="text-sm text-slate-500 mt-1">
              Note: Demographic details are never used in ML career ranking—only verified skills and job requirements drive recommendations.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={() => setResumeModalOpen(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-indigo-200 bg-white hover:bg-indigo-50 text-indigo-700 text-xs font-semibold transition"
            >
              <FileUp className="w-3.5 h-3.5" />
              Upload Resume (PDF/DOCX)
            </button>
            <div className="px-3.5 py-2 rounded-xl bg-indigo-50 text-indigo-700 text-xs font-semibold">
              Profile Version v{profile.profile_version}
            </div>
            <div className="px-3.5 py-2 rounded-xl bg-emerald-50 text-emerald-700 text-xs font-semibold">
              {verifiedCount}/{totalSkills} Skills Verified
            </div>
          </div>
        </div>

        <form onSubmit={handleSave} className="grid md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Full Name</label>
            <input
              type="text"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className="w-full px-3.5 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Education</label>
            <input
              type="text"
              value={form.education}
              onChange={(e) => setForm({ ...form, education: e.target.value })}
              placeholder="e.g., B.Tech in Computer Science"
              className="w-full px-3.5 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Branch / Specialization</label>
            <input
              type="text"
              value={form.branch}
              onChange={(e) => setForm({ ...form, branch: e.target.value })}
              className="w-full px-3.5 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Current Year</label>
              <input
                type="text"
                value={form.year}
                onChange={(e) => setForm({ ...form, year: e.target.value })}
                className="w-full px-3.5 py-2 rounded-lg border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Experience (Years)</label>
              <input
                type="number"
                step="0.5"
                min="0"
                value={form.experience_years}
                onChange={(e) => setForm({ ...form, experience_years: e.target.value })}
                className="w-full px-3.5 py-2 rounded-lg border border-slate-300 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Target Career Role</label>
            <select
              value={form.target_job_id}
              onChange={(e) => setForm({ ...form, target_job_id: e.target.value })}
              className="w-full px-3.5 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              <option value="">-- Select Target Job --</option>
              {jobs.map((j) => (
                <option key={j.job_id} value={j.job_id}>
                  {j.title} ({j.category})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Career Interests</label>
            <input
              type="text"
              value={form.interests}
              onChange={(e) => setForm({ ...form, interests: e.target.value })}
              placeholder="e.g., Data Science, Backend APIs, Cloud"
              className="w-full px-3.5 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>

          <div className="md:col-span-2 flex flex-wrap items-center justify-between gap-3 pt-2">
            <div className="flex items-center gap-3">
              <button
                type="submit"
                disabled={saving || justSaved}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition disabled:opacity-60"
              >
                <Save className="w-4 h-4" />
                {saving ? "Saving..." : justSaved ? `Saved (v${profile.profile_version})` : "Save Profile"}
              </button>
              {savedMsg && (
                <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-700 font-semibold">
                  <CheckCircle2 className="w-4 h-4" />
                  {savedMsg}
                </span>
              )}
            </div>
            <button
              type="button"
              onClick={() => onNavigate("skills")}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold transition"
            >
              Step 1: Enter Current Skills
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </form>
      </div>

      {/* 6-step workflow card */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
        <h3 className="text-base font-bold text-slate-900 mb-4">SkillPath AI Dynamic Career Workflow</h3>
        <div className="grid sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
          {[
            { step: "Step 1", title: "Enter Current Skills", desc: "Self-rate proficiency (0–100 scale) & projects", tab: "skills" },
            { step: "Step 2", title: "Skill Assessment", desc: "Take MCQ & code tests to verify knowledge", tab: "assessment" },
            { step: "Step 3", title: "Select Target Job", desc: "Pick from 10 curated industry roles", tab: "career" },
            { step: "Step 4", title: "ML Career Engine", desc: "See matches, alternative roles & skill gaps", tab: "career" },
            { step: "Step 5", title: "Learning Roadmap", desc: "Prerequisite-ordered plan & curated links", tab: "roadmap" },
            { step: "Step 6", title: "Reassess & Evolve", desc: "Retake tests to dynamically raise matches", tab: "assessment" },
          ].map((item) => (
            <button
              key={item.step}
              type="button"
              onClick={() => onNavigate(item.tab)}
              className="text-left p-3.5 rounded-xl border border-slate-200 hover:border-indigo-400 hover:bg-indigo-50/40 transition"
            >
              <div className="font-bold text-indigo-600 uppercase tracking-wider">{item.step}</div>
              <div className="font-semibold text-slate-900 mt-1">{item.title}</div>
              <div className="text-slate-500 mt-1 leading-relaxed">{item.desc}</div>
            </button>
          ))}
        </div>
      </div>

      <ResumeUploadModal
        isOpen={resumeModalOpen}
        onClose={() => setResumeModalOpen(false)}
        onProfileUpdated={onProfileUpdated}
        onSeeded={(count, updated) => {
          setSavedMsg(`Seeded ${count} skill${count === 1 ? "" : "s"} from resume (Profile v${updated.profile_version}).`);
        }}
      />
    </div>
  );
}
