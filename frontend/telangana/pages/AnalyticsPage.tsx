"use client";

import React, { useEffect, useState } from "react";
import { BarChart, Bar, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { PageHeader } from "@/shared/components/layout/PageHeader";
import { ErrorState } from "@/shared/components/ui/ErrorState";
import { fetchTelanganaAnalytics } from "@/telangana/lib/api";
import { TelanganaOverview } from "@/telangana/types";

type AnalyticsData = TelanganaOverview & {
  top_promoters: Array<{ promoter_name: string; projects: number }>;
  building_statistics: Record<string, number>;
};

function Stat({ label, value }: { label: string; value: number }) {
  return <div className="rounded-xl border border-gray-200 bg-white p-4 shadow-sm"><p className="text-xs text-gray-500">{label}</p><p className="mt-2 text-xl font-bold text-gray-900">{value.toLocaleString()}</p></div>;
}

export default function TelanganaAnalyticsPage() {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    fetchTelanganaAnalytics().then(setData).catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : "Could not load Telangana analytics.");
    });
  }, []);

  return (
    <div className="space-y-5">
      <PageHeader title="Telangana Analytics" subtitle="Aggregations from Telangana RERA records only" breadcrumbs={[{ label: "TelanganaRERA", href: "/telangana" }, { label: "Analytics" }]} />
      {error ? <ErrorState message={error} /> : !data ? <p className="py-12 text-center text-xs text-gray-500">Loading Telangana analytics…</p> : (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Total projects" value={data.total_projects} />
            <Stat label="Recorded promoters" value={data.top_promoters.length} />
            <Stat label="Total buildings" value={data.building_statistics.total_buildings ?? 0} />
            <Stat label="Total apartments" value={data.building_statistics.total_apartments ?? 0} />
          </div>
          <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
            <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
              <h2 className="mb-4 text-sm font-bold text-gray-900">Projects by district</h2>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.by_district} layout="vertical" margin={{ left: 24 }}>
                    <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                    <XAxis type="number" allowDecimals={false} />
                    <YAxis type="category" dataKey="district" width={100} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#2563eb" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
            <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
              <h2 className="mb-4 text-sm font-bold text-gray-900">Registration trends</h2>
              <p className="mb-3 text-xs text-gray-500">
                Projects grouped by registration year using the portal&apos;s registration date, not the scrape date. Missing registration dates are not counted.
              </p>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.registration_trends}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="year" />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#0f766e" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
            <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
              <h2 className="mb-4 text-sm font-bold text-gray-900">Registration statuses</h2>
              <p className="mb-3 text-xs text-gray-500">
                Counts projects by the status captured from Telangana RERA. Unknown means the portal status was not recorded.
              </p>
              <div className="space-y-2">{data.by_status.length ? data.by_status.map((row) => <div key={row.status} className="flex justify-between rounded-lg bg-gray-50 px-3 py-2 text-xs"><span>{row.status}</span><strong>{row.count}</strong></div>) : <p className="text-xs text-gray-500">No status data available.</p>}</div>
            </section>
            <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
              <h2 className="mb-4 text-sm font-bold text-gray-900">Promoters by project count</h2>
              <div className="space-y-2">{data.top_promoters.length ? data.top_promoters.map((row) => <div key={row.promoter_name} className="flex justify-between gap-3 rounded-lg bg-gray-50 px-3 py-2 text-xs"><span className="truncate">{row.promoter_name}</span><strong>{row.projects}</strong></div>) : <p className="text-xs text-gray-500">No promoter data available.</p>}</div>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
