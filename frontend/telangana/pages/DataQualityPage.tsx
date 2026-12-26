"use client";

import React, { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { PageHeader } from "@/shared/components/layout/PageHeader";
import { fetchTelanganaQuality, runTelanganaQualityCheck } from "@/telangana/lib/api";
import { TelanganaQualityReport } from "@/telangana/types";

export default function TelanganaDataQualityPage() {
  const [data, setData] = useState<TelanganaQualityReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const load = useCallback(async () => {
    try {
      setError(null);
      setData(await fetchTelanganaQuality());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load Telangana data quality.");
    }
  }, []);
  useEffect(() => { void load(); }, [load]);
  const runCheck = async () => {
    try {
      setRunning(true);
      setError(null);
      await runTelanganaQualityCheck();
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Data quality checks failed.");
    } finally {
      setRunning(false);
    }
  };

  const metrics = data ? [
    ["Total projects", data.total_projects],
    ["Missing project names", data.missing_project_name],
    ["Missing promoter names", data.missing_promoter_name],
    ["Duplicate registration IDs", data.duplicate_registration_ids],
  ] as const : [];

  return (
    <div className="space-y-5">
      <PageHeader title="Telangana Data Quality" subtitle="Telangana-specific completeness and validation checks" breadcrumbs={[{ label: "TelanganaRERA", href: "/telangana" }, { label: "Data Quality" }]} action={<button onClick={() => void runCheck()} disabled={running} className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-2 text-xs font-medium text-white disabled:opacity-50"><RefreshCw size={13} />{running ? "Checking…" : "Run checks"}</button>} />
      {error && <p role="alert" className="text-xs text-red-700">{error}</p>}
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {metrics.map(([label, value]) => <div key={label} className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm"><p className="text-xs text-gray-500">{label}</p><p className="mt-2 text-2xl font-bold text-gray-900">{value.toLocaleString()}</p></div>)}
      </div>
      <section className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
        <div className="border-b border-gray-100 px-4 py-3"><h2 className="text-sm font-bold text-gray-900">Validation findings</h2></div>
        {data?.recent_checks.length ? <div className="overflow-x-auto"><table className="w-full min-w-[700px] text-left text-xs"><thead className="bg-gray-50 text-[11px] uppercase text-gray-500"><tr><th className="px-4 py-3">Registration ID</th><th className="px-4 py-3">Issue</th><th className="px-4 py-3">Severity</th><th className="px-4 py-3">Details</th><th className="px-4 py-3">Checked</th></tr></thead><tbody className="divide-y divide-gray-100">{data.recent_checks.map((check, index) => <tr key={`${check.rera_id}-${check.issue_type}-${index}`}><td className="px-4 py-3">{check.rera_id}</td><td className="px-4 py-3">{check.issue_type.replaceAll("_", " ")}</td><td className="px-4 py-3">{check.severity}</td><td className="px-4 py-3">{check.details || "—"}</td><td className="px-4 py-3">{new Date(check.checked_at).toLocaleString()}</td></tr>)}</tbody></table></div> : <p className="p-8 text-center text-xs text-gray-500">No Telangana data quality issues recorded.</p>}
      </section>
      <p className="text-[11px] text-gray-500">Checks cover project name, promoter name, and district completeness. No Maharashtra registration-number regex is applied.</p>
    </div>
  );
}
