-- C2 (#475, the A6a BLOCKING card): after an AMBIGUOUS send, EVERY later
-- attempt for that intent must carry possible_duplicate=True until a definitive
-- outcome (DELIVERED / FAILED_PERMANENT / DEAD_LETTER). 0040's partial unique
-- index notification_attempts_one_duplicate capped the flag at ONE attempt per
-- intent, so the attempt after a rate-limited flagged retry went out unflagged
-- — and if the original ambiguous send had actually delivered, that later
-- duplicate was invisible to the operator. The retry COUNT stays globally
-- capped per intent (ambiguous_retries_used; a second ambiguity dead-letters),
-- so the one-flag index added nothing the count does not already enforce. The
-- provability trigger stays: a flagged attempt still requires an earlier
-- AMBIGUOUS attempt of the same intent.

DROP INDEX IF EXISTS notification_attempts_one_duplicate;
