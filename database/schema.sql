-- Mapokezi schema. Owner: Solomon. Mirrors backend/app/models.py (README section 12).
-- Thin skeleton: models.py creates the base tables; this file holds what the ORM
-- doesn't express well. Apply after init_db.

-- TODO(solomon): indexes
-- CREATE INDEX ix_request_status_created ON booking_request(status, created_at);
-- CREATE INDEX ix_patient_phone ON patient(phone);
-- CREATE INDEX ix_ticket_lane_status ON queue_ticket(lane_id, status, issued_at);

-- TODO(solomon): one confirmed request per slot (partial unique index)
-- CREATE UNIQUE INDEX ux_request_slot_confirmed ON booking_request(slot_id) WHERE status = 'confirmed';

-- TODO(solomon): ticket numbers unique per lane per day (expression index; NOT a table UNIQUE)
-- CREATE UNIQUE INDEX ux_ticket_lane_day ON queue_ticket(lane_id, number, date(issued_at));

-- TODO(solomon): audit_log insert-only
-- CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit_log BEGIN SELECT RAISE(ABORT, 'audit_log is insert-only'); END;
-- CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit_log BEGIN SELECT RAISE(ABORT, 'audit_log is insert-only'); END;

-- STRETCH tables go below, only after the scope gate.
