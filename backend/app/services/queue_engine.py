"""Queue ordering and wait estimates. Owner: Evans. Spec: README 8.3 + config/queue.yaml.

Order on "Call next":
  1. oldest staff-marked urgent
  2. every Nth call (walk_in_every_nth_call) -> longest-waiting walk-in (anti-starvation)
  3. oldest staff-marked priority
  4. booked patient whose slot started within booked_grace_minutes -> earliest slot
  5. oldest walk-in
Recall max max_recalls, then no_show.
Wait estimate = position x recent median service time for lane / open counters.
Keep these functions PURE (no DB) so they are easy to unit-test.
"""


def choose_next(waiting: list[dict], calls_since_walk_in: int, now) -> dict | None:
    # TODO(evans)
    raise NotImplementedError


def wait_estimate(position: int, median_service_minutes: float, open_counters: int) -> int:
    # TODO(evans)
    raise NotImplementedError
