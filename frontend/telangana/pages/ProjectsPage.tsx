"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Download, Search } from "lucide-react";
import { PageHeader } from "@/shared/components/layout/PageHeader";
import { Pagination } from "@/shared/components/ui/Pagination";
import { fetchTelanganaOverview, fetchTelanganaProjects, downloadTelanganaExport } from "@/telangana/lib/api";
import { TelanganaOverview, TelanganaProjectList } from "@/telangana/types";

export default function TelanganaProjectsPage() {
  const [results, setResults] = useState<TelanganaProjectList | null>(null);
  const [overview, setOverview] = useState<TelanganaOverview | null>(null);
  const [q, setQ] = useState("");
  const [district, setDistrict] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [sortBy, setSortBy] = useState("scraped_at");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const [projects, summary] = await Promise.all([
        fetchTelanganaProjects({ q, district, status, page, page_size: 20, sort_by: sortBy, sort_dir: sortDir }),
        overview ? Promise.resolve(overview) : fetchTelanganaOverview(),
      ]);
      setResults(projects);
      setOverview(summary);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load Telangana projects.");
    } finally {
      setLoading(false);
    }
  }, [district, overview, page, q, sortBy, sortDir, status]);

  useEffect(() => {
    void load();
  }, [load]);

  const exportFile = async (format: "csv" | "xlsx") => {
    try {
      setExporting(format);
      setError(null);
      await downloadTelanganaExport(format, { district, status });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Export failed.");
    } finally {
      setExporting(null);
    }
  };

  const selectClass = "rounded-lg border border-gray-300 bg-white px-3 py-2 text-xs text-gray-700";

  return (
    <div className="space-y-5">
      <PageHeader
        title="Telangana Project Explorer"
        subtitle="Search and export Telangana RERA registration records"
        breadcrumbs={[{ label: "TelanganaRERA", href: "/telangana" }, { label: "Project Explorer" }]}
        action={
          <div className="flex gap-2">
            <button onClick={() => void exportFile("csv")} disabled={!!exporting} className="inline-flex items-center gap-1 rounded-lg border border-gray-300 bg-white px-3 py-2 text-xs font-medium text-gray-700 disabled:opacity-50">
              <Download size={14} /> {exporting === "csv" ? "Exporting…" : "CSV"}
            </button>
            <button onClick={() => void exportFile("xlsx")} disabled={!!exporting} className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-2 text-xs font-medium text-white disabled:opacity-50">
              <Download size={14} /> {exporting === "xlsx" ? "Exporting…" : "Excel"}
            </button>
          </div>
        }
      />

      <section className="rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-[1fr_200px_200px_auto]">
          <label className="relative">
            <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input value={q} onChange={(event) => { setPage(1); setQ(event.target.value); }} placeholder="Project, promoter, or Telangana RERA ID" className="w-full rounded-lg border border-gray-300 py-2 pl-9 pr-3 text-xs outline-none focus:border-blue-500" />
          </label>
          <select className={selectClass} value={district} onChange={(event) => { setPage(1); setDistrict(event.target.value); }}>
            <option value="">All districts</option>
            {overview?.by_district.map((entry) => <option key={entry.district} value={entry.district}>{entry.district}</option>)}
          </select>
          <select className={selectClass} value={status} onChange={(event) => { setPage(1); setStatus(event.target.value); }}>
            <option value="">All registration statuses</option>
            {overview?.by_status.map((entry) => <option key={entry.status} value={entry.status}>{entry.status}</option>)}
          </select>
          <select className={selectClass} value={`${sortBy}:${sortDir}`} onChange={(event) => {
            const [column, direction] = event.target.value.split(":");
            setSortBy(column);
            setSortDir(direction as "asc" | "desc");
          }}>
            <option value="scraped_at:desc">Recently scraped</option>
            <option value="project_name:asc">Project name A–Z</option>
            <option value="registration_date:desc">Newest registration</option>
            <option value="proposed_completion_date:asc">Completion date</option>
          </select>
        </div>
        {error && <p role="alert" className="mt-3 text-xs text-red-700">{error}</p>}
      </section>

      <section className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
        <div className="flex items-center justify-between border-b border-gray-100 px-4 py-3">
          <h2 className="text-sm font-bold text-gray-900">Registered projects</h2>
          <span className="text-xs text-gray-500">{results?.total.toLocaleString() ?? "—"} records</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[980px] text-left text-xs">
            <thead className="bg-gray-50 text-[11px] uppercase tracking-wide text-gray-500">
              <tr>
                <th className="px-4 py-3">Project / Registration ID</th>
                <th className="px-4 py-3">Promoter</th>
                <th className="px-4 py-3">District / Mandal</th>
                <th className="px-4 py-3">Registration status</th>
                <th className="px-4 py-3">Completion date</th>
                <th className="px-4 py-3">Buildings / apartments</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {loading ? (
                <tr><td colSpan={6} className="px-4 py-12 text-center text-gray-500">Loading Telangana records…</td></tr>
              ) : results?.items.length ? results.items.map((project) => (
                <tr key={project.rera_id} className="hover:bg-gray-50">
                  <td className="px-4 py-3">
                    <Link href={`/telangana/projects/${encodeURIComponent(project.rera_id)}`} className="font-semibold text-blue-700 hover:underline">
                      {project.project_name || "Unnamed project"}
                    </Link>
                    <p className="mt-1 text-[11px] text-gray-500">{project.rera_id}</p>
                  </td>
                  <td className="px-4 py-3 text-gray-700">{project.promoter_name || "Not recorded"}</td>
                  <td className="px-4 py-3 text-gray-700">{[project.district, project.mandal].filter(Boolean).join(" / ") || "Not recorded"}</td>
                  <td className="px-4 py-3 text-gray-700">{project.registration_status || "Not recorded"}</td>
                  <td className="px-4 py-3 text-gray-700">{project.proposed_completion_date || "—"}</td>
                  <td className="px-4 py-3 text-gray-700">{project.total_buildings ?? "—"} / {project.total_apartments ?? "—"}</td>
                </tr>
              )) : (
                <tr><td colSpan={6} className="px-4 py-12 text-center text-gray-500">No Telangana projects match these filters.</td></tr>
              )}
            </tbody>
          </table>
        </div>
        {results && <Pagination currentPage={results.page} totalPages={results.total_pages} totalItems={results.total} pageSize={results.page_size} onPageChange={setPage} />}
      </section>
    </div>
  );
}
