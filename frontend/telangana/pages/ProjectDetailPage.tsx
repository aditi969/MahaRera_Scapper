"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ExternalLink } from "lucide-react";
import { PageHeader } from "@/shared/components/layout/PageHeader";
import { ErrorState } from "@/shared/components/ui/ErrorState";
import { fetchTelanganaProject } from "@/telangana/lib/api";
import { TelanganaProjectDetail } from "@/telangana/types";

function DetailCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
      <h2 className="mb-4 text-sm font-bold text-gray-900">{title}</h2>
      {children}
    </section>
  );
}

function Field({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="border-b border-gray-100 py-2 last:border-b-0">
      <dt className="text-[11px] font-medium text-gray-500">{label}</dt>
      <dd className="mt-1 break-words text-xs text-gray-900">
        {value == null || value === "" ? "Not recorded" : value}
      </dd>
    </div>
  );
}

function JsonValue({ value }: { value: unknown }) {
  if (value == null) return <p className="text-xs text-gray-500">No extracted details recorded.</p>;
  return <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-gray-50 p-3 text-[11px] text-gray-700">{JSON.stringify(value, null, 2)}</pre>;
}

export default function TelanganaProjectDetailPage() {
  const params = useParams();
  const reraId = String(params.reraId ?? "");
  const [project, setProject] = useState<TelanganaProjectDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!reraId) return;
    fetchTelanganaProject(reraId).then(setProject).catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : "Could not load this Telangana project.");
    });
  }, [reraId]);

  if (error) {
    return (
      <div className="space-y-5">
        <PageHeader title="Telangana Project Details" breadcrumbs={[{ label: "TelanganaRERA", href: "/telangana" }, { label: "Project Explorer", href: "/telangana/projects" }]} />
        <ErrorState message={error} />
      </div>
    );
  }

  if (!project) {
    return <div className="py-16 text-center text-xs text-gray-500">Loading Telangana project…</div>;
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title={project.project_name || "Telangana Project"}
        subtitle={`Telangana RERA registration ${project.rera_id}`}
        breadcrumbs={[{ label: "TelanganaRERA", href: "/telangana" }, { label: "Project Explorer", href: "/telangana/projects" }, { label: project.rera_id }]}
        action={project.source_url ? <a href={project.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-blue-700 hover:underline">Source <ExternalLink size={13} /></a> : undefined}
      />
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <DetailCard title="Project and registration">
          <dl className="grid grid-cols-1 gap-x-6 sm:grid-cols-2">
            <Field label="Registration status" value={project.registration_status} />
            <Field label="Registration date" value={project.registration_date} />
            <Field label="Proposed completion" value={project.proposed_completion_date} />
            <Field label="Commencement date" value={project.commencement_date} />
            <Field label="District" value={project.district} />
            <Field label="Mandal" value={project.mandal} />
            <Field label="Village" value={project.village} />
            <Field label="Address" value={project.address} />
            <Field label="Pincode" value={project.pincode} />
            <Field label="Data quality" value={project.data_quality_status} />
          </dl>
        </DetailCard>
        <DetailCard title="Promoter information">
          <Field label="Promoter" value={project.promoter_name} />
          <JsonValue value={project.promoter_details} />
          <h3 className="mb-2 mt-5 text-xs font-semibold text-gray-800">Past experience</h3>
          <JsonValue value={project.past_experience} />
        </DetailCard>
        <DetailCard title="Buildings, apartments, and BHK area">
          <dl className="mb-4 grid grid-cols-2 gap-3">
            <Field label="Buildings" value={project.total_buildings} />
            <Field label="Apartments" value={project.total_apartments} />
            <Field label="Booked apartments" value={project.booked_apartments} />
            <Field label="Saleable area (sq. ft.)" value={project.total_saleable_area_sqft} />
          </dl>
          <JsonValue value={project.building_details} />
          <h3 className="mb-2 mt-5 text-xs font-semibold text-gray-800">BHK-wise saleable area</h3>
          <JsonValue value={project.bhk_saleable_area} />
        </DetailCard>
        <DetailCard title="Plot and certificate information">
          <dl className="mb-4">
            <Field label="Certificate registration ID" value={project.certificate_registration_id} />
            <Field label="Certificate date" value={project.certificate_date} />
            <Field label="Certificate commencement" value={project.certificate_commencement_date} />
            <Field label="Certificate end date" value={project.certificate_end_date} />
            <Field label="Certificate URL" value={project.certificate_url ? <a className="text-blue-700 hover:underline" href={project.certificate_url} target="_blank" rel="noreferrer">Open certificate</a> : null} />
          </dl>
          <JsonValue value={project.plot_details} />
        </DetailCard>
      </div>
      {project.extraction_error && (
        <section role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-800">
          Extraction error: {project.extraction_error}
        </section>
      )}
      <div className="text-xs"><Link href="/telangana/projects" className="text-blue-700 hover:underline">← Back to project explorer</Link></div>
    </div>
  );
}
