import React, { useEffect, useState } from "react";
import {
  Sparkles,
  GraduationCap,
  ArrowRight,
  ShieldCheck,
  MailCheck,
  KeyRound,
  ArrowLeft,
} from "lucide-react";
import { api, setToken } from "../api";

export default function AuthView({ onAuthenticated }) {
  // "login" | "register" | "verify-email" | "forgot-password"
  const [authView, setAuthView] = useState("login");
  const [forgotStep, setForgotStep] = useState(1); // 1 = request code, 2 = reset password
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [infoMsg, setInfoMsg] = useState("");
  const [unverifiedEmailBanner, setUnverifiedEmailBanner] = useState("");
  const [devOtpHint, setDevOtpHint] = useState("");
  const [resendCooldown, setResendCooldown] = useState(0);

  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    education: "B.Tech",
    branch: "Computer Science",
    year: "3rd Year",
    interests: "Data Science, Machine Learning",
    experience_years: 0,
  });

  const [verifyEmailAddr, setVerifyEmailAddr] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [resetForm, setResetForm] = useState({
    email: "",
    code: "",
    newPassword: "",
    confirmPassword: "",
  });

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = setTimeout(() => setResendCooldown((c) => c - 1), 1000);
    return () => clearTimeout(timer);
  }, [resendCooldown]);

  const clearAlerts = () => {
    setError("");
    setInfoMsg("");
    setUnverifiedEmailBanner("");
  };

  const handleLoginOrRegister = async (e) => {
    e.preventDefault();
    clearAlerts();
    setLoading(true);
    try {
      if (authView === "login") {
        const res = await api.login({ email: form.email, password: form.password });
        setToken(res.access_token);
        onAuthenticated({ initialTab: "career" });
      } else {
        const res = await api.register({
          ...form,
          experience_years: Number(form.experience_years) || 0,
        });
        setVerifyEmailAddr(res.email || form.email);
        setOtpCode("");
        setDevOtpHint(res.dev_mode && res.dev_code ? res.dev_code : "");
        setInfoMsg(res.message || "Please enter the 6-digit verification code sent to your email.");
        setResendCooldown(30);
        setAuthView("verify-email");
      }
    } catch (err) {
      if (authView === "login" && err.status === 403) {
        setUnverifiedEmailBanner(form.email);
      } else {
        setError(err.message);
      }
    } finally {
      setLoading(false);
    }
  };

  const handleOpenVerifyFromLogin = async (emailToVerify, autoSend = false) => {
    clearAlerts();
    const targetEmail = (emailToVerify || form.email || "").trim();
    setVerifyEmailAddr(targetEmail);
    setOtpCode("");
    setDevOtpHint("");
    setAuthView("verify-email");

    if (autoSend && targetEmail) {
      setLoading(true);
      try {
        const res = await api.sendVerification(targetEmail);
        if (res.already_verified) {
          setInfoMsg(res.message);
        } else {
          setDevOtpHint(res.dev_mode && res.dev_code ? res.dev_code : "");
          setInfoMsg(res.message);
          setResendCooldown(30);
        }
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }
  };

  const handleResendVerification = async () => {
    if (resendCooldown > 0 || !verifyEmailAddr.trim()) return;
    clearAlerts();
    setLoading(true);
    try {
      const res = await api.sendVerification(verifyEmailAddr.trim());
      if (res.already_verified) {
        setInfoMsg(res.message);
      } else {
        setDevOtpHint(res.dev_mode && res.dev_code ? res.dev_code : "");
        setInfoMsg(res.message);
        setResendCooldown(30);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyEmailSubmit = async (e) => {
    e.preventDefault();
    clearAlerts();
    setLoading(true);
    try {
      const res = await api.verifyEmail(verifyEmailAddr.trim(), otpCode.trim());
      setToken(res.access_token);
      onAuthenticated({ initialTab: "profile" });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleForgotRequest = async (e) => {
    e.preventDefault();
    clearAlerts();
    setLoading(true);
    try {
      const res = await api.forgotPassword(resetForm.email.trim());
      setDevOtpHint(res.dev_mode && res.dev_code ? res.dev_code : "");
      setInfoMsg(res.message);
      setForgotStep(2);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleResetPasswordSubmit = async (e) => {
    e.preventDefault();
    clearAlerts();
    if (resetForm.newPassword !== resetForm.confirmPassword) {
      setError("New password and confirmation password do not match.");
      return;
    }
    setLoading(true);
    try {
      const res = await api.resetPassword(
        resetForm.email.trim(),
        resetForm.code.trim(),
        resetForm.newPassword
      );
      setDevOtpHint("");
      setAuthView("login");
      setForgotStep(1);
      setForm((prev) => ({ ...prev, email: resetForm.email.trim(), password: "" }));
      setInfoMsg(res.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDemo = async () => {
    clearAlerts();
    setLoading(true);
    try {
      const res = await api.demoLogin();
      setToken(res.access_token);
      onAuthenticated({ initialTab: "career" });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 flex items-center justify-center p-4">
      <div className="max-w-5xl w-full grid md:grid-cols-2 gap-8 items-center">
        {/* Left Hero */}
        <div className="text-white space-y-6 p-4">
          <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-indigo-500/20 border border-indigo-400/30 text-indigo-200 text-sm font-medium">
            <Sparkles className="w-4 h-4" />
            ML-Powered Career Intelligence
          </div>
          <h1 className="text-4xl font-bold tracking-tight leading-tight">
            SkillPath AI
          </h1>
          <p className="text-indigo-100/90 text-lg leading-relaxed">
            Know Your Skills. Discover Your Opportunities. Build Your Career.
          </p>
          <div className="space-y-3 text-sm text-slate-300">
            <div className="flex items-start gap-3">
              <ShieldCheck className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
              <p>
                <strong className="text-white">Dual Skill Verification:</strong> Combines self-assessment with objective technical tests (0.30 Self + 0.70 Verified Test).
              </p>
            </div>
            <div className="flex items-start gap-3">
              <GraduationCap className="w-5 h-5 text-sky-400 shrink-0 mt-0.5" />
              <p>
                <strong className="text-white">Career Readiness & Gaps:</strong> Matches your verified profile across 10 tech roles and builds a prerequisite-ordered roadmap.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleDemo}
            disabled={loading}
            className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold shadow-lg transition disabled:opacity-60"
          >
            Explore with Demo Student (Aarav Sharma)
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>

        {/* Right Auth Card */}
        <div className="bg-white rounded-2xl shadow-2xl p-8">
          {(authView === "login" || authView === "register") && (
            <div className="flex gap-2 mb-6 bg-slate-100 p-1 rounded-xl">
              <button
                type="button"
                onClick={() => {
                  clearAlerts();
                  setDevOtpHint("");
                  setAuthView("login");
                }}
                className={`flex-1 py-2 text-sm font-semibold rounded-lg transition ${
                  authView === "login" ? "bg-white text-indigo-600 shadow-sm" : "text-slate-600"
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => {
                  clearAlerts();
                  setDevOtpHint("");
                  setAuthView("register");
                }}
                className={`flex-1 py-2 text-sm font-semibold rounded-lg transition ${
                  authView === "register" ? "bg-white text-indigo-600 shadow-sm" : "text-slate-600"
                }`}
              >
                Create Student Profile
              </button>
            </div>
          )}

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-sm">
              {error}
            </div>
          )}

          {infoMsg && (
            <div className="mb-4 p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm">
              {infoMsg}
            </div>
          )}

          {devOtpHint && (
            <div className="mb-4 p-3 rounded-lg bg-indigo-50 border border-indigo-200 text-indigo-900 text-xs">
              <strong>Local Dev Mode (SMTP not configured):</strong> Your 6-digit code is{" "}
              <code className="px-1.5 py-0.5 rounded bg-white border border-indigo-200 font-bold text-indigo-700">
                {devOtpHint}
              </code>
            </div>
          )}

          {unverifiedEmailBanner && (
            <div className="mb-4 p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-sm flex flex-wrap items-center justify-between gap-2">
              <span>Your email is not verified yet.</span>
              <button
                type="button"
                onClick={() => handleOpenVerifyFromLogin(unverifiedEmailBanner, true)}
                className="px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold transition"
              >
                Verify Now / Resend OTP
              </button>
            </div>
          )}

          {/* VIEW 1 & 2: Sign In / Create Student Profile */}
          {(authView === "login" || authView === "register") && (
            <form onSubmit={handleLoginOrRegister} className="space-y-4">
              {authView === "register" && (
                <div>
                  <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Full Name</label>
                  <input
                    type="text"
                    required
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    placeholder="Priya Nair"
                    className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 focus:ring-2 focus:ring-indigo-500 outline-none text-sm"
                  />
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Email</label>
                <input
                  type="email"
                  required
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  placeholder="student@university.edu"
                  className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 focus:ring-2 focus:ring-indigo-500 outline-none text-sm"
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="block text-xs font-semibold text-slate-600 uppercase">Password</label>
                  {authView === "login" && (
                    <button
                      type="button"
                      onClick={() => {
                        clearAlerts();
                        setDevOtpHint("");
                        setForgotStep(1);
                        setResetForm({ email: form.email, code: "", newPassword: "", confirmPassword: "" });
                        setAuthView("forgot-password");
                      }}
                      className="text-xs font-semibold text-indigo-600 hover:text-indigo-700"
                    >
                      Forgot password?
                    </button>
                  )}
                </div>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                  placeholder="At least 6 characters"
                  className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 focus:ring-2 focus:ring-indigo-500 outline-none text-sm"
                />
              </div>

              {authView === "register" && (
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Education</label>
                    <input
                      type="text"
                      value={form.education}
                      onChange={(e) => setForm({ ...form, education: e.target.value })}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Branch</label>
                    <input
                      type="text"
                      value={form.branch}
                      onChange={(e) => setForm({ ...form, branch: e.target.value })}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Year</label>
                    <input
                      type="text"
                      value={form.year}
                      onChange={(e) => setForm({ ...form, year: e.target.value })}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Exp (Years)</label>
                    <input
                      type="number"
                      step="0.5"
                      min="0"
                      value={form.experience_years}
                      onChange={(e) => setForm({ ...form, experience_years: e.target.value })}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
                    />
                  </div>
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm transition disabled:opacity-60"
              >
                {loading
                  ? "Please wait..."
                  : authView === "login"
                  ? "Sign In"
                  : "Register & Start Workflow"}
              </button>

              {authView === "login" && (
                <div className="text-center pt-1">
                  <span className="text-xs text-slate-500">Haven't verified your email? </span>
                  <button
                    type="button"
                    onClick={() => handleOpenVerifyFromLogin(form.email, false)}
                    className="text-xs font-semibold text-indigo-600 hover:text-indigo-700 underline underline-offset-2"
                  >
                    Verify Email
                  </button>
                </div>
              )}
            </form>
          )}

          {/* VIEW 3: Verify Your Email */}
          {authView === "verify-email" && (
            <form onSubmit={handleVerifyEmailSubmit} className="space-y-4">
              <div className="flex items-center gap-2.5 text-slate-900">
                <div className="p-2 rounded-xl bg-indigo-50 text-indigo-600">
                  <MailCheck className="w-5 h-5" />
                </div>
                <div>
                  <h2 className="text-lg font-bold leading-tight">Verify Your Email</h2>
                  <p className="text-xs text-slate-500">
                    Enter the 6-digit verification code sent to your inbox.
                  </p>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Email</label>
                <input
                  type="email"
                  required
                  value={verifyEmailAddr}
                  onChange={(e) => setVerifyEmailAddr(e.target.value)}
                  placeholder="student@university.edu"
                  className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 focus:ring-2 focus:ring-indigo-500 outline-none text-sm"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">
                  6-Digit Verification Code
                </label>
                <input
                  type="text"
                  required
                  maxLength={6}
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                  placeholder="e.g., 482910"
                  className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 focus:ring-2 focus:ring-indigo-500 outline-none text-sm tracking-widest font-mono"
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm transition disabled:opacity-60"
              >
                {loading ? "Verifying..." : "Verify & Continue"}
              </button>

              <div className="flex items-center justify-between text-xs pt-1">
                <button
                  type="button"
                  onClick={() => {
                    clearAlerts();
                    setDevOtpHint("");
                    setAuthView("login");
                  }}
                  className="inline-flex items-center gap-1 text-slate-600 hover:text-slate-900 font-medium"
                >
                  <ArrowLeft className="w-3.5 h-3.5" />
                  Back to Sign In
                </button>
                <button
                  type="button"
                  disabled={resendCooldown > 0 || loading || !verifyEmailAddr.trim()}
                  onClick={handleResendVerification}
                  className="font-semibold text-indigo-600 hover:text-indigo-700 disabled:text-slate-400"
                >
                  {resendCooldown > 0 ? `Resend Code (${resendCooldown}s)` : "Resend Code"}
                </button>
              </div>
            </form>
          )}

          {/* VIEW 4: Forgot Password (2-Step In-Card Flow) */}
          {authView === "forgot-password" && (
            <div className="space-y-4">
              <div className="flex items-center gap-2.5 text-slate-900">
                <div className="p-2 rounded-xl bg-indigo-50 text-indigo-600">
                  <KeyRound className="w-5 h-5" />
                </div>
                <div>
                  <h2 className="text-lg font-bold leading-tight">
                    {forgotStep === 1 ? "Reset Your Password" : "Enter Reset Code & New Password"}
                  </h2>
                  <p className="text-xs text-slate-500">
                    {forgotStep === 1
                      ? "We'll send a 6-digit recovery code (valid for 15 minutes)."
                      : `Resetting password for ${resetForm.email}`}
                  </p>
                </div>
              </div>

              {forgotStep === 1 ? (
                <form onSubmit={handleForgotRequest} className="space-y-4">
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">Email</label>
                    <input
                      type="email"
                      required
                      value={resetForm.email}
                      onChange={(e) => setResetForm({ ...resetForm, email: e.target.value })}
                      placeholder="student@university.edu"
                      className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 focus:ring-2 focus:ring-indigo-500 outline-none text-sm"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={loading}
                    className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm transition disabled:opacity-60"
                  >
                    {loading ? "Sending..." : "Send Reset Code"}
                  </button>
                </form>
              ) : (
                <form onSubmit={handleResetPasswordSubmit} className="space-y-4">
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">
                      Verification Code
                    </label>
                    <input
                      type="text"
                      required
                      maxLength={6}
                      value={resetForm.code}
                      onChange={(e) => setResetForm({ ...resetForm, code: e.target.value })}
                      placeholder="6-digit reset code"
                      className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 focus:ring-2 focus:ring-indigo-500 outline-none text-sm tracking-widest font-mono"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">
                      New Password
                    </label>
                    <input
                      type="password"
                      required
                      minLength={6}
                      value={resetForm.newPassword}
                      onChange={(e) => setResetForm({ ...resetForm, newPassword: e.target.value })}
                      placeholder="At least 6 characters"
                      className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 focus:ring-2 focus:ring-indigo-500 outline-none text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 uppercase mb-1">
                      Confirm Password
                    </label>
                    <input
                      type="password"
                      required
                      minLength={6}
                      value={resetForm.confirmPassword}
                      onChange={(e) => setResetForm({ ...resetForm, confirmPassword: e.target.value })}
                      placeholder="Re-enter new password"
                      className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 focus:ring-2 focus:ring-indigo-500 outline-none text-sm"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={loading}
                    className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm transition disabled:opacity-60"
                  >
                    {loading ? "Resetting..." : "Reset Password"}
                  </button>
                </form>
              )}

              <div className="pt-1">
                <button
                  type="button"
                  onClick={() => {
                    clearAlerts();
                    setDevOtpHint("");
                    setForgotStep(1);
                    setAuthView("login");
                  }}
                  className="inline-flex items-center gap-1 text-xs text-slate-600 hover:text-slate-900 font-medium"
                >
                  <ArrowLeft className="w-3.5 h-3.5" />
                  Back to Sign In
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
