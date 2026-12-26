export interface TelanganaProject {
  rera_id: string;
  project_name: string | null;
  project_type: string | null;
  promoter_name: string | null;
  district: string | null;
  mandal: string | null;
  village: string | null;
  registration_status: string | null;
  registration_date: string | null;
  proposed_completion_date: string | null;
  total_buildings: number | null;
  total_apartments: number | null;
  booked_apartments: number | null;
  total_saleable_area_sqft: number | null;
  data_quality_status: string;
  scraped_at: string | null;
}

export interface TelanganaProjectDetail extends TelanganaProject {
  commencement_date: string | null;
  address: string | null;
  pincode: string | null;
  latitude: number | null;
  longitude: number | null;
  certificate_registration_id: string | null;
  certificate_commencement_date: string | null;
  certificate_end_date: string | null;
  certificate_date: string | null;
  certificate_url: string | null;
  source_url: string | null;
  promoter_details: Record<string, unknown> | null;
  building_details: unknown[] | Record<string, unknown> | null;
  plot_details: unknown[] | Record<string, unknown> | null;
  bhk_saleable_area: unknown[] | Record<string, unknown> | null;
  past_experience: unknown[] | Record<string, unknown> | null;
  raw_data: Record<string, unknown> | null;
  extraction_error: string | null;
}

export interface TelanganaProjectList {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  columns: string[];
  items: TelanganaProject[];
}

export interface TelanganaOverview {
  total_projects: number;
  successfully_scraped_projects: number;
  projects_in_progress: number;
  failed_projects: number;
  pending_projects: number;
  by_district: Array<{ district: string; count: number }>;
  by_status: Array<{ status: string; count: number }>;
  registration_trends: Array<{ year: number; count: number }>;
  latest_jobs: TelanganaScrapeJob[];
  latest_activity: Array<{
    job_id: string;
    level: string;
    message: string;
    created_at: string;
  }>;
}

export interface TelanganaScrapeJob {
  job_id: string;
  district_filter: string | null;
  status: string;
  workers_count: number;
  headless: boolean;
  current_page: number;
  total_pages: number;
  projects_discovered: number;
  projects_extracted: number;
  projects_skipped: number;
  projects_failed: number;
  projects_pending: number;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  logs?: Array<{
    level: string;
    message: string;
    created_at: string;
  }>;
}

export interface TelanganaCaptchaChallenge {
  status: string;
  version: number;
  image: string | null;
}

export interface TelanganaCaptchaHealth {
  success_count: number;
  failure_count: number;
  retry_count: number;
  manual_required_count: number;
  website_accessibility_status: string;
  last_website_check_at: string | null;
  recent_events: Array<{
    id: number;
    job_id: string | null;
    status: string;
    error_message: string | null;
    created_at: string;
  }>;
}

export interface TelanganaQualityReport {
  total_projects: number;
  missing_project_name: number;
  missing_promoter_name: number;
  duplicate_registration_ids: number;
  invalid_registration_numbers: number;
  recent_checks: Array<{
    rera_id: string;
    issue_type: string;
    severity: string;
    details: string | null;
    checked_at: string;
  }>;
}

export interface TelanganaMapResponse {
  total_projects_with_coordinates: number;
  plotted_projects: number;
  projects: Array<{
    rera_id: string;
    project_name: string | null;
    district: string | null;
    registration_status: string | null;
    latitude: number;
    longitude: number;
  }>;
}
