-- =====================================================================
-- Mapokezi - SQLite schema
-- Owner: Solomon (database lead). See README section 12.
--
-- Conventions
--   * Timestamps: ISO-8601 TEXT in UTC ('YYYY-MM-DDTHH:MM:SS').
--     Nairobi is UTC+3 all year (no DST), so "today in Nairobi" is
--     date(ts, '+3 hours'). Convert to local time only for display.
--   * Phones: E.164 Kenyan mobile, '+2547XXXXXXXX' or '+2541XXXXXXXX'.
--     Normalise in the app (shared normaliser) BEFORE inserting.
--   * Booleans: INTEGER 0/1.
--   * JSON: TEXT checked with json_valid().
--   * No lab result VALUES are stored anywhere - status only.
--   * PRAGMA foreign_keys is per connection: db.py must run
--     "PRAGMA foreign_keys = ON" on every new connection.
-- =====================================================================

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;   -- persists in the file; lets screens read while staff write

-- =====================================================================
-- CORE: shared
-- =====================================================================

CREATE TABLE staff (
  id         INTEGER PRIMARY KEY,
  name       TEXT    NOT NULL,
  role       TEXT    NOT NULL CHECK (role IN ('reception','counter','nurse','lab','admin')),
  pin_hash   TEXT    NOT NULL,
  is_active  INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1)),
  created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

CREATE TABLE patient (
  id         INTEGER PRIMARY KEY,
  full_name  TEXT NOT NULL,
  phone      TEXT CHECK (phone IS NULL OR phone GLOB '+254[17][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'),
  dob        TEXT CHECK (dob IS NULL OR date(dob) IS dob),          -- 'YYYY-MM-DD'
  language   TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en','sw')),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

-- Hospital-editable settings that SQL views need (e.g. SLA thresholds).
-- init_db.py loads these from config/*.yaml; the defaults below match README.
CREATE TABLE app_setting (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
INSERT INTO app_setting (key, value) VALUES
  ('sla_amber_minutes', '60'),
  ('sla_red_minutes',   '120');

-- Insert-only. Triggers at the bottom block UPDATE and DELETE.
-- details holds {"before": {...}, "after": {...}} where relevant.
CREATE TABLE audit_log (
  id        INTEGER PRIMARY KEY,
  staff_id  INTEGER REFERENCES staff(id),                -- NULL = system (webhook, parser)
  action    TEXT NOT NULL,                               -- create, update, confirm, decline, call, recall, skip, start, done, escalate, transfer, import, login
  entity    TEXT NOT NULL,                               -- table name, e.g. 'booking_request'
  entity_id TEXT,                                        -- TEXT because transfer ids are UUIDs
  details   TEXT CHECK (details IS NULL OR json_valid(details)),
  at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

-- =====================================================================
-- CORE MODULE A: Booking inbox
-- =====================================================================

CREATE TABLE clinic (
  id   INTEGER PRIMARY KEY,
  code TEXT NOT NULL UNIQUE,                             -- GOPD, DIAB, HTN, ANC
  name TEXT NOT NULL
);

CREATE TABLE slot (
  id        INTEGER PRIMARY KEY,
  clinic_id INTEGER NOT NULL REFERENCES clinic(id),
  doctor    TEXT,
  start_at  TEXT    NOT NULL,
  end_at    TEXT    NOT NULL,
  is_booked INTEGER NOT NULL DEFAULT 0 CHECK (is_booked IN (0,1)),  -- kept in sync by triggers below
  CHECK (end_at > start_at),
  UNIQUE (clinic_id, doctor, start_at)
);

CREATE TABLE booking_request (
  id              INTEGER PRIMARY KEY,
  patient_id      INTEGER REFERENCES patient(id),        -- NULL until staff match or create the patient
  channel         TEXT NOT NULL CHECK (channel IN ('sms','web','phone','simulated','camp','transfer')),
  from_phone      TEXT CHECK (from_phone IS NULL OR from_phone GLOB '+254[17][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'),
  raw_text        TEXT,
  parsed_json     TEXT CHECK (parsed_json IS NULL OR json_valid(parsed_json)),
  confidence      REAL CHECK (confidence IS NULL OR confidence BETWEEN 0 AND 1),
  priority        TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('normal','check','urgent')),
  status          TEXT NOT NULL DEFAULT 'new' CHECK (status IN
                    ('new','urgent','needs_manual','drafted','confirmed','declined','checked_in','seen','no_show')),
  owner_staff_id  INTEGER REFERENCES staff(id),
  slot_id         INTEGER REFERENCES slot(id),
  duplicate_of_id INTEGER REFERENCES booking_request(id), -- same phone within 24 h is grouped, not double-booked
  decline_reason  TEXT,
  created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
  updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
  confirmed_at    TEXT,
  -- a booked request must point at a slot and have a patient
  CHECK (status NOT IN ('confirmed','checked_in','seen','no_show')
         OR (slot_id IS NOT NULL AND patient_id IS NOT NULL AND confirmed_at IS NOT NULL)),
  CHECK (status <> 'declined' OR decline_reason IS NOT NULL),
  CHECK (duplicate_of_id IS NULL OR duplicate_of_id <> id)
);

-- =====================================================================
-- CORE MODULE B: Check-in queue tickets
-- =====================================================================

CREATE TABLE queue_lane (
  id        INTEGER PRIMARY KEY,
  code      TEXT NOT NULL UNIQUE,                        -- GOPD, DIAB, HTN, ANC
  prefix    TEXT NOT NULL UNIQUE CHECK (length(prefix) = 1 AND prefix GLOB '[A-Z]'),
  name      TEXT NOT NULL,
  clinic_id INTEGER REFERENCES clinic(id)                -- lane that serves a clinic's bookings
);

CREATE TABLE counter (
  id      INTEGER PRIMARY KEY,
  lane_id INTEGER NOT NULL REFERENCES queue_lane(id),
  name    TEXT    NOT NULL,                              -- 'Room 3'
  is_open INTEGER NOT NULL DEFAULT 1 CHECK (is_open IN (0,1)),
  UNIQUE (lane_id, name)
);

CREATE TABLE queue_ticket (
  id                 INTEGER PRIMARY KEY,
  lane_id            INTEGER NOT NULL REFERENCES queue_lane(id),
  number             INTEGER NOT NULL CHECK (number > 0),
  display_code       TEXT    NOT NULL,                   -- 'A014' = lane prefix + zero-padded number
  patient_id         INTEGER REFERENCES patient(id),     -- may be NULL for anonymous walk-ins
  booking_request_id INTEGER REFERENCES booking_request(id),
  kind               TEXT NOT NULL CHECK (kind IN ('booked','walk_in')),
  priority           TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('normal','priority','urgent')),  -- set by staff only
  status             TEXT NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting','called','serving','done','no_show')),
  counter_id         INTEGER REFERENCES counter(id),
  recall_count       INTEGER NOT NULL DEFAULT 0 CHECK (recall_count >= 0),
  issued_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
  called_at          TEXT,
  served_at          TEXT,                               -- Start pressed (patient arrived at room)
  done_at            TEXT,
  CHECK ((kind = 'booked') = (booking_request_id IS NOT NULL)),
  CHECK (status = 'waiting' OR counter_id IS NOT NULL),
  CHECK (status NOT IN ('called','serving','done') OR called_at IS NOT NULL),
  CHECK (status NOT IN ('serving','done') OR served_at IS NOT NULL),
  CHECK (status <> 'done' OR done_at IS NOT NULL)
);

-- =====================================================================
-- STRETCH MODULE C: Result status (status only, never values)
-- =====================================================================

CREATE TABLE test_catalog (
  code               TEXT PRIMARY KEY,                   -- FBC, HBA1C, UECS, CULTURE
  name               TEXT    NOT NULL,
  ready_within_hours INTEGER NOT NULL CHECK (ready_within_hours > 0)
);

CREATE TABLE lab_test (
  id            INTEGER PRIMARY KEY,
  patient_id    INTEGER NOT NULL REFERENCES patient(id),
  test_code     TEXT    NOT NULL REFERENCES test_catalog(code),
  ordered_at    TEXT    NOT NULL,
  current_stage TEXT    NOT NULL DEFAULT 'ordered' CHECK (current_stage IN
                  ('ordered','sample_collected','received_in_lab','processing','verified','ready'))
);

CREATE TABLE test_event (
  id          INTEGER PRIMARY KEY,
  lab_test_id INTEGER NOT NULL REFERENCES lab_test(id),
  stage       TEXT    NOT NULL CHECK (stage IN
                ('ordered','sample_collected','received_in_lab','processing','verified','ready')),
  at          TEXT    NOT NULL,
  staff_id    INTEGER REFERENCES staff(id)
);

CREATE TABLE escalation (
  id          INTEGER PRIMARY KEY,
  lab_test_id INTEGER NOT NULL REFERENCES lab_test(id),
  raised_by   INTEGER REFERENCES staff(id),
  reason      TEXT NOT NULL CHECK (reason IN ('overdue','missing')),
  note        TEXT,
  status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','resolved')),
  raised_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
  resolved_by INTEGER REFERENCES staff(id),
  resolved_at TEXT,
  CHECK (status <> 'resolved' OR resolved_at IS NOT NULL)
);

-- =====================================================================
-- STRETCH MODULE D: Camp tracker
-- =====================================================================

CREATE TABLE camp (
  id       INTEGER PRIMARY KEY,
  name     TEXT NOT NULL,
  held_on  TEXT NOT NULL CHECK (date(held_on) IS held_on),
  location TEXT
);

CREATE TABLE camp_referral (
  id                 INTEGER PRIMARY KEY,
  camp_id            INTEGER NOT NULL REFERENCES camp(id),
  patient_id         INTEGER REFERENCES patient(id),     -- set only after staff confirm a match
  name               TEXT    NOT NULL,
  phone              TEXT CHECK (phone IS NULL OR phone GLOB '+254[17][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'),
  readings           TEXT CHECK (readings IS NULL OR json_valid(readings)),  -- screening readings from the camp, not lab results
  risk_level         TEXT CHECK (risk_level IS NULL OR risk_level IN ('high','medium','low')),
  stage              TEXT NOT NULL DEFAULT 'not_called' CHECK (stage IN
                       ('not_called','no_answer','sms_reminder','booked','attended','no_show','declined','lost')),
  attempts           INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
  booking_request_id INTEGER REFERENCES booking_request(id)
);

CREATE TABLE call_attempt (
  id          INTEGER PRIMARY KEY,
  referral_id INTEGER NOT NULL REFERENCES camp_referral(id),
  staff_id    INTEGER REFERENCES staff(id),
  outcome     TEXT NOT NULL CHECK (outcome IN ('no_answer','booked','declined','wrong_number','call_back')),
  note        TEXT,
  at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

-- =====================================================================
-- STRETCH MODULE E: Hospital-to-hospital transfer
-- =====================================================================

CREATE TABLE facility (
  id              INTEGER PRIMARY KEY,
  registry_code   TEXT NOT NULL UNIQUE,                  -- KMHFR code
  name            TEXT NOT NULL,
  sign_public_key TEXT NOT NULL,                         -- Ed25519, base64
  box_public_key  TEXT NOT NULL,                         -- X25519, base64
  is_self         INTEGER NOT NULL DEFAULT 0 CHECK (is_self IN (0,1))
);

-- id is the package UUID: PRIMARY KEY means a package can't be imported twice.
CREATE TABLE transfer (
  id                 TEXT PRIMARY KEY CHECK (length(id) = 36),
  direction          TEXT NOT NULL CHECK (direction IN ('outbound','inbound')),
  facility_id        INTEGER NOT NULL REFERENCES facility(id),   -- the other hospital
  patient_id         INTEGER REFERENCES patient(id),             -- inbound: NULL until staff match or create
  consent_by         TEXT,                                       -- staff name who recorded consent (outbound)
  consent_at         TEXT,
  status             TEXT NOT NULL DEFAULT 'created' CHECK (status IN
                       ('created','sent','received','imported','rejected','expired')),
  reject_reason      TEXT,
  booking_request_id INTEGER REFERENCES booking_request(id),     -- inbound: booking staff confirmed
  created_at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
  expires_at         TEXT NOT NULL,
  imported_at        TEXT,
  CHECK (direction <> 'outbound' OR (consent_by IS NOT NULL AND consent_at IS NOT NULL AND patient_id IS NOT NULL)),
  CHECK (expires_at > created_at),
  CHECK (status <> 'imported' OR (direction = 'inbound' AND imported_at IS NOT NULL AND patient_id IS NOT NULL)),
  CHECK (status <> 'rejected' OR reject_reason IS NOT NULL)
);

-- =====================================================================
-- INDEXES
-- =====================================================================

-- Required by README section 12
CREATE INDEX ix_request_status_created ON booking_request(status, created_at);
CREATE INDEX ix_patient_phone          ON patient(phone);
CREATE INDEX ix_ticket_lane_status     ON queue_ticket(lane_id, status, issued_at);
CREATE INDEX ix_event_test_at          ON test_event(lab_test_id, at);

-- Supporting lookups
CREATE INDEX ix_request_from_phone     ON booking_request(from_phone, created_at);  -- 24 h duplicate check
CREATE INDEX ix_request_patient        ON booking_request(patient_id);
CREATE INDEX ix_slot_clinic_start      ON slot(clinic_id, start_at);                -- free-slot search
CREATE INDEX ix_ticket_counter         ON queue_ticket(counter_id, status);
CREATE INDEX ix_labtest_patient        ON lab_test(patient_id);
CREATE INDEX ix_escalation_status      ON escalation(status, raised_at);
CREATE INDEX ix_referral_camp_stage    ON camp_referral(camp_id, stage);
CREATE INDEX ix_attempt_referral       ON call_attempt(referral_id, at);
CREATE INDEX ix_audit_entity           ON audit_log(entity, entity_id, at);
CREATE INDEX ix_audit_at               ON audit_log(at);

-- One booked request per slot. Covers every state after confirm, so a
-- slot stays taken once the patient checks in or is seen.
CREATE UNIQUE INDEX ux_slot_one_booking
  ON booking_request(slot_id)
  WHERE status IN ('confirmed','checked_in','seen','no_show');

-- Ticket numbers unique per lane per (Nairobi) day.
CREATE UNIQUE INDEX ux_ticket_lane_number_day
  ON queue_ticket(lane_id, number, date(issued_at, '+3 hours'));

-- A booking is checked in at most once.
CREATE UNIQUE INDEX ux_ticket_booking
  ON queue_ticket(booking_request_id)
  WHERE booking_request_id IS NOT NULL;

-- Only one facility row can be this hospital.
CREATE UNIQUE INDEX ux_facility_self ON facility(is_self) WHERE is_self = 1;

-- =====================================================================
-- TRIGGERS
-- =====================================================================

-- Audit log is insert-only.
CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is insert-only'); END;

CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit_log
BEGIN SELECT RAISE(ABORT, 'audit_log is insert-only'); END;

-- Keep booking_request.updated_at current.
CREATE TRIGGER request_touch AFTER UPDATE ON booking_request
WHEN NEW.updated_at = OLD.updated_at
BEGIN
  UPDATE booking_request SET updated_at = strftime('%Y-%m-%dT%H:%M:%S','now') WHERE id = NEW.id;
END;

-- Keep slot.is_booked in sync with booking_request.
-- The unique index above is the real guard; is_booked is a fast read flag.
CREATE TRIGGER slot_sync_insert AFTER INSERT ON booking_request
WHEN NEW.slot_id IS NOT NULL
BEGIN
  UPDATE slot SET is_booked = EXISTS (
    SELECT 1 FROM booking_request
    WHERE slot_id = NEW.slot_id AND status IN ('confirmed','checked_in','seen','no_show')
  ) WHERE id = NEW.slot_id;
END;

CREATE TRIGGER slot_sync_update AFTER UPDATE OF status, slot_id ON booking_request
BEGIN
  UPDATE slot SET is_booked = EXISTS (
    SELECT 1 FROM booking_request b
    WHERE b.slot_id = slot.id AND b.status IN ('confirmed','checked_in','seen','no_show')
  ) WHERE id IN (OLD.slot_id, NEW.slot_id);
END;
