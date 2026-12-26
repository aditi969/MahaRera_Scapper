import {
  TelanganaCaptchaHealth,
  TelanganaCaptchaChallenge,
  TelanganaMapResponse,
  TelanganaOverview,
  TelanganaProjectDetail,
  TelanganaProjectList,
  TelanganaQualityReport,
  TelanganaScrapeJob,
} from "@/telangana/types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/telangana${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      message = body.detail ?? message;
    } catch {
      message = response.statusText || message;
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export function fetchTelanganaOverview() {
  return request<TelanganaOverview>("/overview");
}

export function fetchTelanganaProjects(params: {
  q?: string;
  project_name?: string;
  promoter_name?: string;
  rera_id?: string;
  district?: string;
  status?: string;
  page?: number;
  page_size?: number;
  sort_by?: string;
  sort_dir?: "asc" | "desc";
}) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") query.set(key, String(value));
  });
  return request<TelanganaProjectList>(`/projects?${query.toString()}`);
}

export function fetchTelanganaProject(reraId: string) {
  return request<TelanganaProjectDetail>(`/projects/${encodeURIComponent(reraId)}`);
}

export function fetchTelanganaAnalytics() {
  return request<TelanganaOverview & {
    top_promoters: Array<{ promoter_name: string; projects: number }>;
    building_statistics: Record<string, number>;
  }>("/analytics");
}

export function fetchTelanganaMap(params: { district?: string; status?: string } = {}) {
  const query = new URLSearchParams();
  if (params.district) query.set("district", params.district);
  if (params.status) query.set("status", params.status);
  return request<TelanganaMapResponse>(`/map?${query.toString()}`);
}

export function fetchTelanganaCaptcha() {
  return request<TelanganaCaptchaHealth>("/captcha");
}

export function checkTelanganaWebsite() {
  return request<{ website_accessibility_status: string; error_message: string | null; checked_at: string }>(
    "/captcha/website-check",
    { method: "POST" },
  );
}

export function fetchTelanganaJobs() {
  return request<TelanganaScrapeJob[]>("/scraper/status");
}

export function fetchTelanganaJob(jobId: string) {
  return request<TelanganaScrapeJob>(`/scraper/status/${encodeURIComponent(jobId)}`);
}

export function startTelanganaJob(input: {
  district?: string;
  project_name?: string;
  promoter_name?: string;
  registration_number?: string;
  taluka?: string;
  village?: string;
  completion_date_from?: string;
  completion_date_to?: string;
  project_type?: string;
  plot_bearing?: string;
  skip_duplicates: boolean;
  smart_check: boolean;
  workers: number;
  headless: boolean;
}) {
  return request<TelanganaScrapeJob>("/scraper/start", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function fetchTelanganaScraperOptions() {
  return request<{ districts: string[]; project_types: string[] }>("/scraper/options");
}

export function stopTelanganaJob(jobId: string) {
  return request<{ job_id: string; status: string }>(
    `/scraper/stop/${encodeURIComponent(jobId)}`,
    { method: "POST" },
  );
}

export function deleteTelanganaJob(jobId: string) {
  return request<{ job_id: string; status: string }>(
    `/scraper/jobs/${encodeURIComponent(jobId)}`,
    { method: "DELETE" },
  );
}

export function fetchTelanganaJobCaptcha(jobId: string) {
  return request<TelanganaCaptchaChallenge>(
    `/scraper/captcha/${encodeURIComponent(jobId)}`,
  );
}

export function submitTelanganaJobCaptcha(jobId: string, answer: string) {
  return request<{ job_id: string; status: string }>(
    `/scraper/captcha/${encodeURIComponent(jobId)}`,
    { method: "POST", body: JSON.stringify({ answer }) },
  );
}

export function refreshTelanganaJobCaptcha(jobId: string) {
  return request<{ job_id: string; status: string }>(
    `/scraper/captcha/${encodeURIComponent(jobId)}/refresh`,
    { method: "POST" },
  );
}

export function fetchTelanganaQuality() {
  return request<TelanganaQualityReport>("/data-quality");
}

export function runTelanganaQualityCheck() {
  return request<{ projects_checked: number; issues_found: number }>("/data-quality/run", {
    method: "POST",
  });
}

export async function downloadTelanganaExport(
  format: "csv" | "xlsx",
  params: { q?: string; district?: string; status?: string } = {},
) {
  const query = new URLSearchParams({ format });
  if (params.q) query.set("q", params.q);
  if (params.district) query.set("district", params.district);
  if (params.status) query.set("status", params.status);
  const response = await fetch(`/api/telangana/projects/export?${query.toString()}`, {
    cache: "no-store",
  });
  if (!response.ok) throw new Error(`Export failed (${response.status})`);
  const blob = await response.blob();
  const href = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.download = `telangana_rera_projects.${format}`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(href), 1000);
}

export async function downloadTelanganaJobExport(
  jobId: string,
  format: "csv" | "xlsx",
) {
  const response = await fetch(
    `/api/telangana/scraper/jobs/${encodeURIComponent(jobId)}/export?format=${format}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    let message = `Job export failed (${response.status})`;
    try {
      const body = await response.json();
      message = body.detail ?? message;
    } catch {
      message = response.statusText || message;
    }
    throw new Error(message);
  }
  const blob = await response.blob();
  const href = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.download = `telangana_rera_job_${jobId}.${format}`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(href), 1000);
}
