"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Download, Play, RefreshCw, RotateCw, Send, Square, Trash2 } from "lucide-react";
import { PageHeader } from "@/shared/components/layout/PageHeader";
import {
  downloadTelanganaJobExport,
  deleteTelanganaJob,
  fetchTelanganaJobCaptcha,
  fetchTelanganaJob,
  fetchTelanganaJobs,
  fetchTelanganaScraperOptions,
  refreshTelanganaJobCaptcha,
  startTelanganaJob,
  stopTelanganaJob,
  submitTelanganaJobCaptcha,
} from "@/telangana/lib/api";
import {
  TelanganaCaptchaChallenge,
  TelanganaScrapeJob,
} from "@/telangana/types";

const FALLBACK_DISTRICTS = [
  "Adilabad",
  "Bhadradri Kothagudem",
  "Hanamkonda",
  "Hyderabad",
  "Jagithyal",
  "Jangaon",
  "Jayashankar",
  "Jogulamba Gadwal",
  "Kamareddy",
  "Karimnagar",
  "Khammam",
  "Kumuram Bheem (Asifabad)",
  "Mahabubabad",
  "Mahabubnagar",
  "Mancherial",
  "Medak",
  "Medchal-Malkajgiri",
  "Nagarkurnool",
  "Nalgonda",
  "Narayanpet",
  "Nirmal",
  "Nizamabad",
  "Peddapalli",
  "Rajanna Sircilla",
  "Ranga Reddy",
  "Sangareddy",
  "Siddipet",
  "Suryapet",
  "Vikarabad",
  "Wanaparthy",
  "Warangal Rural",
  "Warangal Urban",
  "Yadadri Bhuvanagiri",
];
const FALLBACK_PROJECT_TYPES = [
  "Commercial",
  "Residential",
  "Plotted Development",
  "Mixed Development (Residential & Commercial)",
  "Residential - TGHB",
];
type JobLogFilter = "all" | "skipped" | "failed";

export default function TelanganaScraperPage() {
  const [jobs, setJobs] = useState<TelanganaScrapeJob[]>([]);
  const [challenges, setChallenges] = useState<Record<string, TelanganaCaptchaChallenge>>({});
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [optionsError, setOptionsError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [refreshingJobs, setRefreshingJobs] = useState(false);
  const [deletingJob, setDeletingJob] = useState<string | null>(null);
  const [captchaSubmittingJob, setCaptchaSubmittingJob] = useState<string | null>(null);
  const [jobExporting, setJobExporting] = useState<string | null>(null);
  const [jobExportError, setJobExportError] = useState<string | null>(null);
  const [expandedJobId, setExpandedJobId] = useState<string | null>(null);
  const [jobDetails, setJobDetails] = useState<Record<string, TelanganaScrapeJob>>({});
  const [jobDetailsLoading, setJobDetailsLoading] = useState<string | null>(null);
  const [jobDetailsError, setJobDetailsError] = useState<string | null>(null);
  const [jobLogFilters, setJobLogFilters] = useState<Record<string, JobLogFilter>>({});
  const [district, setDistrict] = useState("");
  const [projectName, setProjectName] = useState("");
  const [promoterName, setPromoterName] = useState("");
  const [registrationNumber, setRegistrationNumber] = useState("");
  const [taluka, setTaluka] = useState("");
  const [village, setVillage] = useState("");
  const [completionDateFrom, setCompletionDateFrom] = useState("");
  const [completionDateTo, setCompletionDateTo] = useState("");
  const [projectType, setProjectType] = useState("");
  const [plotBearing, setPlotBearing] = useState("");
  const [workers, setWorkers] = useState(1);
  const [headless, setHeadless] = useState(true);
  const [skipDuplicates, setSkipDuplicates] = useState(true);
  const [smartCheck, setSmartCheck] = useState(true);
  const [options, setOptions] = useState<{ districts: string[]; project_types: string[] }>({
    districts: FALLBACK_DISTRICTS,
    project_types: FALLBACK_PROJECT_TYPES,
  });
  const isRunning = jobs.some((job) => job.status === "In Progress" || job.status === "Queued");

  const load = useCallback(async () => {
    try {
      setError(null);
      const currentJobs = await fetchTelanganaJobs();
      setJobs(currentJobs);
      const activeJobs = currentJobs.filter((job) => job.status === "In Progress");
      const activeChallenges = await Promise.all(
        activeJobs.map(async (job) => [job.job_id, await fetchTelanganaJobCaptcha(job.job_id)] as const),
      );
      setChallenges(Object.fromEntries(activeChallenges));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load Telangana scraper jobs.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    const timer = window.setInterval(() => void load(), 5000);
    return () => window.clearInterval(timer);
  }, [load]);

  const refreshJobs = async () => {
    setRefreshingJobs(true);
    try {
      await load();
    } finally {
      setRefreshingJobs(false);
    }
  };

  const openJobLogs = async (jobId: string, filter: JobLogFilter) => {
    setExpandedJobId(jobId);
    setJobLogFilters((current) => ({ ...current, [jobId]: filter }));
    setJobDetailsError(null);
    setJobDetailsLoading(jobId);
    try {
      const details = await fetchTelanganaJob(jobId);
      setJobDetails((current) => ({ ...current, [jobId]: details }));
    } catch (reason) {
      setJobDetailsError(
        reason instanceof Error ? reason.message : "Could not load this job's details.",
      );
    } finally {
      setJobDetailsLoading(null);
    }
  };

  const toggleJobDetails = async (jobId: string) => {
    if (expandedJobId === jobId) {
      setExpandedJobId(null);
      return;
    }
    await openJobLogs(jobId, "all");
  };

  useEffect(() => {
    fetchTelanganaScraperOptions()
      .then((loadedOptions) => {
        if (!loadedOptions.districts.length || !loadedOptions.project_types.length) {
          setOptionsError("The server returned incomplete portal options. Showing built-in Telangana portal options.");
          return;
        }
        setOptions(loadedOptions);
      })
      .catch((reason) => {
        setOptionsError(
          `${reason instanceof Error ? reason.message : "Could not load portal options."} Showing built-in Telangana portal options.`,
        );
      });
  }, []);

  const stop = async (jobId: string) => {
    try {
      setError(null);
      await stopTelanganaJob(jobId);
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not stop the job.");
    }
  };

  const deleteJob = async (jobId: string) => {
    if (!window.confirm(`Delete the job history for "${jobId}"? Saved project records will be kept.`)) {
      return;
    }
    try {
      setDeletingJob(jobId);
      setError(null);
      await deleteTelanganaJob(jobId);
      setChallenges((current) => {
        const next = { ...current };
        delete next[jobId];
        return next;
      });
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not delete the job history.");
    } finally {
      setDeletingJob(null);
    }
  };

  const start = async (event: React.FormEvent) => {
    event.preventDefault();
    try {
      setStarting(true);
      setError(null);
      await startTelanganaJob({
        district: district || undefined,
        project_name: projectName.trim() || undefined,
        promoter_name: promoterName.trim() || undefined,
        registration_number: registrationNumber.trim() || undefined,
        taluka: taluka.trim() || undefined,
        village: village.trim() || undefined,
        completion_date_from: completionDateFrom || undefined,
        completion_date_to: completionDateTo || undefined,
        project_type: projectType || undefined,
        plot_bearing: plotBearing.trim() || undefined,
        skip_duplicates: skipDuplicates,
        smart_check: smartCheck,
        workers,
        headless,
      });
      setDistrict("");
      setProjectName("");
      setPromoterName("");
      setRegistrationNumber("");
      setTaluka("");
      setVillage("");
      setCompletionDateFrom("");
      setCompletionDateTo("");
      setProjectType("");
      setPlotBearing("");
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not start the Telangana scraper.");
    } finally {
      setStarting(false);
    }
  };

  const submitAnswer = async (jobId: string) => {
    try {
      setCaptchaSubmittingJob(jobId);
      setError(null);
      await submitTelanganaJobCaptcha(jobId, answers[jobId] ?? "");
      setAnswers((current) => ({ ...current, [jobId]: "" }));
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not submit the CAPTCHA answer.");
    } finally {
      setCaptchaSubmittingJob(null);
    }
  };

  const refreshCaptcha = async (jobId: string) => {
    try {
      setError(null);
      await refreshTelanganaJobCaptcha(jobId);
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not refresh the CAPTCHA.");
    }
  };

  const exportJobData = async (jobId: string, format: "csv" | "xlsx") => {
    const key = `${jobId}-${format}`;
    try {
      setJobExporting(key);
      setJobExportError(null);
      await downloadTelanganaJobExport(jobId, format);
    } catch (reason) {
      setJobExportError(
        reason instanceof Error ? reason.message : "Could not download this job's projects.",
      );
    } finally {
      setJobExporting(null);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader title="Telangana Scraper Control" subtitle="Telangana-only job monitoring" breadcrumbs={[{ label: "TelanganaRERA", href: "/telangana" }, { label: "Scraper Control" }]} action={<button onClick={() => window.location.reload()} title="Reload this page and reconnect to persisted jobs" className="inline-flex items-center gap-1 rounded-lg border border-gray-300 bg-white px-3 py-2 text-xs"><RefreshCw size={13} /> Reload page</button>} />
      <form onSubmit={start} className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
        <div className="border-b border-gray-100 px-5 py-4">
          <h2 className="text-base font-semibold text-gray-900">Search Project Details</h2>
          <p className="mt-1 text-xs text-gray-500">Filters match the Telangana RERA registered-project search.</p>
        </div>
        <div className="space-y-4 p-5">
          <div className="grid gap-3 md:grid-cols-3">
            <label className="text-xs font-medium text-gray-700">
              Project Name
              <input value={projectName} maxLength={100} onChange={(event) => setProjectName(event.target.value)} placeholder="Project Name" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-xs" />
            </label>
            <label className="text-xs font-medium text-gray-700">
              Promoter Name
              <input value={promoterName} maxLength={50} onChange={(event) => setPromoterName(event.target.value)} placeholder="Promoter Name" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-xs" />
            </label>
            <label className="text-xs font-medium text-gray-700">
              TelanganaRERA Registration Number
              <input value={registrationNumber} maxLength={15} onChange={(event) => setRegistrationNumber(event.target.value)} placeholder="Registration Number" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-xs" />
            </label>
          </div>
          <div className="grid gap-3 md:grid-cols-3">
            <label className="text-xs font-medium text-gray-700">
              District
              <select value={district} onChange={(event) => setDistrict(event.target.value)} className="mt-1 w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-xs">
                <option value="">All districts</option>
                {options.districts.map((name) => <option key={name} value={name}>{name}</option>)}
              </select>
            </label>
            <label className="text-xs font-medium text-gray-700">
              Taluka
              <input value={taluka} maxLength={100} onChange={(event) => setTaluka(event.target.value)} placeholder="Optional portal taluka name" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-xs" />
            </label>
            <label className="text-xs font-medium text-gray-700">
              Village
              <input value={village} maxLength={100} onChange={(event) => setVillage(event.target.value)} placeholder="Optional portal village name" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-xs" />
            </label>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <label className="text-xs font-medium text-gray-700">
              Proposed Completion From
              <input type="date" value={completionDateFrom} onChange={(event) => setCompletionDateFrom(event.target.value)} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-xs" />
            </label>
            <label className="text-xs font-medium text-gray-700">
              Proposed Completion To
              <input type="date" value={completionDateTo} onChange={(event) => setCompletionDateTo(event.target.value)} className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-xs" />
            </label>
            <label className="text-xs font-medium text-gray-700">
              Project Type
              <select value={projectType} onChange={(event) => setProjectType(event.target.value)} className="mt-1 w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-xs">
                <option value="">All types</option>
                {options.project_types.map((name) => <option key={name} value={name}>{name}</option>)}
              </select>
            </label>
            <label className="text-xs font-medium text-gray-700">
              Sy./No
              <input value={plotBearing} maxLength={100} onChange={(event) => setPlotBearing(event.target.value)} placeholder="Survey number" className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-xs" />
            </label>
          </div>
          {completionDateFrom && completionDateTo && completionDateFrom > completionDateTo && (
            <p role="alert" className="text-xs text-red-700">The completion start date must be on or before the end date.</p>
          )}
          <div className="flex flex-wrap items-center justify-between gap-4 border-t border-gray-100 pt-4">
            <div className="flex flex-wrap items-center gap-5">
              <label className="text-xs font-medium text-gray-700">
                Detail workers
                <select value={workers} disabled={isRunning} onChange={(event) => setWorkers(Number(event.target.value))} className="ml-2 rounded-lg border border-gray-300 bg-white px-3 py-2 text-xs">
                  {[1, 2, 3, 4].map((count) => <option key={count} value={count}>{count}</option>)}
                </select>
              </label>
              <label className="flex items-center gap-2 text-xs font-medium text-gray-700">
                <input type="checkbox" checked={headless} disabled={isRunning} onChange={(event) => setHeadless(event.target.checked)} className="rounded border-gray-300 text-blue-600 focus:ring-blue-500" />
                Headless Chrome
              </label>
            </div>
            <div className="flex gap-2">
              <button type="button" disabled={starting || isRunning} onClick={() => {
                setDistrict("");
                setProjectName("");
                setPromoterName("");
                setRegistrationNumber("");
                setTaluka("");
                setVillage("");
                setCompletionDateFrom("");
                setCompletionDateTo("");
                setProjectType("");
                setPlotBearing("");
              }} className="rounded-lg border border-gray-300 px-3 py-2 text-xs text-gray-700 disabled:opacity-50">Reset</button>
              <button type="submit" disabled={starting || isRunning || (!!completionDateFrom && !!completionDateTo && completionDateFrom > completionDateTo)} className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-xs font-medium text-white disabled:opacity-50">
                <Play size={13} /> {starting ? "Starting…" : isRunning ? "Scrape running…" : "Start scrape"}
              </button>
            </div>
          </div>
          <div className="grid gap-3 border-t border-gray-100 pt-4 md:grid-cols-2">
            <label className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50/60 p-3 text-xs text-amber-950">
              <input
                type="checkbox"
                checked={skipDuplicates}
                disabled={isRunning}
                onChange={(event) => setSkipDuplicates(event.target.checked)}
                className="mt-0.5 rounded border-gray-300 text-amber-600 focus:ring-amber-500"
              />
              <span>
                <strong className="block">Skip duplicate projects</strong>
                Existing matches are included in this job&apos;s export but not re-saved.
              </span>
            </label>
            <label className="flex items-start gap-2 rounded-lg border border-blue-200 bg-blue-50/60 p-3 text-xs text-blue-950">
              <input
                type="checkbox"
                checked={smartCheck}
                disabled={isRunning || !skipDuplicates}
                onChange={(event) => setSmartCheck(event.target.checked)}
                className="mt-0.5 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
              />
              <span>
                <strong className="block">Smart duplicate check</strong>
                Match by Project Name and Project - Project Type, as well as registration ID.
                Turn off to check registration ID only.
              </span>
            </label>
          </div>
        </div>
      </form>
      {error && <p role="alert" className="text-xs text-red-700">{error}</p>}
      {jobs.filter((job) => job.status === "In Progress").map((job) => {
        const challenge = challenges[job.job_id];
        if (!challenge) return null;
        if (["submitting_captcha", "searching", "scraping"].includes(challenge.status)) {
          const progressMessage = challenge.status === "submitting_captcha"
            ? "CAPTCHA submitted. Waiting for the portal to verify it…"
            : challenge.status === "searching"
              ? "CAPTCHA accepted. Starting the project search…"
              : "CAPTCHA accepted. Scraping project details…";
          return (
            <section key={job.job_id} role="status" className="rounded-xl border border-blue-200 bg-blue-50 p-4">
              <h2 className="text-sm font-semibold text-blue-950">Scrape in progress</h2>
              <p className="mt-1 text-xs text-blue-800">{progressMessage}</p>
            </section>
          );
        }
        if (challenge.status !== "awaiting_captcha") return null;
        return (
          <section key={job.job_id} className="rounded-xl border border-blue-200 bg-blue-50 p-4">
            <h2 className="text-sm font-semibold text-blue-950">Human verification required</h2>
            <p className="mt-1 text-xs text-blue-800">Enter the characters here and click Verify, or type them in the visible Chrome window; browser-entered text is submitted automatically after typing pauses. CAPTCHA solving is not automated.</p>
            <div className="mt-3 flex flex-wrap items-end gap-3">
              {challenge.image && <img alt="Telangana RERA CAPTCHA challenge" src={`data:image/png;base64,${challenge.image}`} className="h-12 rounded border border-blue-200 bg-white" />}
              <label className="text-xs font-medium text-blue-950">
                CAPTCHA answer
                <input value={answers[job.job_id] ?? ""} maxLength={6} autoComplete="off" onChange={(event) => setAnswers((current) => ({ ...current, [job.job_id]: event.target.value }))} className="mt-1 block rounded-lg border border-blue-300 bg-white px-3 py-2 text-xs" />
              </label>
              <button type="button" onClick={() => void submitAnswer(job.job_id)} disabled={!answers[job.job_id]?.trim() || captchaSubmittingJob === job.job_id} className="inline-flex items-center gap-1 rounded-lg bg-blue-700 px-3 py-2 text-xs font-medium text-white disabled:opacity-50"><Send size={13} /> {captchaSubmittingJob === job.job_id ? "Submitting…" : "Verify"}</button>
              <button type="button" onClick={() => void refreshCaptcha(job.job_id)} className="inline-flex items-center gap-1 rounded-lg border border-blue-300 bg-white px-3 py-2 text-xs"><RotateCw size={13} /> Try another</button>
            </div>
          </section>
        );
      })}
      <section className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-gray-100 px-4 py-3">
          <div>
            <h2 className="text-sm font-bold text-gray-900">Persisted jobs</h2>
            <p className="mt-1 text-[11px] text-gray-500">
              Closing this tab won&apos;t stop a running scrape. Reopen this page and refresh jobs to reconnect.
            </p>
          </div>
          <button type="button" onClick={() => void refreshJobs()} disabled={refreshingJobs} className="inline-flex items-center gap-1 rounded-lg border border-gray-300 bg-white px-3 py-2 text-xs disabled:opacity-50">
            <RefreshCw size={13} className={refreshingJobs ? "animate-spin" : ""} />
            {refreshingJobs ? "Refreshing…" : "Refresh jobs"}
          </button>
        </div>
        {jobExportError && <p role="alert" className="border-b border-red-100 bg-red-50 px-4 py-2 text-xs text-red-700">{jobExportError}</p>}
        {loading ? <p className="p-8 text-center text-xs text-gray-500">Loading jobs…</p> : jobs.length ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-left text-xs">
              <thead className="bg-gray-50 text-[11px] uppercase text-gray-500"><tr><th className="px-4 py-3">Job</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Browser</th><th className="px-4 py-3">Page</th><th className="px-4 py-3">Discovered</th><th className="px-4 py-3">Extracted</th><th className="px-4 py-3">Skipped</th><th className="px-4 py-3">Failed</th><th className="px-4 py-3">Started / ended</th><th className="px-4 py-3">Download / Action</th></tr></thead>
              <tbody className="divide-y divide-gray-100">{jobs.map((job) => (
                <React.Fragment key={job.job_id}>
                <tr>
                  <td className="px-4 py-3"><span title={job.job_id} aria-label={`Job ID ${job.job_id}`} className="font-mono">{job.job_id.slice(0, 8)}</span><p className="mt-1 text-[11px] text-gray-400">{job.district_filter || "All districts"}</p></td>
                  <td className="px-4 py-3">{job.status}{job.status === "Failed" && <><p className="mt-1 text-[11px] text-red-700">{job.error_message || "Scrape failed. Open details for the recorded error."}</p><button type="button" onClick={() => void openJobLogs(job.job_id, "failed")} className="mt-1 rounded border border-red-200 px-2 py-1 text-[10px] text-red-700 hover:bg-red-50">View error</button></>}{job.status === "Interrupted" && <p className="mt-1 text-[11px] text-amber-700">Backend restarted; saved projects are preserved. Start a new job to continue.</p>}</td>
                  <td className="px-4 py-3">{job.headless ? "Headless" : "Visible"}</td>
                  <td className="px-4 py-3">{job.current_page} / {job.total_pages || "—"}</td>
                  <td className="px-4 py-3">{job.projects_discovered}</td>
                  <td className="px-4 py-3">{job.projects_extracted}</td>
                  <td className="px-4 py-3">{job.projects_skipped}{job.projects_skipped > 0 && <button type="button" onClick={() => void openJobLogs(job.job_id, "skipped")} className="ml-2 rounded border border-amber-200 px-2 py-1 text-[10px] text-amber-800 hover:bg-amber-50">View</button>}</td>
                  <td className="px-4 py-3">{job.projects_failed}{(job.projects_failed > 0 || job.status === "Failed") && <button type="button" onClick={() => void openJobLogs(job.job_id, "failed")} className="ml-2 rounded border border-red-200 px-2 py-1 text-[10px] text-red-700 hover:bg-red-50">View</button>}</td>
                  <td className="px-4 py-3">{job.started_at ? new Date(job.started_at).toLocaleString() : "—"}<p className="mt-1 text-[11px] text-gray-400">{job.completed_at ? new Date(job.completed_at).toLocaleString() : "Not finished"}</p></td>
                  <td className="px-4 py-3"><div className="flex items-center gap-2">
                    <button type="button" onClick={() => void toggleJobDetails(job.job_id)} className="rounded border border-gray-200 px-2 py-1 text-[11px] text-gray-700 hover:bg-gray-50">
                      {expandedJobId === job.job_id ? "Hide details" : "Details"}
                    </button>
                    <button type="button" disabled={jobExporting !== null || job.projects_extracted + job.projects_skipped === 0} onClick={() => void exportJobData(job.job_id, "csv")} className="inline-flex items-center gap-1 rounded border border-emerald-200 bg-emerald-50 px-2 py-1 text-[11px] font-medium text-emerald-800 disabled:opacity-50" title="Download this job's projects as CSV"><Download size={12} />{jobExporting === `${job.job_id}-csv` ? "…" : "CSV"}</button>
                    <button type="button" disabled={jobExporting !== null || job.projects_extracted + job.projects_skipped === 0} onClick={() => void exportJobData(job.job_id, "xlsx")} className="inline-flex items-center gap-1 rounded border border-blue-200 bg-blue-50 px-2 py-1 text-[11px] font-medium text-blue-800 disabled:opacity-50" title="Download this job's projects as Excel"><Download size={12} />{jobExporting === `${job.job_id}-xlsx` ? "…" : "Excel"}</button>
                    {job.status === "In Progress" && <button aria-label={`Stop ${job.job_id}`} onClick={() => void stop(job.job_id)} className="text-red-700"><Square size={14} /></button>}
                    <button type="button" aria-label={`Delete history for ${job.job_id}`} title="Delete job history; saved projects are kept" disabled={deletingJob !== null || job.status === "In Progress" || job.status === "Queued"} onClick={() => void deleteJob(job.job_id)} className="rounded p-1 text-red-700 hover:bg-red-50 disabled:opacity-40">
                      <Trash2 size={14} />
                    </button>
                  </div></td>
                </tr>
                {expandedJobId === job.job_id && (
                  <tr>
                    <td colSpan={10} className="bg-gray-50 px-4 py-3">
                      {jobDetailsLoading === job.job_id ? (
                        <p role="status" className="text-xs text-gray-600">Loading job details…</p>
                      ) : jobDetailsError ? (
                        <p role="alert" className="text-xs text-red-700">{jobDetailsError}</p>
                      ) : (
                        <div className="space-y-2">
                          {jobDetails[job.job_id]?.error_message && (
                            <p className="text-xs font-medium text-red-700">
                              Job error: {jobDetails[job.job_id].error_message}
                            </p>
                          )}
                          {jobDetails[job.job_id]?.logs?.length ? (
                            <>
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="text-[11px] text-gray-500">Show:</span>
                              {(["all", "skipped", "failed"] as const).map((filter) => (
                                <button
                                  key={filter}
                                  type="button"
                                  onClick={() => void openJobLogs(job.job_id, filter)}
                                  className={`rounded border px-2 py-1 text-[10px] ${jobLogFilters[job.job_id] === filter ? "border-blue-300 bg-blue-50 text-blue-700" : "border-gray-200 text-gray-600"}`}
                                >
                                  {filter === "all" ? "All logs" : filter === "skipped" ? "Skipped" : "Failures"}
                                </button>
                              ))}
                            </div>
                            <ul className="max-h-64 space-y-1 overflow-y-auto text-xs">
                              {jobDetails[job.job_id].logs?.filter((log) => {
                                const filter = jobLogFilters[job.job_id] || "all";
                                if (filter === "skipped") return /skip|duplicate|repeat/i.test(log.message);
                                if (filter === "failed") return log.level === "ERROR" || /fail|error/i.test(log.message);
                                return true;
                              }).map((log, index) => (
                                <li key={`${log.created_at}-${index}`} className={log.level === "ERROR" ? "text-red-700" : "text-gray-700"}>
                                  <span className="mr-2 font-semibold">{log.level}</span>
                                  <time className="mr-2 text-gray-500">{new Date(log.created_at).toLocaleString()}</time>
                                  {log.message}
                                </li>
                              ))}
                            </ul>
                            {!(jobDetails[job.job_id].logs || []).some((log) => {
                              const filter = jobLogFilters[job.job_id] || "all";
                              if (filter === "skipped") return /skip|duplicate|repeat/i.test(log.message);
                              if (filter === "failed") return log.level === "ERROR" || /fail|error/i.test(log.message);
                              return true;
                            }) && <p className="text-xs text-gray-600">No {jobLogFilters[job.job_id] === "skipped" ? "skip" : "failure"} log entries were recorded.</p>}
                            </>
                          ) : (
                            <p className="text-xs text-gray-600">No diagnostic log entries were saved for this job.</p>
                          )}
                        </div>
                      )}
                    </td>
                  </tr>
                )}
                </React.Fragment>
              ))}</tbody>
            </table>
          </div>
        ) : <p className="p-8 text-center text-xs text-gray-500">No Telangana scrape jobs have been recorded.</p>}
      </section>
    </div>
  );
}
