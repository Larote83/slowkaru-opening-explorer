export type AppearanceType =
  | 'played'
  | 'reviewed_own'
  | 'third_party_example'
  | 'hypothetical'
  | 'aborted';

export type MatchStatus =
  | 'verified'
  | 'high_confidence_unverified_ts'
  | 'probable'
  | 'pending_review'
  | 'not_found'
  | 'conflict';

export type TimestampStatus =
  | 'verified_exact'
  | 'estimated_cv'
  | 'estimated_asr'
  | 'unverified';

export type OpeningRole = 'hikaru_plays' | 'hikaru_faces' | 'mutual' | 'neutral' | null;

export interface EvidenceItem {
  type: string;
  detail: string;
}

export interface Episode {
  video_id: string;
  episode_number: number | null;
  episode_label: string | null;
  in_official_playlist: number;
  title: string;
  url: string;
  published_at: string | null;
  duration_sec: number | null;
  thumbnail_url: string | null;
  has_subtitles: number;
  processing_status: string;
  verification_status: string;
  detected_games_count: number | null;
  notes: string | null;
}

export interface Appearance {
  appearance_id: number;
  video_id: string;
  episode_number: number | null;
  episode_label: string;
  episode_title: string;
  episode_published_at: string | null;
  appearance_order: number;
  appearance_type: AppearanceType;
  introduction_start_sec: number | null;
  game_start_sec: number | null;
  first_move_sec: number | null;
  game_end_sec: number | null;
  analysis_start_sec: number | null;
  analysis_end_sec: number | null;
  video_duration_sec: number | null;
  youtube_game_url: string | null;
  youtube_intro_url: string | null;
  youtube_analysis_url: string | null;
  match_status: MatchStatus;
  timestamp_status: TimestampStatus;
  game_uid: string | null;
  chesscom_url: string | null;
  played_at: string | null;
  time_class: string | null;
  time_control: string | null;
  hikaru_color: 'white' | 'black' | 'unknown';
  hikaru_elo: number | null;
  opponent_username: string | null;
  opponent_elo: number | null;
  result: string | null;
  hikaru_outcome: 'win' | 'loss' | 'draw' | 'unknown' | null;
  termination: string | null;
  eco: string | null;
  opening_epd: string | null;
  opening_depth_ply: number | null;
  opening_role: OpeningRole;
  family_en: string | null;
  family_es: string | null;
  opening_en: string | null;
  opening_es: string | null;
  variant_en: string | null;
  variant_es: string | null;
  subvariant_en: string | null;
  subvariant_es: string | null;
  full_name_en: string | null;
  full_name_es: string | null;
  ply_count: number | null;
  moves_san: string | null;
  moves_uci: string | null;
  notes: string | null;
  evidences: EvidenceItem[];
}

export interface FamilyCatalogItem {
  family_en: string;
  family_es: string;
  count: number;
  ecos: string[];
  variants: { variant_en: string; variant_es: string }[];
}

export interface CoverageSummary {
  episodes_total: number;
  episodes_audited: number;
  episodes_verified: number;
  appearances_total: number;
  appearances_played: number;
  appearances_played_matched: number;
  appearances_third_party: number;
  appearances_hypothetical: number;
  appearances_aborted: number;
  appearances_by_match_status: Record<string, number>;
  appearances_by_timestamp_status: Record<string, number>;
  games_total_chesscom: number;
  games_unique_matched_in_videos: number;
  games_unused_excluded_from_catalog: number;
  epd_positions_indexed: number;
  open_issues_count: number;
  open_issues_by_category: Record<string, number>;
}

export interface CatalogStats {
  top_hikaru_white_openings: { family_en: string; family_es: string; count: number }[];
  top_hikaru_black_defenses: { family_en: string; family_es: string; count: number }[];
  top_opponent_openings_faced: { family_en: string; family_es: string; count: number }[];
  elo_distribution: { bucket: string; count: number }[];
  evolution_by_band: { band: string; top_families: { family_es: string; count: number }[] }[];
  families_catalog: FamilyCatalogItem[];
}

export interface CatalogData {
  generated_at: string;
  coverage: CoverageSummary;
  stats: CatalogStats;
  episodes: Episode[];
  appearances: Appearance[];
}

export interface EpdIndexEntry {
  a: number[];
  m: Record<string, { u: string; n: number }>;
}

export type EpdIndex = Record<string, EpdIndexEntry>;

export interface RepertoireItem {
  id: string;
  label: string;
  family_en: string;
  family_es: string;
  hikaru_color: 'white' | 'black';
  min_opp_elo: number | null;
  max_opp_elo: number | null;
  notes?: string;
}
