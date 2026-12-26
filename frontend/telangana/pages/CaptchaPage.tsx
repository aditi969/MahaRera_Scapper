"use client";

import React, { useEffect, useState } from "react";
import { PageHeader } from "@/shared/components/layout/PageHeader";
import { checkTelanganaWebsite, fetchTelanganaCaptcha } from "@/telangana/lib/api";
import { TelanganaCaptchaHealth } from "@/telangana/types";

export default function TelanganaCaptchaPage() {
  const [data, setData] = useState<TelanganaCaptchaHealth | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);

  const load = async () => {
    try {
      setData(await fetchTelanganaCaptcha());
      setError(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load CAPTCHA health.");
    }
  };
  useEffect(() => { void load(); }, []);

  const checkSite = async () => {
    try {
      setChecking(true);
      const result = await checkTelanganaWebsite();
      await load();
      if (result.error_message) setError(result.error_message);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Website check failed.");
    } finally {
      setChecking(false);
    }
  };

  const metrics = [
    ["Successful verifications", data?.success_count],
    ["Failed verifications", data?.failure_count],
    ["Retries", data?.retry_count],
    ["Manual verification required", data?.manual_required_count],
  ];
  return (
    <div className="space-y-5">
      <PageHeader title="Telangana CAPTCHA Health" subtitle="Verification events and official portal availability" breadcrumbs={[{ label: "TelanganaRERA", href: "/telangana" }, { label: "CAPTCHA Health" }]} action={<button onClick={() => void checkSite()} disabled={checking} className="rounded-lg bg-blue-600 px-3 py-2 text-xs font-medium text-white disabled:opacity-50">{checking ? "Checking…" : "Check website"}</button>} />
      {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-800">{error}</p>}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map(([label, value]) => <div key={label} className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm"><p className="text-xs text-gray-500">{label}</p><p className="mt-2 text-2xl font-bold text-gray-900">{value ?? "—"}</p></div>)}
      </div>
      <section className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-xs leading-5 text-blue-900">
        CAPTCHA challenges are displayed in Scraper Control and require a human to enter the answer. The scraper does not use OCR or automated CAPTCHA solving.
      </section>
      <section className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
        <div className="flex items-center justify-between border-b border-gray-100 px-4 py-3"><h2 className="text-sm font-bold text-gray-900">Recent CAPTCHA events</h2><span className="text-xs text-gray-500">Portal: {data?.website_accessibility_status ?? "Loading"}</span></div>
        {data?.recent_events.length ? <div className="divide-y divide-gray-100">{data.recent_events.map((event) => <div key={event.id} className="flex flex-wrap justify-between gap-2 px-4 py-3 text-xs"><span className="font-medium text-gray-800">{event.status}</span><span className="text-gray-500">{event.error_message || "No error details"}</span><time className="text-gray-400">{new Date(event.created_at).toLocaleString()}</time></div>)}</div> : <p className="p-8 text-center text-xs text-gray-500">No CAPTCHA events have been recorded.</p>}
      </section>
    </div>
  );
}
