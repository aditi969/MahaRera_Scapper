"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Activity, Building2, CircleCheck, MapPin, TriangleAlert } from "lucide-react";
import { PageHeader } from "@/shared/components/layout/PageHeader";
import { ErrorState } from "@/shared/components/ui/ErrorState";
import { fetchTelanganaOverview } from "@/telangana/lib/api";
import { TelanganaOverview } from "@/telangana/types";

function Metric({
  label,
  value,
  icon,
  detail,
}: {
  label: string;
  value: number;
  icon: React.ReactNode;
  detail: string;
}) {
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
      <div className="flex items-center justify-between text-xs font-medium text-gray-500">
        <span>{label}</span>
        {icon}
      </div>
      <div className="mt-2 text-2xl font-bold text-gray-900">{value.toLocaleString()}</div>
      <p className="mt-1 text-xs text-gray-400">{detail}</p>
    </div>
  );
}

export default function TelanganaOverviewPage() {
  const [data, setData] = useState<TelanganaOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const loadData = useCallback(async () => {
    try {
      setError(null);
      setData(await fetchTelanganaOverview());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load Telangana RERA data.");
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (error) {
    return (
      <div className="space-y-6">
        <PageHeader title="Telangana RERA Overview" subtitle="TS RERA project intelligence" />
        <ErrorState message={error} onRetry={loadData} />
      </div>
    );
  }

  const maxDistrictCount = Math.max(1, ...(data?.by_district ?? []).map((entry) => entry.count));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Telangana RERA Overview"
        subtitle="Telangana Real Estate Regulatory Authority (TS RERA) data intelligence"
        breadcrumbs={[{ label: "TelanganaRERA" }, { label: "Overview" }]}
        action={
          <Link href="/telangana/projects" className="text-xs font-semibold text-blue-700 hover:underline">
            Explore projects
          </Link>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-6">
        <Metric label="Registered Projects" value={data?.total_projects ?? 0} icon={<Building2 size={18} className="text-blue-600" />} detail="Telangana records only" />
        <Metric label="Scraped Successfully" value={data?.successfully_scraped_projects ?? 0} icon={<CircleCheck size={18} className="text-emerald-600" />} detail="Records with extraction timestamps" />
        <Metric label="In Progress" value={data?.projects_in_progress ?? 0} icon={<Activity size={18} className="text-amber-600" />} detail="Persisted active scrape jobs" />
        <Metric label="Failed Projects" value={data?.failed_projects ?? 0} icon={<TriangleAlert size={18} className="text-red-600" />} detail="Failures recorded by jobs" />
        <Metric label="Pending Projects" value={data?.pending_projects ?? 0} icon={<Activity size={18} className="text-orange-600" />} detail="Pending work recorded by jobs" />
        <Metric label="Districts" value={data?.by_district.length ?? 0} icon={<MapPin size={18} className="text-violet-600" />} detail="Districts represented in records" />
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
          <div className="mb-4">
            <h2 className="text-sm font-bold text-gray-900">Projects by District</h2>
            <p className="mt-1 text-xs text-gray-500">Counts from Telangana project records</p>
          </div>
          {data?.by_district.length ? (
            <div className="space-y-3">
              {data.by_district.map((entry) => (
                <div key={entry.district}>
                  <div className="mb-1 flex justify-between text-xs">
                    <span className="text-gray-700">{entry.district}</span>
                    <span className="font-semibold text-gray-900">{entry.count.toLocaleString()}</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-gray-100">
                    <div className="h-full rounded-full bg-blue-500" style={{ width: `${(entry.count / maxDistrictCount) * 100}%` }} />
                  </div>
                </div>
              ))}
            </div>
          ) : <p className="py-8 text-center text-xs text-gray-500">No Telangana project records yet.</p>}
        </section>

        <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
          <div className="mb-4">
            <h2 className="text-sm font-bold text-gray-900">Latest Scrape Activity</h2>
            <p className="mt-1 text-xs text-gray-500">Persisted Telangana job events</p>
          </div>
          {data?.latest_activity.length ? (
            <ul className="divide-y divide-gray-100">
              {data.latest_activity.map((event, index) => (
                <li key={`${event.job_id}-${event.created_at}-${index}`} className="py-3">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="text-xs text-gray-800">{event.message}</p>
                      <p className="mt-1 text-[11px] text-gray-400">{event.job_id}</p>
                    </div>
                    <time className="shrink-0 text-[11px] text-gray-400">
                      {new Date(event.created_at).toLocaleString()}
                    </time>
                  </div>
                </li>
              ))}
            </ul>
          ) : <p className="py-8 text-center text-xs text-gray-500">No scrape activity recorded.</p>}
        </section>
      </div>

      <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
        <h2 className="text-sm font-bold text-gray-900">Registration Trends</h2>
        <p className="mt-1 text-xs text-gray-500">Grouped by project registration year</p>
        {data?.registration_trends.length ? (
          <div className="mt-4 flex flex-wrap gap-3">
            {data.registration_trends.map((entry) => (
              <div key={entry.year} className="min-w-24 rounded-lg bg-gray-50 px-4 py-3">
                <p className="text-xs text-gray-500">{entry.year}</p>
                <p className="mt-1 text-lg font-bold text-gray-900">{entry.count.toLocaleString()}</p>
              </div>
            ))}
          </div>
        ) : <p className="mt-4 text-xs text-gray-500">Registration date trend data is not available yet.</p>}
      </section>
    </div>
  );
}
