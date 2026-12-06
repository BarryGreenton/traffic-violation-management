CREATE TABLE IF NOT EXISTS departments (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL UNIQUE,
    region VARCHAR(100) NOT NULL,
    parent_id BIGINT NULL,
    FOREIGN KEY (parent_id) REFERENCES departments(id)
);

CREATE TABLE IF NOT EXISTS accounts (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(200) NOT NULL,
    role ENUM('owner','officer','admin') NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    permissions JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_accounts_role_active (role, active, created_at)
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash CHAR(64) PRIMARY KEY,
    account_id BIGINT NOT NULL,
    expires_at DATETIME NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE,
    INDEX idx_sessions_account (account_id)
);

CREATE TABLE IF NOT EXISTS owners (
    account_id BIGINT PRIMARY KEY,
    full_name VARCHAR(80) NOT NULL,
    identity_no VARCHAR(32) NOT NULL UNIQUE,
    phone VARCHAR(30),
    email VARCHAR(160),
    license_no VARCHAR(40) UNIQUE,
    license_class VARCHAR(30),
    license_valid_until DATE,
    points_opening INT NOT NULL DEFAULT 0 CHECK (points_opening >= 0),
    cycle_start DATE,
    address VARCHAR(250),
    notify_sms BOOLEAN NOT NULL DEFAULT FALSE,
    notify_app BOOLEAN NOT NULL DEFAULT TRUE,
    notify_email BOOLEAN NOT NULL DEFAULT FALSE,
    FOREIGN KEY (account_id) REFERENCES accounts(id)
);

CREATE TABLE IF NOT EXISTS officers (
    account_id BIGINT PRIMARY KEY,
    badge_no VARCHAR(40) NOT NULL UNIQUE,
    full_name VARCHAR(80) NOT NULL,
    gender VARCHAR(12),
    department_id BIGINT NOT NULL,
    rank_code ENUM('officer','assistant','squad_lead','brigade_lead') NOT NULL,
    phone VARCHAR(30),
    enforcement_no VARCHAR(40) NOT NULL UNIQUE,
    jurisdiction VARCHAR(250),
    FOREIGN KEY (account_id) REFERENCES accounts(id),
    FOREIGN KEY (department_id) REFERENCES departments(id)
);

CREATE TABLE IF NOT EXISTS vehicles (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    plate_no VARCHAR(20) NOT NULL,
    plate_color VARCHAR(20) NOT NULL,
    vehicle_type VARCHAR(30) NOT NULL,
    vin VARCHAR(17) NOT NULL UNIQUE,
    engine_no VARCHAR(40),
    model VARCHAR(80),
    color VARCHAR(25),
    registered_on DATE,
    usage_type VARCHAR(30) NOT NULL,
    registered_owner_name VARCHAR(80) NOT NULL,
    registered_owner_identity VARCHAR(32) NOT NULL,
    UNIQUE KEY uq_vehicle_plate (plate_no, plate_color)
);

CREATE TABLE IF NOT EXISTS vehicle_bindings (
    owner_id BIGINT NOT NULL,
    vehicle_id BIGINT NOT NULL,
    bound_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (owner_id, vehicle_id),
    FOREIGN KEY (owner_id) REFERENCES owners(account_id),
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(id),
    INDEX idx_bind_vehicle (vehicle_id)
);

CREATE TABLE IF NOT EXISTS laws (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    law_no VARCHAR(80) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    issuer VARCHAR(150) NOT NULL,
    effective_on DATE NOT NULL,
    kind VARCHAR(40) NOT NULL,
    scope_text VARCHAR(250) NOT NULL
);

CREATE TABLE IF NOT EXISTS law_articles (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    law_id BIGINT NOT NULL,
    article_no VARCHAR(40) NOT NULL,
    content TEXT NOT NULL,
    fine_rule VARCHAR(250),
    points_rule VARCHAR(250),
    interpretation TEXT,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE KEY uq_article (law_id, article_no),
    FOREIGN KEY (law_id) REFERENCES laws(id)
);

CREATE TABLE IF NOT EXISTS violation_types (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    code VARCHAR(30) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    category ENUM('motor','non_motor','pedestrian') NOT NULL,
    fine_min DECIMAL(10,2) NOT NULL CHECK (fine_min >= 0),
    fine_max DECIMAL(10,2) NOT NULL,
    points SMALLINT NOT NULL CHECK (points BETWEEN 0 AND 12),
    procedure_kind ENUM('simple','general') NOT NULL,
    article_id BIGINT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    CHECK (fine_max >= fine_min),
    FOREIGN KEY (article_id) REFERENCES law_articles(id)
);

CREATE TABLE IF NOT EXISTS devices (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    device_no VARCHAR(50) NOT NULL UNIQUE,
    kind VARCHAR(40) NOT NULL,
    road VARCHAR(150) NOT NULL,
    road_position VARCHAR(100),
    longitude DECIMAL(10,7),
    latitude DECIMAL(9,7),
    region VARCHAR(100) NOT NULL,
    status ENUM('normal','fault','maintenance','disabled') NOT NULL,
    calibrated_on DATE,
    next_calibration DATE,
    INDEX idx_devices_region (region, status)
);

CREATE TABLE IF NOT EXISTS calibrations (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    device_id BIGINT NOT NULL,
    calibrated_on DATE NOT NULL,
    next_calibration DATE,
    result VARCHAR(200) NOT NULL,
    FOREIGN KEY (device_id) REFERENCES devices(id),
    INDEX idx_calibration_device (device_id, calibrated_on)
);

CREATE TABLE IF NOT EXISTS signal_logs (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    road VARCHAR(150) NOT NULL,
    road_position VARCHAR(100),
    recorded_at DATETIME NOT NULL,
    state_text VARCHAR(200) NOT NULL,
    INDEX idx_signal_road (road, recorded_at)
);

CREATE TABLE IF NOT EXISTS uploads (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    uploader_id BIGINT NOT NULL,
    original_name VARCHAR(180) NOT NULL,
    storage_key CHAR(32) NOT NULL UNIQUE,
    mime VARCHAR(80) NOT NULL,
    byte_size BIGINT NOT NULL,
    digest CHAR(64) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (uploader_id) REFERENCES accounts(id)
);

CREATE TABLE IF NOT EXISTS violation_intakes (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    officer_id BIGINT NOT NULL,
    vehicle_id BIGINT NULL,
    type_id BIGINT NOT NULL,
    device_id BIGINT,
    source ENUM('monitor','field') NOT NULL,
    occurred_at DATETIME NOT NULL,
    road VARCHAR(150) NOT NULL,
    road_position VARCHAR(100),
    region VARCHAR(100) NOT NULL,
    longitude DECIMAL(10,7),
    latitude DECIMAL(9,7),
    subject_name VARCHAR(80),
    subject_identity VARCHAR(32),
    description TEXT NOT NULL,
    fine DECIMAL(10,2) NOT NULL CHECK (fine >= 0),
    points SMALLINT NOT NULL CHECK (points BETWEEN 0 AND 12),
    recorder_no VARCHAR(60),
    status ENUM('submitted','returned','approved','precheck_failed') NOT NULL,
    precheck_note TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (officer_id) REFERENCES officers(account_id),
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(id),
    FOREIGN KEY (type_id) REFERENCES violation_types(id),
    FOREIGN KEY (device_id) REFERENCES devices(id),
    INDEX idx_intake_queue (status, created_at),
    INDEX idx_intake_officer (officer_id, created_at)
);

CREATE TABLE IF NOT EXISTS intake_evidence (
    intake_id BIGINT NOT NULL,
    upload_id BIGINT NOT NULL,
    PRIMARY KEY (intake_id, upload_id),
    FOREIGN KEY (intake_id) REFERENCES violation_intakes(id),
    FOREIGN KEY (upload_id) REFERENCES uploads(id)
);

CREATE TABLE IF NOT EXISTS intake_reviews (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    intake_id BIGINT NOT NULL,
    reviewer_id BIGINT NOT NULL,
    stage ENUM('supervisor','admin') NOT NULL,
    outcome ENUM('approve','return') NOT NULL,
    notes TEXT NOT NULL,
    reviewed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (intake_id) REFERENCES violation_intakes(id),
    FOREIGN KEY (reviewer_id) REFERENCES accounts(id),
    INDEX idx_intake_review (intake_id, id)
);

CREATE TABLE IF NOT EXISTS violations (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    violation_no VARCHAR(45) NOT NULL UNIQUE,
    intake_id BIGINT NOT NULL UNIQUE,
    vehicle_id BIGINT NULL,
    liable_owner_id BIGINT NULL,
    type_id BIGINT NOT NULL,
    occurred_at DATETIME NOT NULL,
    due_on DATE NOT NULL,
    type_name VARCHAR(100) NOT NULL,
    law_snapshot TEXT NOT NULL,
    procedure_kind ENUM('simple','general') NOT NULL,
    original_fine DECIMAL(10,2) NOT NULL,
    original_points SMALLINT NOT NULL,
    fine DECIMAL(10,2) NOT NULL,
    points SMALLINT NOT NULL,
    status ENUM('unprocessed','processed','revoked') NOT NULL DEFAULT 'unprocessed',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (intake_id) REFERENCES violation_intakes(id),
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(id),
    FOREIGN KEY (liable_owner_id) REFERENCES owners(account_id),
    FOREIGN KEY (type_id) REFERENCES violation_types(id),
    INDEX idx_viol_vehicle_time (vehicle_id, occurred_at),
    INDEX idx_viol_owner_time (liable_owner_id, occurred_at),
    INDEX idx_viol_time (occurred_at, type_id),
    INDEX idx_viol_due (status, due_on)
);

CREATE TABLE IF NOT EXISTS decisions (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    decision_no VARCHAR(45) NOT NULL UNIQUE,
    violation_id BIGINT NOT NULL UNIQUE,
    operator_id BIGINT NOT NULL,
    channel ENUM('online','field','window') NOT NULL,
    signature VARCHAR(150) NOT NULL,
    fine_snapshot DECIMAL(10,2) NOT NULL,
    points_snapshot SMALLINT NOT NULL,
    decided_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (violation_id) REFERENCES violations(id),
    FOREIGN KEY (operator_id) REFERENCES accounts(id)
);

CREATE TABLE IF NOT EXISTS payments (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    order_no VARCHAR(45) NOT NULL UNIQUE,
    decision_id BIGINT NOT NULL,
    payer_id BIGINT NOT NULL,
    method ENUM('bank_card','alipay','wechat','unionpay') NOT NULL,
    fine DECIMAL(10,2) NOT NULL,
    late_fee DECIMAL(10,2) NOT NULL,
    amount DECIMAL(10,2) NOT NULL,
    status ENUM('pending','paid','failed') NOT NULL DEFAULT 'pending',
    provider_ref VARCHAR(100) UNIQUE,
    receipt_no VARCHAR(100) UNIQUE,
    paid_at DATETIME,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (decision_id) REFERENCES decisions(id),
    FOREIGN KEY (payer_id) REFERENCES accounts(id),
    INDEX idx_payment_decision (decision_id, status),
    INDEX idx_payment_finance (status, paid_at)
);

CREATE TABLE IF NOT EXISTS appeals (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    appeal_no VARCHAR(45) NOT NULL UNIQUE,
    violation_id BIGINT NOT NULL,
    owner_id BIGINT NOT NULL,
    kind VARCHAR(50) NOT NULL,
    reason TEXT NOT NULL,
    status ENUM('pending','reviewing','supplement','accepted','rejected','partial') NOT NULL,
    assigned_to BIGINT NULL,
    adjusted_fine DECIMAL(10,2),
    adjusted_points SMALLINT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (violation_id) REFERENCES violations(id),
    FOREIGN KEY (owner_id) REFERENCES owners(account_id),
    FOREIGN KEY (assigned_to) REFERENCES officers(account_id),
    INDEX idx_appeal_violation (violation_id, id),
    INDEX idx_appeal_queue (status, created_at)
);

CREATE TABLE IF NOT EXISTS appeal_actions (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    appeal_id BIGINT NOT NULL,
    actor_id BIGINT NOT NULL,
    action_code VARCHAR(25) NOT NULL,
    notes TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (appeal_id) REFERENCES appeals(id),
    FOREIGN KEY (actor_id) REFERENCES accounts(id),
    INDEX idx_appeal_actions (appeal_id, id),
    INDEX idx_appeal_reviewer (actor_id, created_at)
);

CREATE TABLE IF NOT EXISTS appeal_evidence (
    appeal_id BIGINT NOT NULL,
    upload_id BIGINT NOT NULL,
    PRIMARY KEY (appeal_id, upload_id),
    FOREIGN KEY (appeal_id) REFERENCES appeals(id),
    FOREIGN KEY (upload_id) REFERENCES uploads(id)
);

CREATE TABLE IF NOT EXISTS refunds (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    refund_no VARCHAR(45) NOT NULL UNIQUE,
    payment_id BIGINT NOT NULL,
    appeal_id BIGINT NOT NULL,
    amount DECIMAL(10,2) NOT NULL CHECK (amount > 0),
    status ENUM('pending','refunded','failed') NOT NULL DEFAULT 'pending',
    provider_ref VARCHAR(100),
    completed_at DATETIME,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_appeal_refund (payment_id, appeal_id),
    FOREIGN KEY (payment_id) REFERENCES payments(id),
    FOREIGN KEY (appeal_id) REFERENCES appeals(id)
);

CREATE TABLE IF NOT EXISTS point_entries (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    owner_id BIGINT NOT NULL,
    violation_id BIGINT NOT NULL,
    delta SMALLINT NOT NULL,
    reason VARCHAR(60) NOT NULL,
    event_key VARCHAR(80) NOT NULL UNIQUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (owner_id) REFERENCES owners(account_id),
    FOREIGN KEY (violation_id) REFERENCES violations(id),
    INDEX idx_points_cycle (owner_id, created_at)
);

CREATE TABLE IF NOT EXISTS field_actions (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    intake_id BIGINT NOT NULL,
    officer_id BIGINT NOT NULL,
    kind ENUM('detain_license','detain_registration','tow') NOT NULL,
    reason VARCHAR(250),
    happened_at DATETIME NOT NULL,
    expected_return_at DATETIME,
    moved_to VARCHAR(150),
    parking_lot VARCHAR(150),
    notice_channel VARCHAR(30),
    recorder_no VARCHAR(60) NOT NULL,
    FOREIGN KEY (intake_id) REFERENCES violation_intakes(id),
    FOREIGN KEY (officer_id) REFERENCES officers(account_id),
    INDEX idx_field_intake (intake_id)
);

CREATE TABLE IF NOT EXISTS courses (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    course_code VARCHAR(40) NOT NULL UNIQUE,
    title VARCHAR(150) NOT NULL,
    kind ENUM('full_points','review','voluntary') NOT NULL
);

CREATE TABLE IF NOT EXISTS study_records (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    owner_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    studied_on DATE NOT NULL,
    minutes INT NOT NULL CHECK (minutes >= 0),
    exam_score SMALLINT CHECK (exam_score BETWEEN 0 AND 100),
    completed BOOLEAN NOT NULL DEFAULT FALSE,
    external_key VARCHAR(80) NOT NULL UNIQUE,
    FOREIGN KEY (owner_id) REFERENCES owners(account_id),
    FOREIGN KEY (course_id) REFERENCES courses(id),
    INDEX idx_study_owner_date (owner_id, studied_on)
);

CREATE TABLE IF NOT EXISTS announcements (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    announcement_no VARCHAR(45) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    kind VARCHAR(50) NOT NULL,
    region VARCHAR(100),
    vehicle_type VARCHAR(30),
    body TEXT NOT NULL,
    publish_at DATETIME NOT NULL,
    visible_from DATETIME NOT NULL,
    expires_at DATETIME NOT NULL,
    pinned BOOLEAN NOT NULL DEFAULT FALSE,
    author_id BIGINT NOT NULL,
    CHECK (expires_at > visible_from),
    FOREIGN KEY (author_id) REFERENCES accounts(id),
    INDEX idx_announcement_window (publish_at, visible_from, expires_at)
);

CREATE TABLE IF NOT EXISTS notifications (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    recipient_id BIGINT NOT NULL,
    title VARCHAR(180) NOT NULL,
    body TEXT NOT NULL,
    source_key VARCHAR(140) NOT NULL,
    channel ENUM('inbox','sms','email','app') NOT NULL DEFAULT 'inbox',
    status ENUM('queued','sent','failed') NOT NULL DEFAULT 'queued',
    read_at DATETIME,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_notification (recipient_id, source_key, channel),
    FOREIGN KEY (recipient_id) REFERENCES accounts(id)
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    account_id BIGINT,
    action_code VARCHAR(80) NOT NULL,
    target VARCHAR(160),
    result VARCHAR(25) NOT NULL,
    details JSON,
    occurred_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (account_id) REFERENCES accounts(id),
    INDEX idx_audit_action_time (action_code, occurred_at)
);

CREATE TABLE IF NOT EXISTS integration_events (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    event_key VARCHAR(140) NOT NULL UNIQUE,
    provider VARCHAR(35) NOT NULL,
    operation VARCHAR(50) NOT NULL,
    payload JSON NOT NULL,
    response_body JSON,
    status ENUM('pending','done','failed') NOT NULL DEFAULT 'pending',
    attempts INT NOT NULL DEFAULT 0,
    last_error VARCHAR(250),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_integration_pending (status, id)
);

CREATE TABLE IF NOT EXISTS import_items (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    batch_no VARCHAR(45) NOT NULL,
    submitted_by BIGINT NOT NULL,
    officer_id BIGINT NOT NULL,
    intake_id BIGINT NULL,
    payload JSON NOT NULL,
    status ENUM('queued','exception','accepted') NOT NULL,
    note TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (submitted_by) REFERENCES accounts(id),
    FOREIGN KEY (officer_id) REFERENCES officers(account_id),
    FOREIGN KEY (intake_id) REFERENCES violation_intakes(id),
    INDEX idx_import_queue (status, id)
);

CREATE TABLE IF NOT EXISTS field_citations (
    intake_id BIGINT PRIMARY KEY,
    citation_no VARCHAR(45) NOT NULL UNIQUE,
    signature VARCHAR(150) NOT NULL,
    issued_by BIGINT NOT NULL,
    issued_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (intake_id) REFERENCES violation_intakes(id),
    FOREIGN KEY (issued_by) REFERENCES officers(account_id)
);
