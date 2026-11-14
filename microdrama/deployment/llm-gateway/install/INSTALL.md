# Installing dramabox-llm-gateway (operator steps)

The gateway runs **on the host** (not in the Drama Box container) as root, next to
the ai-route credentials it launches transient units for. Everything here is
installed by the operator from these tested files; the automated tests only ever
use temporary directories, the `dramabox-llm-test-*` unit prefix and their own
temporary group — they never touch the production paths below.

## 1. The group

```bash
groupadd -g 64010 dramabox-llm        # if it does not exist yet
```

The container's worker (UID 10001) gets this as a **supplemental** group
(`group_add`) so it can reach the socket — never as its primary group.

## 2. Directories

`install/dramabox-llm-gateway.tmpfiles.conf` → `/etc/tmpfiles.d/`:

```bash
cp dramabox-llm-gateway.tmpfiles.conf /etc/tmpfiles.d/
systemd-tmpfiles --create /etc/tmpfiles.d/dramabox-llm-gateway.tmpfiles.conf
```

- `/run/dramabox-llm` — 0750 `root:dramabox-llm` (0660 socket inside; preserved
  across service restarts, recreated at boot)
- `/var/lib/dramabox-llm` — 0700 `root:root` (the durable store: launch ledger,
  per-attempt results, tombstones)

## 3. The unit

`install/dramabox-llm-gateway.service` → `/etc/systemd/system/`:

```bash
cp dramabox-llm-gateway.service /etc/systemd/system/
# pin the interpreter: edit ExecStart to the absolute path you verified
systemctl daemon-reload
systemctl enable --now dramabox-llm-gateway.service
```

Check: `curl --unix-socket /run/dramabox-llm/gw.sock http://localhost/v1/health`
(or the equivalent http-over-unix client) must answer `"ok": true`.

**Isolation quarantine and requalification (A0-D fix1 AD-7, fix2 AD5-10).** A
real `ISOLATION_VIOLATION` latches health red DURABLY: the latch lives at
`/var/lib/dramabox-llm/isolation_latch.json`, is restored on every restart
before the socket is served, and while it is set the gateway refuses to launch
ANY new attempt (queued work waits). The only way back is a VERIFIED
requalification: run the §7 live qualification against the new
CLI/policy/profile, set the new expected policy identity on the service
(`--expected-policy-identity <identity>`), restart, then start the probe:

```bash
curl --unix-socket /run/dramabox-llm/gw.sock \
  -X POST http://localhost/v1/requalify \
  -d '{"policy_identity": "<the configured expected identity>"}'
```

The gateway answers `202` with `requalified: false` and launches a real probe
invocation through the production launch path (model `--requalify-model`,
default `sonnet`; a one-line structured-output schema; the §3.1 budget
ceiling for a single line). Only the probe's validated, identity-bound
`SUCCEEDED` result writes the durable receipt
(`/var/lib/dramabox-llm/qualification_receipt.json`) and clears the latch —
the receipt is honored across restarts, so the violation is not relatched. A
failing probe keeps the quarantine (health stays red); POSTing requalify again
starts a fresh probe attempt. Any other identity is refused (409) and nothing
runs. Budget note: each probe attempt is one real dramabox-llm call (§7's
at-most-5-call qualification envelope applies — do not script retries).

## 4. The container side (staging compose)

The worker service needs exactly two additions — nothing else from the host is
mounted:

```yaml
services:
  worker:
    group_add: ["64010"]                 # the supplemental socket group
    volumes:
      - /run/dramabox-llm:/run/dramabox-llm:ro   # read-only DIRECTORY mount
```

Mounting the directory (not the socket inode) is required: a socket-inode mount
keeps the container attached to a dead socket after a gateway restart
(reconnect-after-restart is covered by the A0-11 tests).

## 5. What the tests already proved

The integration suite in `microdrama/tests/integration/llm_gateway/` runs, as
root on a systemd host, with the fake ai-route shim and its own temporary
socket/store/group:

- A0-4 containment (TERM-ignoring setsid grandchildren reaped by the cgroup),
  gateway and shim SIGKILL recovery;
- A0-7 idempotency (concurrent duplicates, hash conflicts, tombstones);
- A0-8 the full §4.3 restart-recovery table, one crash boundary per test, with
  no second execution anywhere;
- A0-11 socket permissions from UID 10001 with/without GID 64010's test
  stand-in, and reconnect after a gateway restart.

## 6. Production defaults worth knowing

- Launch argv: each systemd property is one argv element; `ProtectSystem=strict`
  with `ReadWritePaths=/root/.claude /root/.claude.json /root/.cache/ai-route
  /var/lib/dramabox-llm`, `InaccessiblePaths=-/root/AIVORA -/root/.secrets
  -/data`, `PrivateTmp=yes`, `NoNewPrivileges=yes`, the fixed minimal
  environment, `RuntimeMaxSec=deadline_s+60`, `TimeoutStopSec=10`.
- Retention: payloads 30 days, tombstones 400 days (a tombstone permanently
  blocks a re-run of the same invocation id).
- Queue: FIFO, at most one running attempt at a time.
