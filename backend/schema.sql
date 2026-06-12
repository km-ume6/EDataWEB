-- 電子データ WEB — SQLite schema (PostgreSQL compatible types)

CREATE TABLE IF NOT EXISTS format_version (
    id TEXT PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    version_no INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS process_def (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    format_version_id TEXT NOT NULL REFERENCES format_version(id),
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    sheet_name TEXT NOT NULL,
    sort_order INTEGER NOT NULL,
    depends_on_code TEXT,
    UNIQUE(format_version_id, code)
);

CREATE TABLE IF NOT EXISTS measurement_item (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_def_id INTEGER NOT NULL REFERENCES process_def(id),
    code TEXT NOT NULL,
    display_name TEXT NOT NULL,
    spec_center REAL,
    spec_tolerance REAL,
    spec_min REAL,
    spec_max REAL,
    rule_type TEXT NOT NULL DEFAULT 'plus_minus',
    sort_order INTEGER NOT NULL DEFAULT 0,
    excel_name_cell TEXT,
    excel_value_cell TEXT,
    excel_spec_cell TEXT,
    is_required INTEGER NOT NULL DEFAULT 1,
    UNIQUE(process_def_id, code)
);

CREATE TABLE IF NOT EXISTS lot (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    format_version_id TEXT NOT NULL REFERENCES format_version(id),
    lot_no TEXT NOT NULL,
    product_code TEXT,
    instruction_no TEXT,
    customer_name TEXT,
    mat_no TEXT,
    process_slip_no TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(format_version_id, lot_no)
);

CREATE TABLE IF NOT EXISTS process_record (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id INTEGER NOT NULL REFERENCES lot(id),
    process_def_id INTEGER NOT NULL REFERENCES process_def(id),
    status TEXT NOT NULL DEFAULT 'draft',
    operator_name TEXT,
    completed_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(lot_id, process_def_id)
);

CREATE TABLE IF NOT EXISTS header_value (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_record_id INTEGER NOT NULL REFERENCES process_record(id),
    field_code TEXT NOT NULL,
    value_text TEXT,
    UNIQUE(process_record_id, field_code)
);

CREATE TABLE IF NOT EXISTS measurement_value (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_record_id INTEGER NOT NULL REFERENCES process_record(id),
    measurement_item_id INTEGER NOT NULL REFERENCES measurement_item(id),
    measured_value REAL,
    pass_fail TEXT,
    UNIQUE(process_record_id, measurement_item_id)
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lot_id INTEGER REFERENCES lot(id),
    action TEXT NOT NULL,
    detail TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_lot_no ON lot(lot_no);
CREATE INDEX IF NOT EXISTS idx_process_record_status ON process_record(status);
CREATE INDEX IF NOT EXISTS idx_measurement_value_record ON measurement_value(process_record_id);
