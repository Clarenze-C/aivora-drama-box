VERDICT: NO-GO
FINDINGS:
- [BLOCKING][prod] microdrama/src/microdrama/cast_v3/store.py:116 — The ownership check now runs before the track existence check. Reading a trackless V3 season’s initial scope with a different `season_id` raises `Conflict`, although C1 rule 3 requires `NotFound` for a scope that does not exist.