# P1-B Preliminary Threat Review

**Review date:** 2026-12-23  
**Branch:** `feat/p1b-professional-memory-system`  
**Review type:** Repository-level design/code review. This is not a penetration test, external audit, production-host assessment, or real-device acceptance.

## Scope reviewed

- Four-scope memory store, SQLite/PostgreSQL connection factory, migration and snapshot paths.
- AgentExecutor identity/role-contract boundary and capability/tool registry.
- Runtime worker startup and memory DSN handling.
- Docker Compose ingress, container hardening, volumes and backup sidecar.
- Streamlit password gate and Windows/Tailscale remote-access setup.

## Threats, controls and residual risk

| Threat | Existing control / evidence | Residual risk and required gate |
|---|---|---|
| Untrusted agent reads another agent's private memory | Private namespace checks, trusted canonical agent IDs at AgentExecutor boundary, denied-read audit, access-control tests | Direct database/service access is outside this API boundary. Production service identity, DB roles and host isolation still need review. |
| Unapproved shared-memory disclosure | WORKFLOW/TEAM/TIMELINE reads require owner-granted canonical role; grants/revokes audited | Database administrators can read underlying rows. No row-level database security or encryption-at-rest is configured. |
| Secret leakage into memory | Secret-shaped field names and common token/private-key values rejected recursively | Pattern filters are incomplete by nature. Secrets must remain in environment/secret stores; add independent secret scanning and periodic tests. |
| Audit event tampering or loss | Grant/revoke and allowed/denied/error read attempts are stored separately from payloads and included in snapshot v3. A new HMAC-SHA256 audit-export utility signs payload-free audit bundles for verification on a separate trusted machine. | The signed export is not an automatic immutable sink. Key custody and off-host copy remain operator responsibilities; a host attacker with the signing key can forge bundles. The database-resident audit remains alterable by a DB administrator. |
| Stale memory accumulation | Non-destructive preview reports old UNVERIFIED leaf candidates and preserves superseded history | No deletion/retention policy is active. Owner must approve retention windows and legal/operational handling before a destructive purge workflow is designed. |
| Ephemeral memory backend loses state on restart | Connection factory rejects `:memory:` and `file::memory:`; worker startup validates configured backend and migrations | Exact-head CI and production DSN/host restart tests remain required. |
| PostgreSQL network interception or credential exposure | Remote PostgreSQL DSNs are rejected unless `sslmode=verify-full`; loopback hosts and Unix-domain sockets are allowed for local development; all non-loopback hosts require verified TLS. DSN is supplied through protected host environment and is not stored in memory or source. | Production still needs a private endpoint, least-privilege DB role, trusted CA, credential rotation and host/network acceptance. |
| Public exposure of dashboard or Docker daemon | Compose binds Streamlit only to `127.0.0.1`; Windows script uses private Tailscale Serve and refuses unexpected port binding; no Funnel, public forwarding, RDP/SSH/VNC or Docker TCP setup | Tailnet membership and ACLs are external account settings. Real PC/Android mobile-data tests and external port-scan verification are pending. |
| Dashboard password guessing or credential disclosure | Mandatory password gate, constant-time comparison, secure PowerShell prompt, local `.env` with owner/SYSTEM-only ACL | No application-level persistent rate-limit/lockout or per-user RBAC. Tailnet access is the first network boundary; owner must protect the tailnet identity and dashboard password. |
| Host compromise or local data theft | Containers run read-only where practical, non-root application user, no-new-privileges, persistent named volumes | Local Docker administrators and host malware can access data. Disk encryption, host patching, endpoint protection and encrypted off-device backups are not configured by this repository. |
| Backup corruption or accidental pruning | Atomic snapshots, integrity/restore verification, verify-before-prune, 14 local snapshots and healthcheck. New AES-256-GCM streaming encryption and encrypted-copy preparation utilities verify every encrypted artifact by decrypting to a private temporary directory and comparing SHA-256 before pruning encrypted copies. | Off-device destination, key custody, sync completion, and separate-device restore remain owner configuration/acceptance gates. The repository does not upload to a cloud account. |
| Worker restart or PC shutdown | Compose restart policies, durable SQLite queue, heartbeat/health checks and owner-logon startup task | Startup task runs only after owner logon; sleep/shutdown stops local processing. Restart/recovery and long-run soak require the real PC. |
| Unauthorized external write or publication | Tool registry is fail-closed; external writes/publication require separate approval; newsroom artifacts remain review-only | Future adapters and UI actions need capability-by-capability review; no YouTube publish permission is granted by this work. |

## Required controls before production acceptance

1. Configure and verify Windows disk encryption, OS updates, endpoint protection and owner-only repository/data access.
2. Confirm tailnet MFA/device approval and ACL membership; use the exact Tailscale Serve HTTPS hostname and verify from Android over mobile data.
3. Store the audit HMAC key outside the database host, export signed payload-free audit bundles on a defined schedule, and verify them on a separate trusted machine before copying them to an independently controlled offline destination.
4. Keep dashboard password long and unique. Do not reuse the Tailscale or email password.
5. For any non-loopback PostgreSQL deployment, use a private network path, least-privilege DB role, `sslmode=verify-full`, trusted CA and credential rotation. The connection factory enforces `sslmode=verify-full` for all non-loopback hosts; do not expose PostgreSQL to the public internet.
6. Decide memory retention periods and deletion/legal hold rules; preserve audit evidence and supersession history. No automatic deletion is enabled.
7. Configure encrypted off-device backups and complete a restore drill to a separate clean destination.
8. Verify the latest exact branch head with focused/full CI, dependency/security scans and a human review.
9. Complete Windows/Android real-device tests, restart/recovery tests and an external exposure scan before marking remote access accepted.

## Current review conclusion

- **Implemented:** private memory scopes and access grants, payload-free read-attempt audit, HMAC-signed payload-free audit export, AES-256-GCM encrypted backup utility, encrypted-copy preparation with restore verification, secret-pattern rejection, ephemeral SQLite guard, worker startup database preflight, loopback-only dashboard binding, private Tailscale Serve setup, secure local environment initialization, local verified backup automation, and non-destructive retention preview.
- **Incomplete:** exact-head CI for the newest audit/encryption code, production PostgreSQL endpoint/CA provisioning and host acceptance, persistent dashboard login throttling, scheduled off-host audit export/key custody, owner-approved memory retention/deletion policy, actual off-device destination configuration and separate-device restore, production host hardening verification, and real-device acceptance.
- **Blocked/deferred by design:** actual PC and Android operation until the owner performs the later device acceptance; no live device actions are performed by this review.

No paid infrastructure, public network exposure, database provisioning, merge, deployment or publishing was performed.
