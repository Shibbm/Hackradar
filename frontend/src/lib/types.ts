export type RegistrationStatus = "not_open" | "open" | "closing_soon" | "closed" | "unknown";
export type EventStatus = "upcoming" | "ongoing" | "completed" | "unknown";
export type VerificationStatus = "unverified" | "pending_review" | "verified" | "rejected" | "expired";
export type Mode = "online" | "offline" | "hybrid" | "unknown";
export type ApplicationStatus =
  | "interested" | "team_formed" | "registered" | "working_on_project"
  | "submitted" | "shortlisted" | "winner" | "not_selected";

export interface Domain { id: number; name: string; slug: string }
export interface Organizer { id: number; name: string; website?: string | null; description?: string | null }
export interface SourceBrief { id: number; key: string; name: string; website: string | null; ingestion_method: string }

export interface Hackathon {
  id: number; title: string; slug: string;
  organizer: Organizer | null; source: SourceBrief;
  banner_url: string | null; registration_url: string | null; official_url: string | null;
  registration_start: string | null; registration_deadline: string | null;
  event_start: string | null; event_end: string | null; timezone: string;
  prize_pool: string | null; prize_currency: string | null;
  location: string | null; city: string | null; country: string | null;
  participation_mode: Mode; domains: Domain[];
  registration_status: RegistrationStatus; event_status: EventStatus;
  verification_status: VerificationStatus; is_demo: boolean; created_at: string;
}

export interface Winner {
  id: number; position: string; team_name: string; prize_amount: string | null; prize_currency: string | null;
  source_url: string; verified_at: string | null;
  project: { id: number; name: string; summary: string | null; github_url: string | null; demo_url: string | null } | null;
}

export interface HackathonDetail extends Hackathon {
  description: string | null; prize_details: string | null;
  team_min_size: number | null; team_max_size: number | null; eligibility: string | null;
  problem_statements: string[] | null; schedule: { label: string; at: string }[] | null;
  needs_verification: boolean; is_archived: boolean;
  last_verified_at: string | null; last_synced_at: string | null; updated_at: string;
  event_sources: { source: SourceBrief; source_url: string; collected_at: string; last_seen_at: string }[];
  verified_winners: Winner[];
}

export interface Page<T> { items: T[]; total: number; page: number; page_size: number; pages: number }

export interface Stats {
  total: number; upcoming: number; ongoing: number; completed: number;
  registration_open: number; closing_soon: number; countries: number; organizers: number; demo_only: boolean;
}

export interface User {
  id: number; email: string; full_name: string; bio: string | null; avatar_url: string | null;
  role_name: "user" | "organizer" | "admin"; is_active: boolean; created_at: string;
}

export interface Preferences {
  skills: string[]; preferred_domains: string[]; preferred_locations: string[]; preferred_modes: Mode[];
  notify_new_in_domains: boolean; notify_deadlines: boolean; notify_saved_updates: boolean; email_notifications: boolean;
}

export interface Application {
  id: number; status: ApplicationStatus; team_name: string | null; project_name: string | null;
  project_url: string | null; notes: string | null; created_at: string; updated_at: string; hackathon: Hackathon;
}

export interface Notification {
  id: number; kind: string; title: string; body: string | null; hackathon_id: number | null; is_read: boolean; created_at: string;
}

export interface Source {
  id: number; key: string; name: string; website: string | null; ingestion_method: string; is_enabled: boolean;
  notes: string | null; config: Record<string, unknown>; last_checked_at: string | null; last_success_at: string | null;
  last_error: string | null;
}

export interface IngestionLog {
  id: number; source_id: number; started_at: string; finished_at: string | null; status: string;
  fetched_count: number; created_count: number; updated_count: number; duplicate_count: number;
  flagged_count: number; error_count: number; errors: string[]; triggered_by: string;
}

export interface VerificationItem {
  id: number; kind: string; status: string; score: number | null; reason: string; resolution: string | null;
  created_at: string; hackathon: Hackathon; candidate: Hackathon | null;
}

export interface Submission {
  id: number; submitted_by: number; payload: Record<string, unknown>; status: string; review_notes: string | null;
  reviewed_at: string | null; hackathon_id: number | null; created_at: string;
}
