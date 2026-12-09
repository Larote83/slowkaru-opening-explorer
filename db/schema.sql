PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS episodes (
    video_id TEXT PRIMARY KEY,
    episode_number INTEGER,
    episode_label TEXT,
    in_official_playlist INTEGER NOT NULL DEFAULT 0,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    published_at TEXT,
    duration_sec INTEGER,
    description TEXT,
    chapters_json TEXT,
    thumbnail_url TEXT,
    has_subtitles INTEGER NOT NULL DEFAULT 0,
    subtitle_path TEXT,
    raw_info_path TEXT,
    processing_status TEXT NOT NULL DEFAULT 'discovered'
        CHECK (processing_status IN ('discovered', 'metadata_fetched', 'segmented', 'matched', 'audited', 'error')),
    verification_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (verification_status IN ('verified', 'partial', 'pending_review', 'conflict')),
    detected_games_count INTEGER DEFAULT 0,
    notes TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS openings (
    epd TEXT PRIMARY KEY,
    eco TEXT NOT NULL,
    family_en TEXT NOT NULL,
    family_es TEXT,
    opening_en TEXT NOT NULL,
    opening_es TEXT,
    variant_en TEXT,
    variant_es TEXT,
    subvariant_en TEXT,
    subvariant_es TEXT,
    full_name_en TEXT NOT NULL,
    full_name_es TEXT,
    defining_pgn TEXT NOT NULL,
    ply_depth INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS games (
    game_uid TEXT PRIMARY KEY,
    source TEXT NOT NULL CHECK (source IN ('chesscom', 'lichess_study', 'manual_reconstructed')),
    source_account TEXT,
    source_url TEXT,
    played_at TEXT,
    time_class TEXT,
    time_control TEXT,
    white_username TEXT,
    black_username TEXT,
    white_elo INTEGER,
    black_elo INTEGER,
    hikaru_color TEXT CHECK (hikaru_color IN ('white', 'black', 'none')),
    hikaru_elo INTEGER,
    opponent_username TEXT,
    opponent_elo INTEGER,
    result TEXT,
    hikaru_outcome TEXT CHECK (hikaru_outcome IN ('win', 'loss', 'draw', 'unknown')),
    termination TEXT,
    eco_source TEXT,
    opening_epd TEXT REFERENCES openings(epd),
    opening_depth_ply INTEGER,
    opening_role TEXT CHECK (opening_role IN ('hikaru_plays', 'hikaru_faces', 'mutual', 'neutral')),
    moves_san TEXT NOT NULL,
    moves_uci TEXT NOT NULL,
    ply_count INTEGER NOT NULL,
    clocks_json TEXT,
    pgn_raw TEXT NOT NULL,
    raw_source_path TEXT,
    moves_hash TEXT UNIQUE
);

CREATE TABLE IF NOT EXISTS video_appearances (
    appearance_id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id TEXT NOT NULL REFERENCES episodes(video_id) ON DELETE CASCADE,
    game_uid TEXT REFERENCES games(game_uid),
    appearance_order INTEGER NOT NULL,
    appearance_type TEXT NOT NULL DEFAULT 'played'
        CHECK (appearance_type IN ('played', 'reviewed_own', 'third_party_example', 'hypothetical', 'aborted')),
    introduction_start_sec INTEGER,
    game_start_sec INTEGER,
    first_move_sec INTEGER,
    game_end_sec INTEGER,
    analysis_start_sec INTEGER,
    analysis_end_sec INTEGER,
    match_status TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (match_status IN (
            'verified',
            'high_confidence_unverified_ts',
            'probable',
            'pending_review',
            'not_found',
            'conflict'
        )),
    timestamp_status TEXT NOT NULL DEFAULT 'unverified'
        CHECK (timestamp_status IN ('verified_exact', 'estimated_cv', 'estimated_asr', 'unverified')),
    observed_color TEXT CHECK (observed_color IN ('white', 'black', 'unknown')),
    observed_elo_hint INTEGER,
    observed_opening_hint TEXT,
    observed_moves_prefix TEXT,
    notes TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (video_id, appearance_order)
);

CREATE TABLE IF NOT EXISTS positions (
    epd TEXT PRIMARY KEY,
    side_to_move TEXT NOT NULL CHECK (side_to_move IN ('w', 'b'))
);

CREATE TABLE IF NOT EXISTS game_positions (
    game_uid TEXT NOT NULL REFERENCES games(game_uid) ON DELETE CASCADE,
    ply INTEGER NOT NULL,
    epd TEXT NOT NULL REFERENCES positions(epd),
    next_move_san TEXT,
    next_move_uci TEXT,
    PRIMARY KEY (game_uid, ply)
);
CREATE INDEX IF NOT EXISTS idx_game_positions_epd ON game_positions(epd);
CREATE INDEX IF NOT EXISTS idx_appearances_video ON video_appearances(video_id);
CREATE INDEX IF NOT EXISTS idx_appearances_game ON video_appearances(game_uid);

CREATE TABLE IF NOT EXISTS verification_evidence (
    evidence_id INTEGER PRIMARY KEY AUTOINCREMENT,
    appearance_id INTEGER NOT NULL REFERENCES video_appearances(appearance_id) ON DELETE CASCADE,
    evidence_type TEXT NOT NULL
        CHECK (evidence_type IN (
            'cv_fen_match',
            'move_sequence_match',
            'asr_moves_match',
            'lichess_study_crossref',
            'chapter_marker',
            'elo_and_color_match',
            'manual_human_check'
        )),
    detail TEXT NOT NULL,
    artifact_ref TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS processing_jobs (
    job_id INTEGER PRIMARY KEY AUTOINCREMENT,
    stage TEXT NOT NULL,
    target TEXT,
    status TEXT NOT NULL CHECK (status IN ('running', 'ok', 'failed')),
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    finished_at TEXT,
    message TEXT
);

CREATE TABLE IF NOT EXISTS issues (
    issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id TEXT REFERENCES episodes(video_id),
    appearance_id INTEGER REFERENCES video_appearances(appearance_id),
    severity TEXT NOT NULL CHECK (severity IN ('blocker', 'warning', 'info')),
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    resolved INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
