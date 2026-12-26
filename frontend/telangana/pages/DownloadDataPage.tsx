"use client";

import React, { useEffect, useState } from "react";
import { Download, Search } from "lucide-react";
import { PageHeader } from "@/shared/components/layout/PageHeader";
import { Pagination } from "@/shared/components/ui/Pagination";
import {
  downloadTelanganaExport,
  fetchTelanganaOverview,
  fetchTelanganaProjects,
  fetchTelanganaScraperOptions,
} from "@/telangana/lib/api";
import { TelanganaOverview, TelanganaProjectList } from "@/telangana/types";

export default function TelanganaDownloadDataPage() {
  const [results, setResults] = useState<TelanganaProjectList | null>(null);
  const [overview, setOverview] = useState<TelanganaOverview | null>(null);
  const [districts, setDistricts] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [district, setDistrict] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState<"csv" | "xlsx" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [optionsError, setOptionsError] = useState<string | null>(null);

  useEffect(() => {
    fetchTelanganaOverview()
      .then(setOverview)
      .catch((reason) => {
        setError(reason instanceof Error ? reason.message : "Could not load project filters.");
      });

    fetchTelanganaScraperOptions()
      .then((options) => setDistricts(options.districts))
      .catch((reason) => {
        setOptionsError(
          reason instanceof Error ? reason.message : "Could not load district options.",
        );
      });
  }, []);

  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(() => {
      setLoading(true);
      setError(null);
      fetchTelanganaProjects({
        q: query.trim() || undefined,
        district: district || undefined,
        status: status || undefined,
        page,
        page_size: 10,
        sort_by: "scraped_at",
        sort_dir: "desc",
      })
        .then((data) => {
          if (active) setResults(data);
        })
        .catch((reason) => {
          if (active) {
            setError(
              reason instanceof Error ? reason.message : "Could not load saved project data.",
            );
          }
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }, 250);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [district, page, query, status]);

  const exportData = async (format: "csv" | "xlsx") => {
    try {
      setExporting(format);
      setError(null);
      await downloadTelanganaExport(format, {
        q: query.trim() || undefined,
        district: district || undefined,
        status: status || undefined,
      });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Export failed.");
    } finally {
      setExporting(null);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Download Data"
        subtitle="Search, filter, and export saved Telangana RERA project records"
        breadcrumbs={[
          { label: "TelanganaRERA", href: "/telangana" },
          { label: "Download Data" },
        ]}
      />

      <section className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
        <div className="border-b border-gray-100 px-4 py-3">
          <h2 className="text-sm font-bold text-gray-900">Saved Telangana Project Data</h2>
          <p className="mt-1 text-[11px] text-gray-500">
            Search, filter, and download all stored project fields as CSV or Excel.
          </p>
        </div>
        <div className="space-y-3 border-b border-gray-100 p-4">
          <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-[minmax(220px,1fr)_180px_180px_auto_auto]">
            <label className="relative">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
              <input
                value={query}
                onChange={(event) => {
                  setPage(1);
                  setQuery(event.target.value);
                }}
                placeholder="Search RERA ID / name..."
                className="w-full rounded-lg border border-gray-300 py-2 pl-9 pr-3 text-xs"
              />
            </label>
            <select
              value={district}
              onChange={(event) => {
                setPage(1);
                setDistrict(event.target.value);
              }}
              className="rounded-lg border border-gray-300 bg-white px-3 py-2 text-xs"
            >
              <option value="">All Districts</option>
              {districts.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>
            <select
              value={status}
              onChange={(event) => {
                setPage(1);
                setStatus(event.target.value);
              }}
              className="rounded-lg border border-gray-300 bg-white px-3 py-2 text-xs"
            >
              <option value="">All Statuses</option>
              {overview?.by_status.map(({ status: projectStatus }) => (
                <option key={projectStatus} value={projectStatus}>{projectStatus}</option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => void exportData("csv")}
              disabled={!!exporting || loading || !results?.total}
              className="inline-flex items-center justify-center gap-1 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800 disabled:opacity-50"
            >
              <Download size={13} />
              {exporting === "csv"
                ? "Downloading…"
                : `Download CSV (${(results?.total ?? 0).toLocaleString()})`}
            </button>
            <button
              type="button"
              onClick={() => void exportData("xlsx")}
              disabled={!!exporting || loading || !results?.total}
              className="inline-flex items-center justify-center gap-1 rounded-lg border border-blue-300 bg-blue-50 px-3 py-2 text-xs font-medium text-blue-800 disabled:opacity-50"
            >
              <Download size={13} />
              {exporting === "xlsx"
                ? "Downloading…"
                : `Download Excel (${(results?.total ?? 0).toLocaleString()})`}
            </button>
          </div>
          {optionsError && <p role="status" className="text-xs text-amber-700">{optionsError}</p>}
          {error && <p role="alert" className="text-xs text-red-700">{error}</p>}
          <p className="text-[11px] text-gray-500">
            {loading ? "Loading saved projects…" : `${(results?.total ?? 0).toLocaleString()} matching records`}
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-left text-xs">
            <thead className="bg-gray-50 text-[11px] uppercase tracking-wide text-gray-500">
              <tr>
                <th className="px-4 py-3">TelanganaRERA ID</th>
                <th className="px-4 py-3">Project</th>
                <th className="px-4 py-3">District</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Taluka / Locality</th>
                <th className="px-4 py-3">Completion</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {loading ? (
                <tr><td colSpan={6} className="px-4 py-8 text-center text-gray-500">Loading saved projects…</td></tr>
              ) : results?.items.length ? results.items.map((project) => (
                <tr key={project.rera_id}>
                  <td className="px-4 py-3 font-medium text-blue-700">{project.rera_id}</td>
                  <td className="px-4 py-3">{project.project_name || "Not recorded"}</td>
                  <td className="px-4 py-3">{project.district || "Not recorded"}</td>
                  <td className="px-4 py-3">{project.registration_status || "Not recorded"}</td>
                  <td className="px-4 py-3">
                    {[project.mandal, project.village].filter(Boolean).join(" / ") || "Not recorded"}
                  </td>
                  <td className="px-4 py-3">{project.proposed_completion_date || "—"}</td>
                </tr>
              )) : (
                <tr><td colSpan={6} className="px-4 py-8 text-center text-gray-500">No saved Telangana projects match these filters.</td></tr>
              )}
            </tbody>
          </table>
        </div>
        {results && results.total > 0 && (
          <Pagination
            currentPage={results.page}
            totalPages={results.total_pages}
            totalItems={results.total}
            pageSize={results.page_size}
            onPageChange={setPage}
          />
        )}
      </section>
    </div>
  );
}
