-- =====================================================================
-- Mapokezi - read-only views (owner: Solomon). Load after schema.sql.
-- All "today" filters use the Nairobi day: date(ts, '+3 hours').
-- These views never expose names to the public display: the display
-- endpoint must select display_code only.
-- =====================================================================

-- ---------------------------------------------------------------------
-- v_inbox: open booking requests with age and SLA colour.
-- Thresholds come from app_setting (loaded from config/sla.yaml).
-- Order: urgent, then check, then oldest first.
-- ---------------------------------------------------------------------
CREATE VIEW v_inbox AS
WITH sla AS (
  SELECT
    (SELECT CAST(value AS INTEGER) FROM app_setting WHERE key = 'sla_amber_minutes') AS amber,
    (SELECT CAST(value AS INTEGER) FROM app_setting WHERE key = 'sla_red_minutes')   AS red
),
open_req AS (
  SELECT
    r.*,
    CAST((julianday('now') - julianday(r.created_at)) * 1440 AS INTEGER) AS age_minutes
  FROM booking_request r
  WHERE r.status IN ('new','urgent','needs_manual','drafted')
)
SELECT
  o.id,
  o.patient_id,
  p.full_name           AS patient_name,
  COALESCE(p.phone, o.from_phone) AS phone,
  p.language,
  o.channel,
  o.raw_text,
  o.parsed_json,
  o.confidence,
  o.priority,
  o.status,
  o.owner_staff_id,
  o.duplicate_of_id,
  o.created_at,
  o.age_minutes,
  CASE
    WHEN o.age_minutes >= sla.red   THEN 'red'
    WHEN o.age_minutes >= sla.amber THEN 'amber'
    ELSE 'green'
  END AS sla_colour
FROM open_req o
CROSS JOIN sla
LEFT JOIN patient p ON p.id = o.patient_id
ORDER BY
  CASE o.priority WHEN 'urgent' THEN 0 WHEN 'check' THEN 1 ELSE 2 END,
  o.created_at;

-- ---------------------------------------------------------------------
-- v_queue_waiting: today's waiting tickets with a simple position per lane.
-- Position here = staff priority, then issue time. The queue engine
-- (services/queue_engine.py) applies the full rule, incl. booked-slot
-- timing and anti-starvation; use this view for lists and counts.
-- ---------------------------------------------------------------------
CREATE VIEW v_queue_waiting AS
SELECT
  t.id,
  t.lane_id,
  l.code   AS lane_code,
  t.display_code,
  t.kind,
  t.priority,
  t.patient_id,
  t.booking_request_id,
  s.start_at AS slot_start_at,
  t.recall_count,
  t.issued_at,
  CAST((julianday('now') - julianday(t.issued_at)) * 1440 AS INTEGER) AS waited_minutes,
  ROW_NUMBER() OVER (
    PARTITION BY t.lane_id
    ORDER BY CASE t.priority WHEN 'urgent' THEN 0 WHEN 'priority' THEN 1 ELSE 2 END,
             t.issued_at, t.id
  ) AS position
FROM queue_ticket t
JOIN queue_lane l             ON l.id = t.lane_id
LEFT JOIN booking_request b   ON b.id = t.booking_request_id
LEFT JOIN slot s              ON s.id = b.slot_id
WHERE t.status = 'waiting'
  AND date(t.issued_at, '+3 hours') = date('now', '+3 hours');

-- ---------------------------------------------------------------------
-- v_queue_metrics: one row per lane for today.
--   median_wait_minutes     issue -> first call
--   longest_wait_minutes    longest current wait among waiting tickets
--   median_service_minutes  start -> done (feeds the wait estimate)
--   served_last_hour        tickets finished in the last 60 minutes
-- ---------------------------------------------------------------------
CREATE VIEW v_queue_metrics AS
WITH today AS (
  SELECT * FROM queue_ticket
  WHERE date(issued_at, '+3 hours') = date('now', '+3 hours')
),
waits AS (
  SELECT lane_id,
         (julianday(called_at) - julianday(issued_at)) * 1440 AS m,
         ROW_NUMBER() OVER (PARTITION BY lane_id ORDER BY (julianday(called_at) - julianday(issued_at))) AS rn,
         COUNT(*)     OVER (PARTITION BY lane_id) AS n
  FROM today WHERE called_at IS NOT NULL
),
median_wait AS (
  SELECT lane_id, AVG(m) AS v FROM waits
  WHERE rn IN ((n + 1) / 2, (n + 2) / 2) GROUP BY lane_id
),
services AS (
  SELECT lane_id,
         (julianday(done_at) - julianday(served_at)) * 1440 AS m,
         ROW_NUMBER() OVER (PARTITION BY lane_id ORDER BY (julianday(done_at) - julianday(served_at))) AS rn,
         COUNT(*)     OVER (PARTITION BY lane_id) AS n
  FROM today WHERE status = 'done' AND served_at IS NOT NULL AND done_at IS NOT NULL
),
median_service AS (
  SELECT lane_id, AVG(m) AS v FROM services
  WHERE rn IN ((n + 1) / 2, (n + 2) / 2) GROUP BY lane_id
)
SELECT
  l.id   AS lane_id,
  l.code AS lane_code,
  (SELECT COUNT(*) FROM today t WHERE t.lane_id = l.id AND t.status = 'waiting')               AS waiting,
  (SELECT COUNT(*) FROM today t WHERE t.lane_id = l.id AND t.status IN ('called','serving'))   AS in_progress,
  (SELECT COUNT(*) FROM today t WHERE t.lane_id = l.id AND t.status = 'done')                  AS served,
  (SELECT COUNT(*) FROM today t WHERE t.lane_id = l.id AND t.status = 'no_show')               AS no_shows,
  (SELECT COUNT(*) FROM counter c WHERE c.lane_id = l.id AND c.is_open = 1)                    AS open_counters,
  ROUND(mw.v, 1) AS median_wait_minutes,
  (SELECT CAST(MAX((julianday('now') - julianday(t.issued_at)) * 1440) AS INTEGER)
     FROM today t WHERE t.lane_id = l.id AND t.status = 'waiting')                             AS longest_wait_minutes,
  ROUND(ms.v, 1) AS median_service_minutes,
  (SELECT COUNT(*) FROM today t WHERE t.lane_id = l.id AND t.status = 'done'
     AND t.done_at >= strftime('%Y-%m-%dT%H:%M:%S', 'now', '-60 minutes'))                     AS served_last_hour
FROM queue_lane l
LEFT JOIN median_wait    mw ON mw.lane_id = l.id
LEFT JOIN median_service ms ON ms.lane_id = l.id;
