-- Schema aligned with ORM; generated 2026-11-21.


CREATE TABLE IF NOT EXISTS audit_log (
	id SERIAL NOT NULL,
	ts TIMESTAMP WITH TIME ZONE NOT NULL,
	user_id INTEGER,
	username VARCHAR(80),
	role VARCHAR(30),
	action VARCHAR(120) NOT NULL,
	module VARCHAR(80) NOT NULL,
	ip VARCHAR(64),
	details JSON,
	PRIMARY KEY (id)
)

;


CREATE TABLE IF NOT EXISTS authorized_domains (
	id SERIAL NOT NULL,
	domain VARCHAR(253) NOT NULL,
	enabled BOOLEAN NOT NULL,
	authorization_ref VARCHAR(160),
	owner VARCHAR(160),
	authorization_expires_at TIMESTAMP WITH TIME ZONE,
	approved_ports JSON,
	ids_coordinated BOOLEAN NOT NULL,
	scan_window VARCHAR(120),
	source_ip VARCHAR(64),
	created_at TIMESTAMP WITH TIME ZONE,
	PRIMARY KEY (id),
	UNIQUE (domain)
)

;


CREATE TABLE IF NOT EXISTS external_assets (
	id SERIAL NOT NULL,
	root_domain VARCHAR(253) NOT NULL,
	fqdn VARCHAR(253) NOT NULL,
	ip_address VARCHAR(64),
	port INTEGER,
	protocol VARCHAR(12),
	http_status INTEGER,
	title VARCHAR(512),
	technologies JSON,
	tls_expires_at TIMESTAMP WITH TIME ZONE,
	is_inventoried BOOLEAN,
	status VARCHAR(20),
	first_seen TIMESTAMP WITH TIME ZONE,
	last_seen TIMESTAMP WITH TIME ZONE,
	last_change VARCHAR(20),
	PRIMARY KEY (id),
	CONSTRAINT uq_asset_fqdn_port UNIQUE (fqdn, port)
)

;

CREATE INDEX IF NOT EXISTS ix_external_assets_fqdn ON external_assets (fqdn);


CREATE TABLE IF NOT EXISTS scan_history (
	id SERIAL NOT NULL,
	started_at TIMESTAMP WITH TIME ZONE,
	finished_at TIMESTAMP WITH TIME ZONE,
	trigger VARCHAR(30) NOT NULL,
	domains_scanned JSON,
	assets_found INTEGER,
	assets_new INTEGER,
	assets_removed INTEGER,
	findings_new INTEGER,
	findings_persistent INTEGER,
	findings_resolved INTEGER,
	source_ip VARCHAR(60),
	status VARCHAR(20),
	justification TEXT,
	PRIMARY KEY (id)
)

;


CREATE TABLE IF NOT EXISTS system_settings (
	key VARCHAR(100) NOT NULL,
	value JSON NOT NULL,
	PRIMARY KEY (key)
)

;


CREATE TABLE IF NOT EXISTS users (
	id SERIAL NOT NULL,
	username VARCHAR(80) NOT NULL,
	full_name VARCHAR(160) NOT NULL,
	password_hash VARCHAR(255) NOT NULL,
	role VARCHAR(30) NOT NULL,
	active BOOLEAN NOT NULL,
	last_login TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE,
	PRIMARY KEY (id),
	UNIQUE (username)
)

;


CREATE TABLE IF NOT EXISTS findings (
	id SERIAL NOT NULL,
	asset_id INTEGER NOT NULL,
	scan_id INTEGER,
	fingerprint VARCHAR(64) NOT NULL,
	category VARCHAR(60) NOT NULL,
	severity VARCHAR(20) NOT NULL,
	base_severity VARCHAR(20) NOT NULL,
	evidence JSON,
	llm_explanation TEXT,
	recommendation TEXT,
	llm_confidence INTEGER,
	severity_adjustment INTEGER,
	adjustment_reason TEXT,
	diff_state VARCHAR(20),
	status VARCHAR(24),
	reviewed_by VARCHAR(80),
	reviewed_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE,
	updated_at TIMESTAMP WITH TIME ZONE,
	PRIMARY KEY (id),
	FOREIGN KEY(asset_id) REFERENCES external_assets (id),
	FOREIGN KEY(scan_id) REFERENCES scan_history (id)
)

;

CREATE INDEX IF NOT EXISTS ix_findings_fingerprint ON findings (fingerprint);


CREATE TABLE IF NOT EXISTS revoked_tokens (
	jti VARCHAR(128) NOT NULL,
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
	revoked_at TIMESTAMP WITH TIME ZONE NOT NULL,
	user_id INTEGER NOT NULL,
	PRIMARY KEY (jti),
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;


CREATE TABLE IF NOT EXISTS scan_asset_snapshots (
	id SERIAL NOT NULL,
	scan_id INTEGER NOT NULL,
	asset_id INTEGER,
	root_domain VARCHAR(253) NOT NULL,
	fqdn VARCHAR(253) NOT NULL,
	port INTEGER NOT NULL,
	protocol VARCHAR(12) NOT NULL,
	signature VARCHAR(64) NOT NULL,
	observed BOOLEAN NOT NULL,
	payload JSON,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_scan_asset_snapshot UNIQUE (scan_id, fqdn, port),
	FOREIGN KEY(scan_id) REFERENCES scan_history (id),
	FOREIGN KEY(asset_id) REFERENCES external_assets (id)
)

;

CREATE INDEX IF NOT EXISTS ix_scan_asset_snapshots_scan_id ON scan_asset_snapshots (scan_id);


CREATE TABLE IF NOT EXISTS user_profiles (
	user_id INTEGER NOT NULL,
	email VARCHAR(254),
	phone VARCHAR(40),
	timezone_name VARCHAR(64) NOT NULL,
	PRIMARY KEY (user_id),
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;


CREATE TABLE IF NOT EXISTS finding_assignments (
	finding_id INTEGER NOT NULL,
	user_id INTEGER NOT NULL,
	assigned_by INTEGER NOT NULL,
	assigned_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (finding_id),
	FOREIGN KEY(finding_id) REFERENCES findings (id),
	FOREIGN KEY(user_id) REFERENCES users (id),
	FOREIGN KEY(assigned_by) REFERENCES users (id)
)

;


CREATE TABLE IF NOT EXISTS finding_comments (
	id SERIAL NOT NULL,
	finding_id INTEGER NOT NULL,
	user_id INTEGER NOT NULL,
	username VARCHAR(80) NOT NULL,
	comment TEXT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(finding_id) REFERENCES findings (id),
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;

CREATE INDEX IF NOT EXISTS ix_finding_comments_finding_id ON finding_comments (finding_id);


CREATE TABLE IF NOT EXISTS finding_history (
	id SERIAL NOT NULL,
	finding_id INTEGER NOT NULL,
	user_id INTEGER,
	username VARCHAR(80) NOT NULL,
	event VARCHAR(40) NOT NULL,
	old_value VARCHAR(160),
	new_value VARCHAR(160),
	justification TEXT,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(finding_id) REFERENCES findings (id),
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;

CREATE INDEX IF NOT EXISTS ix_finding_history_finding_id ON finding_history (finding_id);


CREATE TABLE IF NOT EXISTS notifications (
	id SERIAL NOT NULL,
	scan_id INTEGER,
	finding_id INTEGER,
	channel VARCHAR(30) NOT NULL,
	status VARCHAR(30) NOT NULL,
	payload JSON,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	acknowledged_at TIMESTAMP WITH TIME ZONE,
	acknowledged_by VARCHAR(80),
	PRIMARY KEY (id),
	FOREIGN KEY(scan_id) REFERENCES scan_history (id),
	FOREIGN KEY(finding_id) REFERENCES findings (id)
)

;


CREATE TABLE IF NOT EXISTS scan_finding_snapshots (
	id SERIAL NOT NULL,
	scan_id INTEGER NOT NULL,
	finding_id INTEGER,
	fingerprint VARCHAR(64) NOT NULL,
	category VARCHAR(60) NOT NULL,
	severity VARCHAR(20) NOT NULL,
	payload JSON,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_scan_finding_snapshot UNIQUE (scan_id, fingerprint),
	FOREIGN KEY(scan_id) REFERENCES scan_history (id),
	FOREIGN KEY(finding_id) REFERENCES findings (id)
)

;

CREATE INDEX IF NOT EXISTS ix_scan_finding_snapshots_scan_id ON scan_finding_snapshots (scan_id);


CREATE TABLE IF NOT EXISTS tickets (
	id SERIAL NOT NULL,
	finding_id INTEGER NOT NULL,
	provider VARCHAR(40) NOT NULL,
	external_id VARCHAR(160),
	status VARCHAR(30) NOT NULL,
	url VARCHAR(512),
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(finding_id) REFERENCES findings (id)
)

;
