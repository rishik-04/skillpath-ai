import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  Map,
  RefreshCw,
  ExternalLink,
  CheckCircle2,
  Clock,
  Circle,
  ClipboardCheck,
  Lock,
  Image as ImageIcon,
  FileDown,
  GitBranch,
  List,
  ListChecks,
} from "lucide-react";
import { api } from "../api";
import VisualRoadmapFlowchart from "./VisualRoadmapFlowchart";
import { downloadRoadmapAsPdf, downloadRoadmapAsPng } from "../utils/roadmapExport";

export default function RoadmapView({
  profile,
  jobs,
  onProfileUpdated,
  onStartTestForSkill,
}) {
  const resolvedProfileJobId = Number(profile.target_job_id || jobs[0]?.job_id || 0);
  const [targetJobId, setTargetJobId] = useState(resolvedProfileJobId);
  const [roadmap, setRoadmap] = useState(null);
  const [viewMode, setViewMode] = useState("visual"); // "visual" (flowchart + stages) or "stages" (compact)
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState("");
  const [notice, setNotice] = useState("");
  const checklistStorageKey = `skillpath_deliverables_${profile?.user_id || "guest"}`;
  const [checkedDeliverables, setCheckedDeliverables] = useState(() => {
    try {
      const saved = localStorage.getItem(checklistStorageKey);
      return saved ? JSON.parse(saved) : {};
    } catch {
      return {};
    }
  });
  const svgRef = useRef(null);
  const flowchartContainerRef = useRef(null);

  const syncOrGenerateRoadmap = async (desiredJobId) => {
    if (!desiredJobId) return;
    setLoading(true);
    try {
      const existing = await api.getRoadmap();
      const matchesTarget =
        existing &&
        existing.roadmap_id &&
        Number(existing.target_job_id) === Number(desiredJobId) &&
        Number(existing.profile_version) === Number(profile.profile_version);

      if (matchesTarget) {
        setRoadmap(existing);
      } else {
        const generated = await api.generateRoadmap(Number(desiredJobId));
        setRoadmap(generated);
      }
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  // Keep dropdown & displayed roadmap strictly synchronized with active profile target job and version
  useEffect(() => {
    setTargetJobId(resolvedProfileJobId);
    syncOrGenerateRoadmap(resolvedProfileJobId);
  }, [resolvedProfileJobId, profile.profile_version]);

  // Reset scroll viewport cleanly when switching back to visual flowchart
  useLayoutEffect(() => {
    if (viewMode === "visual") {
      window.scrollTo({ top: 0, behavior: "instant" });
      if (flowchartContainerRef.current) {
        flowchartContainerRef.current.scrollTo({ top: 0, left: 0, behavior: "instant" });
      }
    }
  }, [viewMode]);

  const handleGenerate = async (jobIdOverride = null) => {
    const chosenId = Number(jobIdOverride ?? targetJobId);
    if (!chosenId) return;
    setLoading(true);
    setNotice("");
    try {
      const data = await api.generateRoadmap(chosenId);
      setRoadmap(data);
      const updatedProfile = await api.getProfile();
      if (onProfileUpdated) {
        onProfileUpdated(updatedProfile);
      }
      setNotice(`Synced personalized visual & stage roadmap for ${data.target_job_title} (Profile v${data.profile_version}).`);
    } finally {
      setLoading(false);
    }
  };

  const handleRoleDropdownChange = async (e) => {
    const newJobId = Number(e.target.value);
    setTargetJobId(newJobId);
    await handleGenerate(newJobId);
  };

  const handleStatusChange = async (itemId, newStatus) => {
    setNotice("");
    const res = await api.updateRoadmapStageStatus(itemId, newStatus);
    setNotice(res.notice);
    const refreshed = await api.getRoadmap();
    if (refreshed && refreshed.roadmap_id) {
      setRoadmap(refreshed);
    }
  };

  const handleResourceClick = async (item) => {
    // Only auto-advance stages currently in 'not_started'; never downgrade 'completed'
    if (!item || item.status !== "not_started") return;

    const prevRoadmap = roadmap;
    // Optimistically sync both stage cards and Visual Flowchart node
    setRoadmap((curr) => {
      if (!curr || !curr.items) return curr;
      return {
        ...curr,
        items: curr.items.map((it) =>
          it.item_id === item.item_id ? { ...it, status: "in_progress" } : it
        ),
      };
    });

    try {
      const res = await api.updateRoadmapStageStatus(item.item_id, "in_progress");
      setNotice(res.notice);
    } catch {
      setRoadmap(prevRoadmap);
    }
  };

  const handleToggleDeliverable = (item, idx) => {
    const key = `${item.skill_id}:${idx}`;
    const willBeChecked = !checkedDeliverables[key];
    setCheckedDeliverables((prev) => {
      const next = { ...prev, [key]: willBeChecked };
      try {
        localStorage.setItem(checklistStorageKey, JSON.stringify(next));
      } catch {
        // ignore storage quota errors
      }
      return next;
    });
    if (willBeChecked && item.status === "not_started") {
      handleResourceClick(item);
    }
  };

  const handleDownloadPng = async () => {
    if (!svgRef.current) return;
    setExporting("png");
    try {
      const slug = (roadmap?.target_job_title || "career").toLowerCase().replace(/\s+/g, "-");
      await downloadRoadmapAsPng(svgRef.current, `skillpath-${slug}-roadmap.png`);
    } finally {
      setExporting("");
    }
  };

  const handleDownloadPdf = async () => {
    if (!svgRef.current) return;
    setExporting("pdf");
    try {
      const slug = (roadmap?.target_job_title || "career").toLowerCase().replace(/\s+/g, "-");
      await downloadRoadmapAsPdf(svgRef.current, `skillpath-${slug}-roadmap.pdf`);
    } finally {
      setExporting("");
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
                <Map className="w-5 h-5 text-indigo-600" />
                Steps 5 & 6 — Personalized Learning Roadmap & Visual Flowchart
              </h2>
              <p className="text-sm text-slate-500 mt-1">
                Automatically synced with your active target role and verified skill gaps. Export the flowchart as PNG or PDF, or update module progress below.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <select
                value={targetJobId}
                onChange={handleRoleDropdownChange}
                className="px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm bg-white font-medium"
              >
                {jobs.map((j) => (
                  <option key={j.job_id} value={j.job_id}>
                    {j.title}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={() => handleGenerate()}
                disabled={loading}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition"
              >
                <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
                {roadmap ? "Regenerate Roadmap" : "Generate Roadmap"}
              </button>
            </div>
          </div>

          {/* Visual Roadmap & Export Action Bar */}
          {roadmap && roadmap.items && roadmap.items.length > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-slate-100">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => setViewMode("visual")}
                  className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold transition ${
                    viewMode === "visual"
                      ? "bg-slate-900 text-white shadow-sm"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                  }`}
                >
                  <GitBranch className="w-4 h-4" />
                  View Visual Roadmap
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode("stages")}
                  className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold transition ${
                    viewMode === "stages"
                      ? "bg-slate-900 text-white shadow-sm"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                  }`}
                >
                  <List className="w-4 h-4" />
                  Stages Only (Compact)
                </button>
              </div>

              {viewMode === "visual" && (
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={handleDownloadPng}
                    disabled={Boolean(exporting)}
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold transition disabled:opacity-60"
                  >
                    <ImageIcon className="w-4 h-4" />
                    {exporting === "png" ? "Exporting PNG..." : "Download Roadmap as PNG"}
                  </button>
                  <button
                    type="button"
                    onClick={handleDownloadPdf}
                    disabled={Boolean(exporting)}
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 text-sm font-semibold transition disabled:opacity-60"
                  >
                    <FileDown className="w-4 h-4" />
                    {exporting === "pdf" ? "Exporting PDF..." : "Download Roadmap as PDF"}
                  </button>
                </div>
              )}
            </div>
          )}

          {notice && (
            <div className="p-3.5 rounded-xl bg-indigo-50 border border-indigo-200 text-indigo-900 text-sm">
              {notice}
            </div>
          )}
        </div>

        {roadmap && roadmap.items && roadmap.items.length > 0 ? (
          <div className="space-y-6">
            {viewMode === "visual" && (
              <VisualRoadmapFlowchart
                roadmap={roadmap}
                svgRef={svgRef}
                containerRef={flowchartContainerRef}
              />
            )}

            <div className="space-y-4">
              <div className="bg-white rounded-2xl border border-slate-200 p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="text-sm font-semibold text-slate-800">
                  Target Role: <span className="text-indigo-600">{roadmap.target_job_title}</span> · Profile v{roadmap.profile_version}
                </div>
                <div className="text-sm text-slate-600">
                  Completed Learning Modules: <strong>{roadmap.items.filter((i) => i.status === "completed").length}/{roadmap.items.length}</strong>
                </div>
              </div>

              {roadmap.items.map((item) => (
                <div
                  key={item.item_id}
                  className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4"
                >
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="px-2.5 py-0.5 rounded-full bg-indigo-600 text-white text-xs font-bold whitespace-nowrap">
                          Stage {item.stage_order}
                        </span>
                        <h3 className="text-lg font-bold text-slate-900">{item.skill_name}</h3>
                        <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-600 whitespace-nowrap">
                          Gap Level: {item.gap_level} · Priority {item.priority}
                        </span>
                        {item.prerequisites?.length > 0 && (
                          <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded bg-amber-50 text-amber-800">
                            <Lock className="w-3 h-3 shrink-0" />
                            Prerequisites: {item.prerequisites.join(", ")}
                          </span>
                        )}
                      </div>
                      <p className="text-sm text-slate-600 mt-2 leading-relaxed break-words">
                        {item.action_summary}
                      </p>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 shrink-0">
                      {(() => {
                        const currentScore = Number(item.current_score ?? 0);
                        const requiredScore = Number(item.required_score ?? 0);
                        const hasAssessment = item.has_assessment !== false;
                        const isMasteryMet =
                          currentScore >= requiredScore && (!hasAssessment || Boolean(item.is_verified));
                        const completedLocked = !isMasteryMet && item.status !== "completed";
                        const completedTooltip = hasAssessment
                          ? `Finish the project checklist and pass the verification assessment (target ${requiredScore}/100) to mark this stage Completed.`
                          : `Finish the project checklist and reach the target proficiency (${requiredScore}/100) in Step 1 to mark this stage Completed.`;

                        return [
                          { key: "not_started", label: "Not Started", icon: Circle },
                          { key: "in_progress", label: "In Progress", icon: Clock },
                          {
                            key: "completed",
                            label:
                              item.status === "completed" && !isMasteryMet
                                ? "Completed (Unverified)"
                                : "Completed",
                            icon: completedLocked ? Lock : CheckCircle2,
                            disabled: completedLocked,
                            tooltip: completedLocked ? completedTooltip : "",
                          },
                        ].map((st) => {
                          const Icon = st.icon;
                          const active = item.status === st.key;
                          const btn = (
                            <button
                              key={st.key}
                              type="button"
                              disabled={Boolean(st.disabled)}
                              title={st.tooltip || undefined}
                              onClick={() => !st.disabled && handleStatusChange(item.item_id, st.key)}
                              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                                st.disabled
                                  ? "bg-slate-50 text-slate-400 border-slate-200 cursor-not-allowed"
                                  : active
                                  ? st.key === "completed"
                                    ? "bg-emerald-600 text-white border-emerald-600"
                                    : "bg-indigo-600 text-white border-indigo-600"
                                  : "bg-white text-slate-600 border-slate-200 hover:border-slate-300"
                              }`}
                            >
                              <Icon className="w-3.5 h-3.5" />
                              {st.label}
                            </button>
                          );

                          if (!st.disabled || !st.tooltip) {
                            return btn;
                          }

                          return (
                            <div key={st.key} className="relative group inline-block">
                              {btn}
                              <div className="pointer-events-none opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 transition-opacity absolute right-0 bottom-full mb-2 w-64 p-2.5 rounded-lg bg-slate-900 text-white text-[11px] leading-snug shadow-lg z-30">
                                {st.tooltip}
                              </div>
                            </div>
                          );
                        });
                      })()}
                    </div>
                  </div>

                  {(() => {
                    const deliverables =
                      item.deliverables && item.deliverables.length > 0
                        ? item.deliverables
                        : [
                            `Apply ${item.skill_name} in a focused local project`,
                            "Test core functionality with realistic inputs",
                            "Write a brief summary of outcomes and key learnings",
                          ];
                    const doneCount = deliverables.filter(
                      (_, idx) => Boolean(checkedDeliverables[`${item.skill_id}:${idx}`])
                    ).length;

                    return (
                      <div className="p-4 rounded-xl bg-indigo-50/40 border border-indigo-200/80 text-sm space-y-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="font-bold text-slate-900 flex items-center gap-1.5">
                            <ListChecks className="w-4 h-4 text-indigo-600" />
                            Hands-On Milestone Project
                          </div>
                          <span className="px-2.5 py-0.5 rounded-full bg-white border border-indigo-200 text-[11px] font-semibold text-indigo-700">
                            {doneCount}/{deliverables.length} deliverables
                          </span>
                        </div>
                        <p className="text-slate-700 leading-relaxed break-words">
                          {item.milestone_project}
                        </p>
                        <div className="pt-2 border-t border-indigo-200/60 space-y-1.5">
                          <div className="text-[11px] font-bold uppercase tracking-wide text-slate-500">
                            Key Deliverables (Build Locally)
                          </div>
                          <div className="space-y-1.5">
                            {deliverables.map((deliv, dIdx) => {
                              const checked = Boolean(checkedDeliverables[`${item.skill_id}:${dIdx}`]);
                              return (
                                <label
                                  key={dIdx}
                                  className="flex items-start gap-2.5 text-xs text-slate-700 cursor-pointer select-none hover:text-slate-900"
                                >
                                  <input
                                    type="checkbox"
                                    checked={checked}
                                    onChange={() => handleToggleDeliverable(item, dIdx)}
                                    className="mt-0.5 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                                  />
                                  <span className={checked ? "line-through text-slate-400" : ""}>
                                    {deliv}
                                  </span>
                                </label>
                              );
                            })}
                          </div>
                        </div>
                      </div>
                    );
                  })()}

                  {item.resources && item.resources.length > 0 && (
                    <div>
                      <div className="text-xs font-bold uppercase text-slate-500 mb-2">
                        Curated Learning Resources
                      </div>
                      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
                        {item.resources.map((res) => (
                          <a
                            key={res.resource_id}
                            href={res.url}
                            target="_blank"
                            rel="noreferrer"
                            onClick={() => handleResourceClick(item)}
                            className="flex items-start justify-between gap-2 p-3 rounded-xl border border-slate-200 hover:border-indigo-400 hover:bg-indigo-50/30 transition"
                          >
                            <div className="min-w-0">
                              <div className="text-sm font-semibold text-indigo-700 break-words">{res.title}</div>
                              <div className="text-xs text-slate-500 mt-0.5">
                                {res.provider} · {res.resource_type} · {res.estimated_hours}h
                              </div>
                            </div>
                            <ExternalLink className="w-4 h-4 text-slate-400 shrink-0 mt-0.5" />
                          </a>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100 text-xs">
                    <span className="text-slate-500">
                      Current Proficiency: <strong>{item.current_score}/100</strong>{" "}
                      ({item.is_verified ? "Verified" : "Unverified"})
                    </span>
                    {item.has_assessment !== false ? (
                      <button
                        type="button"
                        onClick={() => onStartTestForSkill({ skillId: item.skill_id, skillName: item.skill_name })}
                        className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold transition"
                      >
                        <ClipboardCheck className="w-3.5 h-3.5" />
                        Take / Retake Assessment to Verify Mastery
                      </button>
                    ) : (
                      <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-100 text-slate-600 font-medium">
                        Assessment bank coming soon — update self-rating in Step 1
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center text-slate-500 text-sm">
            {loading ? "Building your personalized visual & stage roadmap..." : "Click Generate Roadmap above to build your dynamic visual flowchart & learning plan."}
          </div>
        )}
    </div>
  );
}
