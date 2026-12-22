import React, { useCallback, useEffect, useState } from "react";
import {
  User,
  Sliders,
  ClipboardCheck,
  Target,
  Map,
  FlaskConical,
  LogOut,
  Sparkles,
} from "lucide-react";
import { api, getToken, setToken } from "./api";
import AuthView from "./components/AuthView";
import ProfileView from "./components/ProfileView";
import SkillsView from "./components/SkillsView";
import AssessmentView from "./components/AssessmentView";
import CareerDashboardView from "./components/CareerDashboardView";
import RoadmapView from "./components/RoadmapView";
import MLLabView from "./components/MLLabView";

const TABS = [
  { id: "profile", label: "Profile", icon: User },
  { id: "skills", label: "1. My Skills", icon: Sliders },
  { id: "assessment", label: "2. Skill Tests", icon: ClipboardCheck },
  { id: "career", label: "3–4. Career & Gaps", icon: Target },
  { id: "roadmap", label: "5–6. Roadmap", icon: Map },
  { id: "ml-lab", label: "7. Job Fit & Readiness", icon: FlaskConical },
];

export default function App() {
  const [authed, setAuthed] = useState(Boolean(getToken()));
  const [activeTab, setActiveTab] = useState("career");
  const [profile, setProfile] = useState(null);
  const [skillsCatalog, setSkillsCatalog] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [preselectedSkill, setPreselectedSkill] = useState(null);
  const [skillsAddedCount, setSkillsAddedCount] = useState(0);
  const [loading, setLoading] = useState(false);

  const loadAppData = useCallback(async () => {
    setLoading(true);
    try {
      const [prof, skills, jobList] = await Promise.all([
        api.getProfile(),
        api.getSkillsCatalog(),
        api.getJobs(),
      ]);
      setProfile(prof);
      setSkillsCatalog(skills);
      setJobs(jobList);
    } catch {
      setToken(null);
      setAuthed(false);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (authed) {
      loadAppData();
    }
  }, [authed, loadAppData]);

  const handleLogout = () => {
    setToken(null);
    setAuthed(false);
    setProfile(null);
    setSkillsAddedCount(0);
  };

  const handleStartTestForSkill = (skillRef, fallbackName = null) => {
    const normalized =
      skillRef && typeof skillRef === "object"
        ? { skillId: skillRef.skillId ?? skillRef.skill_id, skillName: skillRef.skillName ?? skillRef.skill_name ?? null }
        : { skillId: skillRef, skillName: fallbackName };
    setPreselectedSkill(normalized);
    setActiveTab("assessment");
  };

  const handleAuthSuccess = ({ initialTab = "profile" } = {}) => {
    localStorage.removeItem("activeTab");
    localStorage.removeItem("skillpath_active_tab");
    setAuthed(true);
    setActiveTab(initialTab);
  };

  if (!authed) {
    return <AuthView onAuthenticated={handleAuthSuccess} />;
  }

  if (loading && !profile) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-slate-600 text-sm">
        Loading SkillPath AI workspace...
      </div>
    );
  }

  const activeSkillsCount = (profile?.skills || []).filter(
    (s) => Number(s.self_rating) > 0 || s.is_verified
  ).length;

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Top Navbar */}
      <header className="bg-white border-b border-slate-200 sticky top-0 z-20">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-indigo-600 text-white flex items-center justify-center shadow-sm">
              <Sparkles className="w-5 h-5" />
            </div>
            <div>
              <div className="font-bold text-slate-900 leading-none">SkillPath AI</div>
              <div className="text-[11px] text-slate-500 mt-0.5">
                Career Readiness & Skill Gap Engine
              </div>
            </div>
          </div>

          <div className="flex items-center gap-4">
            {profile && (
              <div className="hidden sm:block text-right">
                <div className="text-sm font-semibold text-slate-900">{profile.name}</div>
                <div className="text-xs text-slate-500">
                  Profile v{profile.profile_version} · {profile.branch || profile.education || "Student"}
                </div>
              </div>
            )}
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-slate-100 text-xs font-semibold text-slate-700"
            >
              <LogOut className="w-3.5 h-3.5" />
              Sign out
            </button>
          </div>
        </div>

        {/* Workflow Tab Bar */}
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 flex gap-1 overflow-x-auto pb-2">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => {
                  setActiveTab(tab.id);
                  if (tab.id === "skills") {
                    setSkillsAddedCount(0);
                  }
                }}
                className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs sm:text-sm font-semibold whitespace-nowrap transition ${
                  active
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                <Icon className="w-4 h-4" />
                {tab.label}
                {tab.id === "skills" && profile && (activeSkillsCount > 0 || skillsAddedCount > 0) && (
                  <span
                    className={`px-1.5 py-0.5 rounded-full text-[10px] font-bold leading-none ${
                      skillsAddedCount > 0
                        ? "bg-emerald-100 text-emerald-800 ring-1 ring-emerald-300"
                        : active
                        ? "bg-white/20 text-white"
                        : "bg-slate-100 text-slate-600"
                    }`}
                    title={
                      skillsAddedCount > 0
                        ? `${skillsAddedCount} new skill${skillsAddedCount > 1 ? "s" : ""} added to My Skills`
                        : `${activeSkillsCount} active skills`
                    }
                  >
                    {skillsAddedCount > 0 ? `${activeSkillsCount} (+${skillsAddedCount})` : activeSkillsCount}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-[1440px] w-full mx-auto px-4 sm:px-6 py-6 flex-1">
        {profile && activeTab === "profile" && (
          <ProfileView
            profile={profile}
            jobs={jobs}
            onProfileUpdated={setProfile}
            onNavigate={setActiveTab}
          />
        )}

        {profile && activeTab === "skills" && (
          <SkillsView
            profile={profile}
            skillsCatalog={skillsCatalog}
            onProfileUpdated={setProfile}
            onStartTestForSkill={handleStartTestForSkill}
            onNavigate={setActiveTab}
          />
        )}

        {profile && activeTab === "assessment" && (
          <AssessmentView
            profile={profile}
            jobs={jobs}
            skillsCatalog={skillsCatalog}
            preselectedSkill={preselectedSkill}
            onClearPreselection={() => setPreselectedSkill(null)}
            onAssessmentCompleted={loadAppData}
            onNavigate={setActiveTab}
          />
        )}

        {profile && activeTab === "career" && (
          <CareerDashboardView
            profile={profile}
            jobs={jobs}
            skillsCatalog={skillsCatalog}
            onProfileUpdated={setProfile}
            onStartTestForSkill={handleStartTestForSkill}
            onNavigate={setActiveTab}
          />
        )}

        {profile && activeTab === "roadmap" && (
          <RoadmapView
            profile={profile}
            jobs={jobs}
            onProfileUpdated={setProfile}
            onStartTestForSkill={handleStartTestForSkill}
          />
        )}

        {profile && activeTab === "ml-lab" && (
          <MLLabView
            profile={profile}
            jobs={jobs}
            skillsCatalog={skillsCatalog}
            onProfileUpdated={setProfile}
            onSkillAddedFromMatcher={() => setSkillsAddedCount((c) => c + 1)}
          />
        )}
      </main>
    </div>
  );
}
