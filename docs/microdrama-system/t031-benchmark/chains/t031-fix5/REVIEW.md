VERDICT: NO-GO
FINDINGS:
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/experimental_world.py:746 — Billing ingestion invokes the full janitor, whose lease queries span the database; sweeping experiment A can mark another same-namespace experiment’s stale lease RELEASING before A’s cleanup guard refuses it, disrupting unrelated work.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/experimental_world.py:1538 — The dry run builds the graph without calling validate_api_graph against the captured schema; missing required inputs pass this check and fail during submit_v2 after paid boot, violating P2.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/experimental_world.py:668 — The pre-pod check never reads canonical source objects or runs validate_input_bytes; missing, corrupted, malformed or oversized inputs pass and fail during staging after paid boot, violating P2’s required local validation.
