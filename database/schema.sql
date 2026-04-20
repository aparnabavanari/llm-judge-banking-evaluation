-- Banking Complaint Evaluation System - Database Schema
-- Phase 1: Complete database structure with all tables
-- Optimized for SQLite with WAL mode and concurrent operations

-- =============================================================================
-- COMPLAINTS TABLE
-- Stores original complaint data for evaluation
-- =============================================================================
CREATE TABLE IF NOT EXISTS complaints (
    complaint_id TEXT PRIMARY KEY,
    source TEXT NOT NULL CHECK(source IN ('SCRIBE', 'TRACE', 'OTHER')),
    original_text TEXT NOT NULL,
    summary_text TEXT NOT NULL,
    submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata TEXT,  -- JSON field for additional data
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_complaints_source ON complaints(source);
CREATE INDEX idx_complaints_submitted ON complaints(submitted_at);

-- =============================================================================
-- EVALUATION RESULTS TABLE
-- Stores scores and reasoning from agent evaluations
-- =============================================================================
CREATE TABLE IF NOT EXISTS evaluation_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT NOT NULL,
    batch_id TEXT,
    
    -- Agent Scores (0.0 to 1.0)
    accuracy_score REAL CHECK(accuracy_score >= 0 AND accuracy_score <= 1),
    completeness_score REAL CHECK(completeness_score >= 0 AND completeness_score <= 1),
    clarity_score REAL CHECK(clarity_score >= 0 AND clarity_score <= 1),
    risk_score REAL CHECK(risk_score >= 0 AND risk_score <= 1),
    overall_score REAL CHECK(overall_score >= 0 AND overall_score <= 1),
    
    -- Agent Reasoning (JSON)
    agent_reasoning TEXT,  -- JSON with per-agent explanations
    confidence_scores TEXT,  -- JSON with confidence per metric
    
    -- Metadata
    evaluation_profile_id INTEGER,
    prompt_version TEXT,
    model_used TEXT,
    processing_time_seconds REAL,
    token_usage INTEGER,
    
    -- HITL Tracking
    hitl_required BOOLEAN DEFAULT 0,
    hitl_status TEXT DEFAULT 'not_required' CHECK(
        hitl_status IN ('not_required', 'pending', 'under_review', 'approved', 'rejected', 'escalated')
    ),
    
    -- Timestamps
    evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (complaint_id) REFERENCES complaints(complaint_id),
    FOREIGN KEY (evaluation_profile_id) REFERENCES evaluation_profiles(id)
);

CREATE INDEX idx_eval_complaint ON evaluation_results(complaint_id);
CREATE INDEX idx_eval_batch ON evaluation_results(batch_id);
CREATE INDEX idx_eval_hitl_required ON evaluation_results(hitl_required);
CREATE INDEX idx_eval_risk_score ON evaluation_results(risk_score);
CREATE INDEX idx_eval_date ON evaluation_results(evaluated_at);

-- =============================================================================
-- BUSINESS POLICIES TABLE
-- JSON-based flexible rules for evaluation logic
-- =============================================================================
CREATE TABLE IF NOT EXISTS business_policies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    policy_name TEXT UNIQUE NOT NULL,
    policy_type TEXT NOT NULL CHECK(
        policy_type IN ('risk_threshold', 'scoring_rule', 'validation_rule', 'escalation_rule')
    ),
    policy_config TEXT NOT NULL,  -- JSON configuration
    description TEXT,
    is_active BOOLEAN DEFAULT 1,
    priority INTEGER DEFAULT 0,  -- Higher priority rules applied first
    version INTEGER DEFAULT 1,
    created_by TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_policy_type ON business_policies(policy_type);
CREATE INDEX idx_policy_active ON business_policies(is_active);
CREATE INDEX idx_policy_priority ON business_policies(priority DESC);

-- =============================================================================
-- EVALUATION PROFILES TABLE
-- Define different evaluation configurations (strict, lenient, etc.)
-- =============================================================================
CREATE TABLE IF NOT EXISTS evaluation_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_name TEXT UNIQUE NOT NULL,
    description TEXT,
    
    -- Metric Configuration
    metrics_enabled TEXT NOT NULL,  -- JSON array: ["accuracy", "completeness", "clarity", "risk"]
    metric_weights TEXT NOT NULL,  -- JSON object: {"accuracy": 0.3, "completeness": 0.3, ...}
    
    -- Threshold Configuration
    risk_threshold REAL DEFAULT 0.7 CHECK(risk_threshold >= 0 AND risk_threshold <= 1),
    min_acceptable_score REAL DEFAULT 0.6 CHECK(min_acceptable_score >= 0 AND min_acceptable_score <= 1),
    
    -- HITL Triggers
    hitl_trigger_rules TEXT,  -- JSON: {"risk_above": 0.7, "accuracy_below": 0.5}
    
    -- Metadata
    is_active BOOLEAN DEFAULT 1,
    is_default BOOLEAN DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_profile_active ON evaluation_profiles(is_active);
CREATE INDEX idx_profile_default ON evaluation_profiles(is_default);

-- =============================================================================
-- PROMPT TEMPLATES TABLE
-- Dynamic prompt storage with versioning
-- =============================================================================
CREATE TABLE IF NOT EXISTS prompt_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    template_name TEXT NOT NULL,
    agent_type TEXT NOT NULL CHECK(
        agent_type IN ('accuracy', 'completeness', 'clarity', 'risk', 'coordinator')
    ),
    prompt_text TEXT NOT NULL,
    system_message TEXT,
    
    -- Variable placeholders
    variables TEXT,  -- JSON array of required variables: ["complaint_text", "summary_text"]
    
    -- Versioning
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT 1,
    parent_template_id INTEGER,  -- For version tracking
    
    -- Performance Tracking
    usage_count INTEGER DEFAULT 0,
    avg_confidence REAL,
    avg_processing_time REAL,
    
    -- Metadata
    description TEXT,
    created_by TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (parent_template_id) REFERENCES prompt_templates(id),
    UNIQUE(template_name, agent_type, version)
);

CREATE INDEX idx_prompt_agent ON prompt_templates(agent_type);
CREATE INDEX idx_prompt_active ON prompt_templates(is_active);
CREATE INDEX idx_prompt_version ON prompt_templates(template_name, version DESC);

-- =============================================================================
-- HITL QUEUE TABLE
-- Manages human-in-the-loop review workflow
-- =============================================================================
CREATE TABLE IF NOT EXISTS hitl_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT NOT NULL UNIQUE,
    evaluation_result_id INTEGER NOT NULL,
    
    -- Review Status
    status TEXT DEFAULT 'pending' CHECK(
        status IN ('pending', 'under_review', 'approved', 'rejected', 'escalated', 'completed')
    ),
    priority INTEGER DEFAULT 0,  -- Higher = more urgent
    
    -- Assignment
    assigned_to TEXT,
    assigned_at TIMESTAMP,
    
    -- Review Details
    reviewer_decision TEXT,
    reviewer_comments TEXT,
    override_scores TEXT,  -- JSON: if reviewer changes scores
    reviewed_at TIMESTAMP,
    
    -- Notification Tracking
    notification_sent BOOLEAN DEFAULT 0,
    notification_sent_at TIMESTAMP,
    email_recipients TEXT,  -- JSON array of email addresses
    
    -- Optimistic Locking
    version INTEGER DEFAULT 1,
    
    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (complaint_id) REFERENCES complaints(complaint_id),
    FOREIGN KEY (evaluation_result_id) REFERENCES evaluation_results(id)
);

CREATE INDEX idx_hitl_status ON hitl_queue(status);
CREATE INDEX idx_hitl_priority ON hitl_queue(priority DESC);
CREATE INDEX idx_hitl_assigned ON hitl_queue(assigned_to);
CREATE INDEX idx_hitl_created ON hitl_queue(created_at);

-- =============================================================================
-- AUDIT LOGS TABLE
-- Complete audit trail for compliance
-- =============================================================================
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,  -- 'complaint', 'evaluation', 'policy', 'prompt', 'hitl'
    entity_id TEXT NOT NULL,
    
    -- Change Details
    old_value TEXT,  -- JSON snapshot before change
    new_value TEXT,  -- JSON snapshot after change
    
    -- User Context
    user_id TEXT,
    user_role TEXT,
    ip_address TEXT,
    
    -- Metadata
    metadata TEXT,  -- JSON for additional context
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_audit_entity ON audit_logs(entity_type, entity_id);
CREATE INDEX idx_audit_timestamp ON audit_logs(timestamp DESC);
CREATE INDEX idx_audit_user ON audit_logs(user_id);
CREATE INDEX idx_audit_action ON audit_logs(action);

-- =============================================================================
-- BATCH STATUS TABLE
-- Track batch processing jobs
-- =============================================================================
CREATE TABLE IF NOT EXISTS batch_status (
    batch_id TEXT PRIMARY KEY,
    status TEXT DEFAULT 'queued' CHECK(
        status IN ('queued', 'processing', 'completed', 'failed', 'cancelled')
    ),
    
    -- Progress Tracking
    total_count INTEGER NOT NULL,
    processed_count INTEGER DEFAULT 0,
    success_count INTEGER DEFAULT 0,
    failure_count INTEGER DEFAULT 0,
    
    -- Performance Metrics
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    avg_processing_time REAL,
    total_tokens_used INTEGER,
    estimated_cost REAL,
    
    -- Error Handling
    error_message TEXT,
    failed_complaint_ids TEXT,  -- JSON array
    
    -- Configuration
    evaluation_profile_id INTEGER,
    submitted_by TEXT,
    
    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (evaluation_profile_id) REFERENCES evaluation_profiles(id)
);

CREATE INDEX idx_batch_status ON batch_status(status);
CREATE INDEX idx_batch_created ON batch_status(created_at DESC);

-- =============================================================================
-- METRICS SUMMARY TABLE (Materialized View)
-- Pre-computed metrics for dashboard performance
-- =============================================================================
CREATE TABLE IF NOT EXISTS metrics_summary (
    id INTEGER PRIMARY KEY CHECK(id = 1),  -- Single row table
    
    -- Overall Statistics
    total_evaluations INTEGER DEFAULT 0,
    total_batches INTEGER DEFAULT 0,
    
    -- Average Scores
    avg_accuracy REAL,
    avg_completeness REAL,
    avg_clarity REAL,
    avg_risk REAL,
    avg_overall_score REAL,
    
    -- Risk Analysis
    high_risk_count INTEGER DEFAULT 0,
    medium_risk_count INTEGER DEFAULT 0,
    low_risk_count INTEGER DEFAULT 0,
    
    -- HITL Statistics
    hitl_pending_count INTEGER DEFAULT 0,
    hitl_under_review_count INTEGER DEFAULT 0,
    hitl_completed_count INTEGER DEFAULT 0,
    hitl_approval_rate REAL,
    
    -- Performance Metrics
    avg_processing_time REAL,
    total_tokens_used INTEGER DEFAULT 0,
    estimated_total_cost REAL,
    
    -- Timestamps
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_evaluation_at TIMESTAMP
);

-- Initialize single row
INSERT OR IGNORE INTO metrics_summary (id) VALUES (1);

-- =============================================================================
-- DAILY METRICS TABLE
-- Historical daily rollup for trends
-- =============================================================================
CREATE TABLE IF NOT EXISTS daily_metrics (
    date DATE PRIMARY KEY,
    
    -- Daily Counts
    evaluations_count INTEGER DEFAULT 0,
    batches_count INTEGER DEFAULT 0,
    
    -- Daily Averages
    avg_overall_score REAL,
    avg_processing_time REAL,
    
    -- HITL Metrics
    hitl_rate REAL,  -- Percentage requiring human review
    hitl_approval_rate REAL,
    
    -- Cost Tracking
    total_tokens_used INTEGER DEFAULT 0,
    estimated_cost REAL,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_daily_metrics_date ON daily_metrics(date DESC);

-- =============================================================================
-- CONFIGURATION TABLE
-- System-wide configuration key-value pairs
-- =============================================================================
CREATE TABLE IF NOT EXISTS system_config (
    config_key TEXT PRIMARY KEY,
    config_value TEXT NOT NULL,
    config_type TEXT DEFAULT 'string' CHECK(
        config_type IN ('string', 'integer', 'float', 'boolean', 'json')
    ),
    description TEXT,
    is_sensitive BOOLEAN DEFAULT 0,  -- For passwords, API keys (encrypted)
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insert default configurations
INSERT OR IGNORE INTO system_config (config_key, config_value, config_type, description) VALUES
    ('db_version', '1.0.0', 'string', 'Database schema version'),
    ('batch_size_default', '50', 'integer', 'Default batch processing size'),
    ('max_concurrent_evaluations', '5', 'integer', 'Maximum parallel agent executions'),
    ('metrics_update_interval', '300', 'integer', 'Metrics summary update interval in seconds'),
    ('audit_log_retention_days', '90', 'integer', 'Days to retain audit logs'),
    ('hitl_email_enabled', 'true', 'boolean', 'Enable email notifications for HITL');

-- =============================================================================
-- TRIGGERS FOR AUTOMATIC TIMESTAMP UPDATES
-- =============================================================================

-- Evaluation Results
CREATE TRIGGER IF NOT EXISTS update_evaluation_results_timestamp 
AFTER UPDATE ON evaluation_results
BEGIN
    UPDATE evaluation_results SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- Business Policies
CREATE TRIGGER IF NOT EXISTS update_business_policies_timestamp 
AFTER UPDATE ON business_policies
BEGIN
    UPDATE business_policies SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- Evaluation Profiles
CREATE TRIGGER IF NOT EXISTS update_evaluation_profiles_timestamp 
AFTER UPDATE ON evaluation_profiles
BEGIN
    UPDATE evaluation_profiles SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- Prompt Templates
CREATE TRIGGER IF NOT EXISTS update_prompt_templates_timestamp 
AFTER UPDATE ON prompt_templates
BEGIN
    UPDATE prompt_templates SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- HITL Queue
CREATE TRIGGER IF NOT EXISTS update_hitl_queue_timestamp 
AFTER UPDATE ON hitl_queue
BEGIN
    UPDATE hitl_queue SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- Batch Status
CREATE TRIGGER IF NOT EXISTS update_batch_status_timestamp 
AFTER UPDATE ON batch_status
BEGIN
    UPDATE batch_status SET updated_at = CURRENT_TIMESTAMP WHERE batch_id = NEW.batch_id;
END;

-- System Config
CREATE TRIGGER IF NOT EXISTS update_system_config_timestamp 
AFTER UPDATE ON system_config
BEGIN
    UPDATE system_config SET updated_at = CURRENT_TIMESTAMP WHERE config_key = NEW.config_key;
END;

-- =============================================================================
-- VIEWS FOR COMMON QUERIES
-- =============================================================================

-- Active evaluations with complaint details
CREATE VIEW IF NOT EXISTS v_evaluations_detailed AS
SELECT 
    e.id,
    e.complaint_id,
    c.source,
    c.submitted_at,
    e.accuracy_score,
    e.completeness_score,
    e.clarity_score,
    e.risk_score,
    e.overall_score,
    e.hitl_required,
    e.hitl_status,
    e.evaluated_at,
    ep.profile_name,
    e.batch_id
FROM evaluation_results e
JOIN complaints c ON e.complaint_id = c.complaint_id
LEFT JOIN evaluation_profiles ep ON e.evaluation_profile_id = ep.id;

-- HITL queue with evaluation details
CREATE VIEW IF NOT EXISTS v_hitl_queue_detailed AS
SELECT 
    h.id,
    h.complaint_id,
    c.source,
    c.summary_text,
    e.overall_score,
    e.risk_score,
    e.agent_reasoning,
    h.status,
    h.priority,
    h.assigned_to,
    h.created_at,
    h.version
FROM hitl_queue h
JOIN complaints c ON h.complaint_id = c.complaint_id
JOIN evaluation_results e ON h.evaluation_result_id = e.id
WHERE h.status IN ('pending', 'under_review');

-- Batch summary with statistics
CREATE VIEW IF NOT EXISTS v_batch_summary AS
SELECT 
    b.batch_id,
    b.status,
    b.total_count,
    b.processed_count,
    b.success_count,
    b.failure_count,
    ROUND(CAST(b.success_count AS REAL) / NULLIF(b.processed_count, 0) * 100, 2) as success_rate,
    b.avg_processing_time,
    b.estimated_cost,
    b.created_at,
    b.completed_at,
    ep.profile_name
FROM batch_status b
LEFT JOIN evaluation_profiles ep ON b.evaluation_profile_id = ep.id;

-- =============================================================================
-- SEED DATA FOR INITIAL SETUP
-- =============================================================================

-- Default Evaluation Profile
INSERT OR IGNORE INTO evaluation_profiles (
    profile_name,
    description,
    metrics_enabled,
    metric_weights,
    risk_threshold,
    min_acceptable_score,
    hitl_trigger_rules,
    is_active,
    is_default
) VALUES (
    'standard',
    'Standard evaluation profile with balanced weights',
    '["accuracy", "completeness", "clarity", "risk"]',
    '{"accuracy": 0.25, "completeness": 0.25, "clarity": 0.25, "risk": 0.25}',
    0.7,
    0.6,
    '{"risk_above": 0.7, "overall_below": 0.5, "accuracy_below": 0.4}',
    1,
    1
);

-- Strict Evaluation Profile
INSERT OR IGNORE INTO evaluation_profiles (
    profile_name,
    description,
    metrics_enabled,
    metric_weights,
    risk_threshold,
    min_acceptable_score,
    hitl_trigger_rules,
    is_active,
    is_default
) VALUES (
    'strict',
    'Strict evaluation with higher thresholds and risk focus',
    '["accuracy", "completeness", "clarity", "risk"]',
    '{"accuracy": 0.3, "completeness": 0.2, "clarity": 0.2, "risk": 0.3}',
    0.6,
    0.7,
    '{"risk_above": 0.6, "overall_below": 0.6, "accuracy_below": 0.5}',
    1,
    0
);

-- Sample Business Policy: High-Risk Detection
INSERT OR IGNORE INTO business_policies (
    policy_name,
    policy_type,
    policy_config,
    description,
    is_active,
    priority
) VALUES (
    'high_risk_keywords',
    'risk_threshold',
    '{"keywords": ["fraud", "legal action", "lawsuit", "regulatory", "compliance violation"], "weight_multiplier": 1.5}',
    'Detect high-risk complaints based on keywords',
    1,
    10
);

-- Sample Business Policy: Escalation Rule
INSERT OR IGNORE INTO business_policies (
    policy_name,
    policy_type,
    policy_config,
    description,
    is_active,
    priority
) VALUES (
    'auto_escalate_high_amount',
    'escalation_rule',
    '{"amount_threshold": 10000, "auto_escalate": true, "notify_senior_review": true}',
    'Auto-escalate complaints involving amounts over $10,000',
    1,
    20
);
