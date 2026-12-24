# Planet Today — Windows, Android and Browser Remote Access

## Target and operating model

Planet Today runs on the owner's Windows PC. The owner can operate the newsroom from Android Chrome or another browser while the PC is powered on, awake, connected to the internet and running Docker Desktop. The phone is a control client, not the production worker. Shutting down the PC stops local processing; durable data remains in Docker's named volumes.

The supported browser route is private Tailscale networking plus Tailscale Serve HTTPS. Devices must be approved in the same private tailnet. Do not enable Funnel, public router forwarding, anonymous access, public RDP, public SSH, VNC or Docker TCP.

## Architecture and security boundaries

- Streamlit is published only on host loopback: `127.0.0.1:8501:8501`.
- Tailscale Serve proxies the local dashboard over the private tailnet and provides HTTPS using the tailnet hostname.
- Planet Today retains its application password gate.
- Docker Compose stores the SQLite database, output artifacts and backups in named volumes.
- Windows startup automation runs as the interactive owner, not SYSTEM, so Docker Desktop's per-user engine/context remains available.
- The startup task only runs `docker compose up -d`; it never deletes volumes or alters the firewall.
- No remote desktop service or Docker daemon TCP listener is enabled by this setup.

Official vendor guidance: https://tailscale.com/docs/features/tailscale-serve and https://tailscale.com/docs/reference/tailscale-cli/serve.

## Engineering delivered in the repository

`scripts/windows_remote_setup.ps1` supports:

| Switch | Purpose |
|---|---|
| `-InitializeEnvironment` | Securely create a new private `.env` file once; refuses to overwrite existing credentials. |
| `-InstallStartupTask` | Register a delayed Windows logon task for the current owner account. |
| `-RemoveStartupTask` | Remove only that scheduled task; named data volumes are untouched. |
| `-StartStack` | Wait for Docker Engine, validate loopback binding, then run Compose `up -d`. |
| `-StopStack` | Stop Compose services without removing persistent volumes. |
| `-ConfigureServe` | Configure private Tailscale Serve to local port 8501; requires a connected tailnet and any first-use HTTPS consent, but not an elevated shell for port forwarding. |
| `-Verify` | Check Compose state, local port, Tailscale status and Serve mapping. |

The script writes an operational log to `%LOCALAPPDATA%\PlanetToday\remote-access.log`. The log never stores passwords, API keys, Tailscale auth keys or recovery codes; the dashboard password is stored only in the ACL-protected local `.env` file.

The scheduled task starts the stack after the owner signs in, with a short delay to allow Docker Desktop to start. Docker Desktop must be configured to start with the same Windows user. This deliberately avoids running Docker commands as SYSTEM, which may not have access to the user's Docker Desktop engine.

## One-time owner setup — performed later during device acceptance

1. Install Docker Desktop (WSL 2 backend) and Tailscale on Windows from their official sources.
2. Sign in to Tailscale on Windows and Android using the owner's private tailnet identity. Approve both devices and enable MFA/device approval where available.
3. Ensure MagicDNS and HTTPS certificates are enabled for the tailnet.
4. At the repository root in Windows PowerShell, create the private environment file:
   `./scripts/windows_remote_setup.ps1 -InitializeEnvironment`
   Enter a dashboard password of at least 20 URL-safe characters (letters, digits, underscore or hyphen) when prompted. The script writes it without displaying it, creates a temporary file with owner/SYSTEM-only ACL before writing the secret, atomically moves it into place, and restricts the final `.env` ACL to the current Windows user and SYSTEM. It refuses to overwrite an existing `.env`. Keep the password available to the owner for the later Android login. The optional LLM API key can remain blank for infrastructure-only testing.
5. Validate and start the stack:
   `docker compose config --quiet`
   `docker compose up -d --build`
6. Install the owner-logon startup task:
   `./scripts/windows_remote_setup.ps1 -InstallStartupTask`
7. Configure private HTTPS Serve in normal PowerShell (port forwarding does not require elevation):
   `./scripts/windows_remote_setup.ps1 -ConfigureServe`
8. Verify:
   `./scripts/windows_remote_setup.ps1 -Verify`
9. Copy the exact HTTPS URL printed by `tailscale serve status`. Do not guess or hardcode a hostname.
10. Install Tailscale on Android, sign in to the same tailnet, and open that exact URL in Chrome. Test using mobile data with Wi-Fi disabled.
11. Optionally save the page to the Android home screen. The phone may disconnect or close its browser; the PC worker continues while the PC remains awake.

## Start, stop and recovery operations

- Start manually: `./scripts/windows_remote_setup.ps1 -StartStack`.
- Stop services without deleting data: `./scripts/windows_remote_setup.ps1 -StopStack`.
- Remove only auto-start scheduling: `./scripts/windows_remote_setup.ps1 -RemoveStartupTask`.
- Inspect services: `docker compose ps`.
- Inspect logs: `docker compose logs --tail 200 newsroom runtime-worker backup`.
- Restart services after a host reboot: the owner-logon task runs `docker compose up -d`; Compose restart policies also restart containers while Docker Engine is available.
- Do not use `docker compose down -v`; the `-v` option deletes persistent named volumes and is not part of normal operations.

Do not disable Windows sleep automatically. If the owner wants uninterrupted processing, adjust Windows power settings manually for the intended operating period; screen-off is fine. When Windows sleeps, shuts down or loses connectivity, the dashboard is unavailable until the host returns.

## Optional Windows desktop administration

The browser dashboard is the standard control surface and does not provide full Windows desktop control. RDP is not enabled by this engineering. If the owner later requires full desktop administration, first verify the Windows edition (built-in RDP hosting requires Pro, Enterprise, Education or Server), user account, tailnet ACLs and firewall scope. Enable it only after a separate owner decision and restrict it to the private Tailscale interface. Never expose TCP 3389 publicly. Windows Home cannot host Microsoft's built-in RDP server.

## Acceptance deferred to real devices

The repository-side engineering is prepared, but these checks must be performed later on the actual Windows PC and Android phone:

- [ ] Windows Docker Desktop and Tailscale installed and signed in.
- [ ] Startup task installed and verified after owner logon.
- [ ] Tailscale Serve HTTPS URL obtained from the actual tailnet.
- [ ] Android opens dashboard over mobile data with Wi-Fi disabled.
- [ ] Wrong password is rejected; correct owner password unlocks dashboard.
- [ ] Only tailnet members can reach Serve; no public port 8501/3389/22/2375.
- [ ] App, worker, database, backup and health states recover after PC reboot.
- [ ] Android can inspect newsroom state and use only the actions exposed by the dashboard.
- [ ] Closing Android Chrome does not stop PC-side workers.
- [ ] Windows sleep/shutdown behavior matches the documented operating model.

No paid service, purchase, subscription or credit is required by this design. No public publishing permission is added. Live device acceptance remains intentionally deferred.


## Environment preparation

- `.env.example` is a template only; the real `.env` is local and must never be committed. The Windows initializer creates it only if absent, prompts securely for the dashboard password, enforces a 20-character URL-safe password minimum, protects the temporary file before writing, atomically creates `.env`, and applies a restrictive file ACL.
- The Compose dashboard password is mandatory. The LLM API key is optional for infrastructure and access checks; AI drafting remains unavailable until a free-first provider key is separately configured by the owner.
- `PLANET_TODAY_MEMORY_DATABASE_URL` is optional. Leave it blank for the single-PC durable SQLite mode; do not configure a PostgreSQL DSN until the owner has provisioned and approved a database endpoint.
- If an existing `.env` is present, the initializer will not overwrite it. Review and protect it manually rather than regenerating credentials during routine startup.


## Optional encrypted off-device backups

- Daily encrypted copies are supported by the existing backup sidecar but remain disabled until the owner configures a real destination and key.
- Generate a 32-byte key locally with `python -c "import secrets; print(secrets.token_hex(32))"`. Save it in a password manager or OS-protected secret store; never paste it into chat, GitHub, or the sync folder.
- In the private host `.env`, set:
  ```dotenv
  PLANET_TODAY_OFFSITE_BACKUP_ENABLED=true
  PLANET_TODAY_OFFSITE_BACKUP_DIR=C:/Users/<owner>/OneDrive/PlanetToday-Encrypted
  PLANET_TODAY_BACKUP_ENCRYPTION_KEY_HEX=<64 hex characters>
  ```
- The folder must be an owner-controlled sync destination, network share, or removable drive. The default `./offsite-staging` is on the PC and is not an off-device backup. The sync client must be signed in and report upload completion; the app does not log into Google Drive/OneDrive or upload to a cloud API.
- Rebuild/restart the stack after configuration. Inspect `docker compose ps` and `docker compose logs --tail 100 backup`. The backup sidecar must be healthy; its healthcheck verifies recent authenticated encrypted copies for every configured source category.
- The sidecar runs as the non-root `planet` container user (UID 10001). Ensure the host destination is writable through Docker Desktop's shared-folder permissions. Do not weaken permissions on unrelated folders.
- Preserve a recovery copy of the key separately. Restore only after decrypting and authenticating the backup into a protected local folder; then use the database-specific restore process. The later owner acceptance must verify a restore on a separate device and confirm cloud sync completion.
- No actual destination, secret key, sync account, or off-device restore has been configured or tested in this repository session.
