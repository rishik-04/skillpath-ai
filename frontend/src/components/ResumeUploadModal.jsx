import React, { useRef, useState } from "react";
import {
  Upload,
  FileText,
  X,
  ShieldCheck,
  CheckCircle2,
  Briefcase,
  Sparkles,
  AlertCircle,
  RefreshCw,
  Trash2,
} from "lucide-react";
import { api } from "../api";

const RATING_OPTIONS = [
  { label: "Beginner (25)", score: 25 },
  { label: "Intermediate (50)", score: 50 },
  { label: "Advanced (75)", score: 75 },
  { label: "Expert (100)", score: 100 },
];

export default function ResumeUploadModal({ isOpen, onClose, onProfileUpdated, onSeeded }) {
  const fileInputRef = useRef(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [parsing, setParsing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [parsed, setParsed] = useState(null);
  const [parsedProjects, setParsedProjects] = useState([]);
  const [rows, setRows] = useState([]);

  if (!isOpen) return null;

  const cleanSnippetText = (text) =>
    (text || "")
      .replace(/^\[(Project|Internship\/Exp|Resume)\]\s*/i, "")
      .replace(/\.\.\.$/, "")
      .trim()
      .toLowerCase();

  const handleRemoveFile = () => {
    setSelectedFile(null);
    setParsed(null);
    setParsedProjects([]);
    setRows([]);
    setError("");
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const handleReplaceFile = () => {
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
      fileInputRef.current.click();
    }
  };

  const handleFileChange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setSelectedFile(file);
    setError("");
    setParsed(null);
    setParsedProjects([]);
    setRows([]);
    setParsing(true);
    try {
      const res = await api.parseResume(file);
      setParsed(res);
      setParsedProjects(
        (res.experiences || []).map((exp, idx) => ({
          ...exp,
          id: `${idx}-${exp.section || "exp"}`,
        }))
      );
      setRows(
        (res.suggestions || []).map((s) => ({
          ...s,
          checked: Boolean(s.skill_id && !s.is_verified && !s.already_higher),
          chosen_rating: Math.max(Number(s.existing_self_rating || 0), Number(s.recommended_rating || 25)),
          chosen_note: s.project_snippet || s.existing_project_experience || "",
        }))
      );
    } catch (err) {
      setError(err.message || "Failed to parse resume.");
    } finally {
      setParsing(false);
    }
  };

  const handleRemoveProject = (proj) => {
    setParsedProjects((prev) => prev.filter((p) => p.id !== proj.id));
    const removedNorm = cleanSnippetText(proj.snippet);
    if (!removedNorm) return;

    setRows((prev) =>
      prev.map((r) => {
        if (r.is_verified) return r;
        const noteNorm = cleanSnippetText(r.chosen_note);
        if (!noteNorm) return r;
        const matchesRemoved =
          noteNorm === removedNorm ||
          noteNorm.includes(removedNorm.slice(0, 40)) ||
          removedNorm.includes(noteNorm.slice(0, 40));
        if (!matchesRemoved) return r;
        return {
          ...r,
          chosen_note: r.existing_project_experience || "",
        };
      })
    );
  };

  const toggleRow = (idx) => {
    setRows((prev) =>
      prev.map((r, i) => (i === idx && !r.is_verified ? { ...r, checked: !r.checked } : r))
    );
  };

  const selectableRows = rows.filter((r) => Boolean(r.skill_id && !r.is_verified));
  const allSelected = selectableRows.length > 0 && selectableRows.every((r) => r.checked);
  const someSelected = selectableRows.some((r) => r.checked) && !allSelected;

  const handleToggleAll = () => {
    const nextChecked = !allSelected;
    setRows((prev) =>
      prev.map((r) => (r.skill_id && !r.is_verified ? { ...r, checked: nextChecked } : r))
    );
  };

  const updateRowRating = (idx, score) => {
    setRows((prev) =>
      prev.map((r, i) =>
        i === idx
          ? {
              ...r,
              chosen_rating: Math.max(Number(r.existing_self_rating || 0), Number(score)),
            }
          : r
      )
    );
  };

  const updateRowNote = (idx, text) => {
    setRows((prev) => prev.map((r, i) => (i === idx ? { ...r, chosen_note: text } : r)));
  };

  const handleConfirmSave = async () => {
    const selected = rows.filter((r) => r.checked && r.skill_id && !r.is_verified);
    if (selected.length === 0) {
      onClose();
      return;
    }
    setSaving(true);
    setError("");
    try {
      const payload = selected.map((r) => ({
        skill_id: Number(r.skill_id),
        self_rating: Number(r.chosen_rating),
        project_experience: r.chosen_note || "",
        source: "resume",
      }));
      const updated = await api.saveSkills(payload);
      if (onProfileUpdated) {
        onProfileUpdated(updated);
      }
      if (onSeeded) {
        onSeeded(selected.length, updated);
      }
      onClose();
    } catch (err) {
      setError(err.message || "Could not save confirmed resume skills.");
    } finally {
      setSaving(false);
    }
  };

  const selectedCount = rows.filter((r) => r.checked && r.skill_id && !r.is_verified).length;

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl w-full max-w-4xl max-h-[90vh] flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <div>
            <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
              <FileText className="w-5 h-5 text-indigo-600" />
              Resume Parser & Auto-Skill Seeding
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Upload a PDF or DOCX resume to extract technical skills and project/internship snippets. Verified test scores are never overwritten.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body */}
        <div className="p-6 overflow-y-auto space-y-5 flex-1">
          <div className="flex flex-col items-center justify-center border-2 border-dashed border-indigo-200 rounded-2xl p-6 bg-indigo-50/40 transition">
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,.txt"
              onChange={handleFileChange}
              className="hidden"
            />
            {selectedFile ? (
              <div className="flex flex-col items-center text-center space-y-2.5">
                <Upload className="w-7 h-7 text-indigo-600" />
                <span className="text-sm font-semibold text-slate-800">{selectedFile.name}</span>
                <div className="flex flex-wrap items-center justify-center gap-2">
                  <button
                    type="button"
                    disabled={parsing}
                    onClick={handleReplaceFile}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-indigo-200 hover:bg-indigo-50 text-indigo-700 text-xs font-semibold transition disabled:opacity-50"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                    Replace File
                  </button>
                  <button
                    type="button"
                    disabled={parsing}
                    onClick={handleRemoveFile}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-rose-200 hover:bg-rose-50 text-rose-600 text-xs font-semibold transition disabled:opacity-50"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    Remove File
                  </button>
                </div>
              </div>
            ) : (
              <button
                type="button"
                onClick={handleReplaceFile}
                className="flex flex-col items-center justify-center w-full cursor-pointer"
              >
                <Upload className="w-7 h-7 text-indigo-600 mb-2" />
                <span className="text-sm font-semibold text-slate-800">
                  Choose a PDF or DOCX resume file
                </span>
                <span className="text-xs text-slate-500 mt-1">
                  Supports .pdf and .docx (up to 10 MB)
                </span>
              </button>
            )}
          </div>

          {parsing && (
            <div className="p-4 rounded-xl bg-indigo-50 border border-indigo-200 text-indigo-800 text-sm text-center font-medium">
              Extracting text and matching skills & projects via NLP...
            </div>
          )}

          {error && (
            <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {parsed && (
            <>
              <div className="grid sm:grid-cols-3 gap-3 text-xs">
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-slate-500 font-medium">Skills Detected</div>
                  <div className="text-xl font-bold text-indigo-700 mt-0.5">{rows.length}</div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-slate-500 font-medium">Project / Internship Lines</div>
                  <div className="text-xl font-bold text-slate-900 mt-0.5">{parsedProjects.length}</div>
                </div>
                <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200">
                  <div className="text-emerald-700 font-medium">Ready to Seed</div>
                  <div className="text-xl font-bold text-emerald-700 mt-0.5">{selectedCount}</div>
                </div>
              </div>

              {parsedProjects.length > 0 && (
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                  <div className="text-xs font-bold uppercase text-slate-600 flex items-center gap-1.5">
                    <Briefcase className="w-3.5 h-3.5 text-indigo-600" />
                    Projects & Internships Identified
                  </div>
                  <div className="space-y-2 max-h-40 overflow-y-auto pr-1">
                    {parsedProjects.map((exp) => (
                      <div key={exp.id} className="p-2.5 rounded-lg bg-white border border-slate-200 text-xs">
                        <div className="flex items-start justify-between gap-2 mb-1">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-bold uppercase text-[10px]">
                              {exp.section}
                            </span>
                            {exp.skills.map((sk) => (
                              <span key={sk} className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-semibold text-[10px]">
                                {sk}
                              </span>
                            ))}
                          </div>
                          <button
                            type="button"
                            onClick={() => handleRemoveProject(exp)}
                            aria-label="Remove project item"
                            title="Remove project snippet"
                            className="p-1 rounded-md text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition shrink-0"
                          >
                            <X className="w-3.5 h-3.5" />
                          </button>
                        </div>
                        <p className="text-slate-600 leading-snug">{exp.snippet}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {rows.length > 0 ? (
                <div className="overflow-x-auto border border-slate-200 rounded-xl">
                  <table className="w-full text-xs border-collapse">
                    <thead>
                      <tr className="bg-slate-50 border-b border-slate-200 text-left uppercase text-slate-500">
                        <th className="py-2.5 px-3">
                          <label className="inline-flex items-center gap-1.5 cursor-pointer select-none" title="Select All / Clear All">
                            <input
                              type="checkbox"
                              checked={allSelected}
                              disabled={selectableRows.length === 0}
                              ref={(el) => {
                                if (el) el.indeterminate = someSelected;
                              }}
                              onChange={handleToggleAll}
                              className="rounded border-slate-300 text-indigo-600"
                            />
                            <span>Add</span>
                          </label>
                        </th>
                        <th className="py-2.5 px-3">Skill</th>
                        <th className="py-2.5 px-3">Resume Context</th>
                        <th className="py-2.5 px-3">Suggested Rating</th>
                        <th className="py-2.5 px-3">Project Experience Note</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {rows.map((r, idx) => (
                        <tr key={r.skill_name} className={r.is_verified ? "bg-emerald-50/30" : ""}>
                          <td className="py-2.5 px-3">
                            <input
                              type="checkbox"
                              checked={r.checked}
                              disabled={r.is_verified || !r.skill_id}
                              onChange={() => toggleRow(idx)}
                              className="rounded border-slate-300 text-indigo-600"
                            />
                          </td>
                          <td className="py-2.5 px-3">
                            <div className="font-bold text-slate-900">{r.skill_name}</div>
                            <div className="text-[11px] text-slate-500">{r.category}</div>
                            {r.is_verified ? (
                              <span className="inline-flex items-center gap-1 mt-1 px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 text-[10px] font-semibold">
                                <ShieldCheck className="w-3 h-3" />
                                Verified ({r.verified_score}/100) · Protected
                              </span>
                            ) : r.already_higher ? (
                              <span className="inline-block mt-1 px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 text-[10px] font-semibold">
                                Existing ({r.existing_self_rating}) ≥ Suggested
                              </span>
                            ) : null}
                          </td>
                          <td className="py-2.5 px-3">
                            <div className="flex flex-wrap gap-1">
                              {(r.sections || []).map((sec) => (
                                <span key={sec} className="px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 text-[10px] font-semibold uppercase">
                                  {sec}
                                </span>
                              ))}
                            </div>
                          </td>
                          <td className="py-2.5 px-3">
                            <select
                              value={r.chosen_rating}
                              disabled={r.is_verified}
                              onChange={(e) => updateRowRating(idx, e.target.value)}
                              className="px-2 py-1 rounded-lg border border-slate-300 bg-white text-xs font-medium disabled:bg-slate-100"
                            >
                              {RATING_OPTIONS.map((opt) => (
                                <option
                                  key={opt.score}
                                  value={opt.score}
                                  disabled={opt.score < Number(r.existing_self_rating || 0)}
                                >
                                  {opt.label}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td className="py-2.5 px-3">
                            <input
                              type="text"
                              value={r.chosen_note}
                              disabled={r.is_verified}
                              onChange={(e) => updateRowNote(idx, e.target.value)}
                              className="w-56 px-2 py-1 rounded-lg border border-slate-200 text-xs disabled:bg-slate-100"
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm">
                  No matching technical skills were detected in this document.
                </div>
              )}
            </>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-slate-200 bg-slate-50 flex items-center justify-between gap-3">
          <span className="text-xs text-slate-500 flex items-center gap-1.5">
            <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
            Higher self-ratings and verified assessment scores are automatically protected.
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl border border-slate-300 bg-white hover:bg-slate-100 text-xs font-semibold text-slate-700"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={saving || parsing || selectedCount === 0}
              onClick={handleConfirmSave}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold disabled:opacity-50"
            >
              <CheckCircle2 className="w-4 h-4" />
              {saving ? "Saving..." : `Confirm & Seed ${selectedCount} Skill${selectedCount === 1 ? "" : "s"}`}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
