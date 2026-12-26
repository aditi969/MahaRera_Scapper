"use client";

import React, { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import { PageHeader } from "@/shared/components/layout/PageHeader";
import { fetchTelanganaMap, fetchTelanganaOverview } from "@/telangana/lib/api";
import { TelanganaMapResponse, TelanganaOverview } from "@/telangana/types";

const TelanganaProjectMap = dynamic(() => import("@/telangana/components/TelanganaProjectMap"), {
  ssr: false,
  loading: () => <div className="flex h-[600px] items-center justify-center rounded-xl bg-gray-100 text-xs text-gray-500">Loading map…</div>,
});

export default function TelanganaMapPage() {
  const [overview, setOverview] = useState<TelanganaOverview | null>(null);
  const [data, setData] = useState<TelanganaMapResponse | null>(null);
  const [district, setDistrict] = useState("");
  const [status, setStatus] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchTelanganaOverview().then((result) => {
      setOverview(result);
      setError(null);
    }).catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : "Could not load Telangana filters.");
    });
  }, []);

  useEffect(() => {
    fetchTelanganaMap({ district, status }).then((result) => {
      setData(result);
      setError(null);
    }).catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : "Could not load Telangana map records.");
    });
  }, [district, status]);

  const selectClass = "rounded-lg border border-gray-300 bg-white px-3 py-2 text-xs text-gray-700";
  return (
    <div className="space-y-5">
      <PageHeader title="Telangana Interactive Map" subtitle="Only Telangana projects with saved coordinates are plotted" breadcrumbs={[{ label: "TelanganaRERA", href: "/telangana" }, { label: "Interactive Map" }]} />
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
        <select className={selectClass} value={district} onChange={(event) => setDistrict(event.target.value)}>
          <option value="">All districts</option>
          {overview?.by_district.map((entry) => <option key={entry.district} value={entry.district}>{entry.district}</option>)}
        </select>
        <select className={selectClass} value={status} onChange={(event) => setStatus(event.target.value)}>
          <option value="">All statuses</option>
          {overview?.by_status.map((entry) => <option key={entry.status} value={entry.status}>{entry.status}</option>)}
        </select>
        <span className="text-xs text-gray-500">{data?.plotted_projects ?? "—"} plotted · {data?.total_projects_with_coordinates ?? "—"} matching records with coordinates</span>
      </div>
      {error && <p role="alert" className="text-xs text-red-700">{error}</p>}
      {data?.projects.length ? (
        <TelanganaProjectMap projects={data.projects} />
      ) : (
        <div className="rounded-xl border border-gray-200 bg-white p-12 text-center text-xs text-gray-500">
          The Telangana workbook source has no latitude or longitude columns, and no saved projects currently have coordinates. The map is unavailable for this source; no locations have been inferred or fabricated.
        </div>
      )}
    </div>
  );
}
