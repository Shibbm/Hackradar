CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE TABLE domains (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    name VARCHAR(80) NOT NULL, 
    slug VARCHAR(80) NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (name)
);

CREATE UNIQUE INDEX ix_domains_slug ON domains (slug);

CREATE TABLE organizers (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    name VARCHAR(200) NOT NULL, 
    normalized_name VARCHAR(200) NOT NULL, 
    website VARCHAR(500), 
    contact_email VARCHAR(255), 
    description TEXT, 
    logo_url VARCHAR(500), 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_organizers_normalized_name ON organizers (normalized_name);

CREATE TABLE roles (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    name VARCHAR(32) NOT NULL, 
    description VARCHAR(255), 
    PRIMARY KEY (id), 
    UNIQUE (name)
);

CREATE TABLE sources (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    `key` VARCHAR(50) NOT NULL, 
    name VARCHAR(120) NOT NULL, 
    website VARCHAR(500), 
    ingestion_method VARCHAR(32) NOT NULL, 
    integration_module VARCHAR(100), 
    config JSON NOT NULL, 
    is_enabled BOOL NOT NULL, 
    notes TEXT, 
    last_checked_at DATETIME, 
    last_success_at DATETIME, 
    last_error TEXT, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (`key`)
);

CREATE TABLE hackathons (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    title VARCHAR(255) NOT NULL, 
    normalized_title VARCHAR(255) NOT NULL, 
    slug VARCHAR(280) NOT NULL, 
    description TEXT, 
    organizer_id INTEGER, 
    source_id INTEGER NOT NULL, 
    official_url VARCHAR(500), 
    official_url_normalized VARCHAR(500), 
    registration_url VARCHAR(500), 
    registration_url_normalized VARCHAR(500), 
    banner_url VARCHAR(500), 
    registration_start DATETIME, 
    registration_deadline DATETIME, 
    event_start DATETIME, 
    event_end DATETIME, 
    timezone VARCHAR(64) NOT NULL, 
    prize_pool NUMERIC(14, 2), 
    prize_currency VARCHAR(3), 
    prize_pool_usd NUMERIC(14, 2), 
    prize_details TEXT, 
    location VARCHAR(255), 
    city VARCHAR(120), 
    country VARCHAR(80), 
    participation_mode VARCHAR(32) NOT NULL, 
    team_min_size INTEGER, 
    team_max_size INTEGER, 
    eligibility TEXT, 
    problem_statements JSON, 
    schedule JSON, 
    registration_status VARCHAR(32) NOT NULL, 
    event_status VARCHAR(32) NOT NULL, 
    verification_status VARCHAR(32) NOT NULL, 
    needs_verification BOOL NOT NULL, 
    is_demo BOOL NOT NULL, 
    is_archived BOOL NOT NULL, 
    last_verified_at DATETIME, 
    last_synced_at DATETIME, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_prize_nonneg CHECK (prize_pool IS NULL OR prize_pool >= 0), 
    CONSTRAINT ck_team_range CHECK (team_max_size IS NULL OR team_min_size IS NULL OR team_max_size >= team_min_size), 
    CONSTRAINT ck_team_min_positive CHECK (team_min_size IS NULL OR team_min_size >= 1), 
    FOREIGN KEY(organizer_id) REFERENCES organizers (id) ON DELETE SET NULL, 
    FOREIGN KEY(source_id) REFERENCES sources (id) ON DELETE RESTRICT, 
    UNIQUE (slug)
);

CREATE INDEX ix_hackathons_city ON hackathons (city);

CREATE INDEX ix_hackathons_country_mode ON hackathons (country, participation_mode);

CREATE INDEX ix_hackathons_created ON hackathons (created_at);

CREATE INDEX ix_hackathons_event_start ON hackathons (event_start);

CREATE INDEX ix_hackathons_is_archived ON hackathons (is_archived);

CREATE INDEX ix_hackathons_is_demo ON hackathons (is_demo);

CREATE INDEX ix_hackathons_normalized_title ON hackathons (normalized_title);

CREATE INDEX ix_hackathons_official_url_normalized ON hackathons (official_url_normalized);

CREATE INDEX ix_hackathons_organizer_id ON hackathons (organizer_id);

CREATE INDEX ix_hackathons_prize_pool_usd ON hackathons (prize_pool_usd);

CREATE INDEX ix_hackathons_reg_deadline ON hackathons (registration_deadline);

CREATE INDEX ix_hackathons_registration_url_normalized ON hackathons (registration_url_normalized);

CREATE INDEX ix_hackathons_source_id ON hackathons (source_id);

CREATE INDEX ix_hackathons_status_combo ON hackathons (event_status, registration_status);

CREATE INDEX ix_hackathons_title ON hackathons (title);

CREATE INDEX ix_hackathons_verification_status ON hackathons (verification_status);

CREATE TABLE ingestion_logs (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    source_id INTEGER NOT NULL, 
    started_at DATETIME NOT NULL, 
    finished_at DATETIME, 
    status VARCHAR(16) NOT NULL, 
    fetched_count INTEGER NOT NULL, 
    created_count INTEGER NOT NULL, 
    updated_count INTEGER NOT NULL, 
    duplicate_count INTEGER NOT NULL, 
    flagged_count INTEGER NOT NULL, 
    error_count INTEGER NOT NULL, 
    errors JSON NOT NULL, 
    triggered_by VARCHAR(32) NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(source_id) REFERENCES sources (id) ON DELETE CASCADE
);

CREATE INDEX ix_ingestion_source_started ON ingestion_logs (source_id, started_at);

CREATE TABLE users (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    email VARCHAR(255) NOT NULL, 
    hashed_password VARCHAR(255) NOT NULL, 
    full_name VARCHAR(120) NOT NULL, 
    bio TEXT, 
    avatar_url VARCHAR(500), 
    role_id INTEGER NOT NULL, 
    is_active BOOL NOT NULL, 
    last_login_at DATETIME, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE RESTRICT
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE INDEX ix_users_role_id ON users (role_id);

CREATE TABLE admin_verification (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    kind VARCHAR(32) NOT NULL, 
    status VARCHAR(32) NOT NULL, 
    hackathon_id INTEGER NOT NULL, 
    candidate_hackathon_id INTEGER, 
    score NUMERIC(5, 4), 
    reason TEXT NOT NULL, 
    resolution VARCHAR(32), 
    resolved_by INTEGER, 
    resolved_at DATETIME, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(candidate_hackathon_id) REFERENCES hackathons (id) ON DELETE CASCADE, 
    FOREIGN KEY(hackathon_id) REFERENCES hackathons (id) ON DELETE CASCADE, 
    FOREIGN KEY(resolved_by) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_admin_verification_hackathon_id ON admin_verification (hackathon_id);

CREATE INDEX ix_admin_verification_status_kind ON admin_verification (status, kind);

CREATE TABLE applications (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    user_id INTEGER NOT NULL, 
    hackathon_id INTEGER NOT NULL, 
    status VARCHAR(32) NOT NULL, 
    team_name VARCHAR(120), 
    project_name VARCHAR(200), 
    project_url VARCHAR(500), 
    notes TEXT, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(hackathon_id) REFERENCES hackathons (id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT uq_application UNIQUE (user_id, hackathon_id)
);

CREATE INDEX ix_applications_hackathon_id ON applications (hackathon_id);

CREATE INDEX ix_applications_user_id ON applications (user_id);

CREATE TABLE bookmarks (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    user_id INTEGER NOT NULL, 
    hackathon_id INTEGER NOT NULL, 
    created_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(hackathon_id) REFERENCES hackathons (id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT uq_bookmark UNIQUE (user_id, hackathon_id)
);

CREATE INDEX ix_bookmarks_hackathon_id ON bookmarks (hackathon_id);

CREATE INDEX ix_bookmarks_user_id ON bookmarks (user_id);

CREATE TABLE event_change_history (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    hackathon_id INTEGER NOT NULL, 
    field_name VARCHAR(64) NOT NULL, 
    old_value TEXT, 
    new_value TEXT, 
    changed_by VARCHAR(64) NOT NULL, 
    changed_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(hackathon_id) REFERENCES hackathons (id) ON DELETE CASCADE
);

CREATE INDEX ix_event_change_history_hackathon_id ON event_change_history (hackathon_id);

CREATE TABLE event_projects (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    hackathon_id INTEGER NOT NULL, 
    name VARCHAR(200) NOT NULL, 
    summary TEXT, 
    github_url VARCHAR(500), 
    demo_url VARCHAR(500), 
    source_url VARCHAR(500), 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(hackathon_id) REFERENCES hackathons (id) ON DELETE CASCADE
);

CREATE INDEX ix_event_projects_hackathon_id ON event_projects (hackathon_id);

CREATE TABLE event_sources (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    hackathon_id INTEGER NOT NULL, 
    source_id INTEGER NOT NULL, 
    external_id VARCHAR(255) NOT NULL, 
    source_url VARCHAR(500) NOT NULL, 
    raw_hash VARCHAR(64), 
    collected_at DATETIME NOT NULL, 
    last_seen_at DATETIME NOT NULL, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(hackathon_id) REFERENCES hackathons (id) ON DELETE CASCADE, 
    FOREIGN KEY(source_id) REFERENCES sources (id) ON DELETE RESTRICT, 
    CONSTRAINT uq_event_source_external UNIQUE (source_id, external_id)
);

CREATE INDEX ix_event_sources_hackathon_id ON event_sources (hackathon_id);

CREATE TABLE hackathon_domains (
    hackathon_id INTEGER NOT NULL, 
    domain_id INTEGER NOT NULL, 
    PRIMARY KEY (hackathon_id, domain_id), 
    FOREIGN KEY(domain_id) REFERENCES domains (id) ON DELETE CASCADE, 
    FOREIGN KEY(hackathon_id) REFERENCES hackathons (id) ON DELETE CASCADE
);

CREATE INDEX ix_hackathon_domains_domain_id ON hackathon_domains (domain_id);

CREATE TABLE notifications (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    user_id INTEGER NOT NULL, 
    hackathon_id INTEGER, 
    kind VARCHAR(40) NOT NULL, 
    title VARCHAR(255) NOT NULL, 
    body TEXT, 
    channel VARCHAR(16) NOT NULL, 
    dedupe_key VARCHAR(120) NOT NULL, 
    is_read BOOL NOT NULL, 
    emailed_at DATETIME, 
    created_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(hackathon_id) REFERENCES hackathons (id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT uq_notification_dedupe UNIQUE (user_id, dedupe_key)
);

CREATE INDEX ix_notifications_user_read ON notifications (user_id, is_read);

CREATE TABLE organizer_submissions (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    submitted_by INTEGER NOT NULL, 
    payload JSON NOT NULL, 
    status VARCHAR(32) NOT NULL, 
    reviewed_by INTEGER, 
    reviewed_at DATETIME, 
    review_notes TEXT, 
    hackathon_id INTEGER, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(hackathon_id) REFERENCES hackathons (id) ON DELETE SET NULL, 
    FOREIGN KEY(reviewed_by) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(submitted_by) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_organizer_submissions_status ON organizer_submissions (status);

CREATE INDEX ix_organizer_submissions_submitted_by ON organizer_submissions (submitted_by);

CREATE TABLE user_preferences (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    user_id INTEGER NOT NULL, 
    skills JSON NOT NULL, 
    preferred_domains JSON NOT NULL, 
    preferred_locations JSON NOT NULL, 
    preferred_modes JSON NOT NULL, 
    notify_new_in_domains BOOL NOT NULL, 
    notify_deadlines BOOL NOT NULL, 
    notify_saved_updates BOOL NOT NULL, 
    email_notifications BOOL NOT NULL, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (user_id)
);

CREATE TABLE event_winners (
    id INTEGER NOT NULL AUTO_INCREMENT, 
    hackathon_id INTEGER NOT NULL, 
    project_id INTEGER, 
    position VARCHAR(80) NOT NULL, 
    team_name VARCHAR(200) NOT NULL, 
    prize_amount NUMERIC(14, 2), 
    prize_currency VARCHAR(3), 
    source_url VARCHAR(500) NOT NULL, 
    is_verified BOOL NOT NULL, 
    verified_at DATETIME, 
    created_at DATETIME NOT NULL, 
    updated_at DATETIME NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(hackathon_id) REFERENCES hackathons (id) ON DELETE CASCADE, 
    FOREIGN KEY(project_id) REFERENCES event_projects (id) ON DELETE SET NULL
);

CREATE INDEX ix_event_winners_hackathon_id ON event_winners (hackathon_id);

CREATE FULLTEXT INDEX ft_hackathons_title_desc ON hackathons (title, description);

INSERT INTO alembic_version (version_num) VALUES ('0001');

