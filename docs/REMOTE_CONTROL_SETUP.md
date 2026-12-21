# Planet Today — Secure Android Remote Control

## Owner-approved operating target

The newsroom runs on the owner's own PC while it is powered on, awake and connected to the internet. The owner operates it from an Android phone or any supported browser from anywhere. The owner does not need to sit in front of the PC for routine newsroom work. When the PC is shut down, local newsroom processing stops; continuous PC-off hosting is not required.

## Architecture

- **Host:** owner's PC, running Docker Compose services for the dashboard, worker, durable queue/database and backup.
- **Control plane:** browser-based newsroom dashboard, reachable only through a private authenticated network.
- **Phone:** Android browser/PWA plus the Tailscale client; it is a remote control device, not a worker.
- **Remote transport:** Tailscale private tailnet and Tailscale Serve HTTPS proxy to the existing loopback-only dashboard. Do not use Tailscale Funnel or public router port forwarding for this private newsroom.
- **PC maintenance:** a separate least-privilege remote administration path over the private tailnet. Do not expose RDP, VNC, SSH, Docker socket or admin APIs directly to the public internet.

Tailscale Serve forwards a local service to devices in the same tailnet and provisions HTTPS for the tailnet hostname; access-control rules apply to the service. Official documentation: https://tailscale.com/docs/features/tailscale-serve and https://tailscale.com/docs/reference/tailscale-cli/serve.

## Host configuration

1. Install Docker Engine/Desktop and Tailscale on the PC using the official installers for its actual operating system.
2. Sign in to Tailscale on the PC and Android phone using the owner's private tailnet identity. Enable device approval/MFA where available; do not share auth keys or recovery codes.
3. Ensure MagicDNS and HTTPS certificates are enabled for the tailnet.
4. Keep the app bound to host loopback as configured in `docker-compose.yml`:
   `127.0.0.1:8501:8501`.
   Never change this to `0.0.0.0:8501` merely to make remote access work.
5. Start the newsroom with `docker compose up -d --build`.
6. From an administrator/terminal session on the PC, configure private HTTPS forwarding:
   `tailscale serve --bg 8501`
7. Verify the Serve configuration:
   `tailscale serve status`
   Record the exact HTTPS tailnet URL printed by Tailscale. Do not invent or hardcode the hostname.
8. Open the Tailscale app on Android, confirm it is connected to the same tailnet, then open the exact HTTPS URL in the phone browser.
9. Verify the newsroom password/login gate and all dashboard controls from mobile data (not only the same Wi-Fi network).
10. Do not enable Funnel, public port forwarding, or anonymous access.

If Serve requires first-time HTTPS/certificate consent, complete that consent in the owner's Tailscale admin flow. See https://tailscale.com/docs/features/tailscale-serve.

## Remote PC administration

The newsroom dashboard is the normal control surface. OS-level remote administration is a separate emergency/maintenance capability and must be selected only after the host OS is confirmed:
- Windows: use a supported remote desktop method restricted to the Tailscale interface/firewall scope; never expose public RDP.
- Linux: use SSH over the private tailnet with key-based authentication and least privilege; disable password-based public SSH.
- macOS: use the OS-supported remote management method restricted to the private tailnet.

Do not enable remote administration until device identity, OS edition/version, firewall scope, account permissions and recovery method are checked. Never expose Docker daemon TCP access.

## Power and restart behavior

- Disable automatic system sleep/hibernation only while the owner has chosen to keep the newsroom running. Screen/display sleep may remain enabled.
- Keep the PC connected to power and stable internet during continuous operation.
- Docker services use restart policies; after a reboot, verify the dashboard, worker, queue and backup health before declaring service restored.
- PC shutdown stops local processing and remote access to this PC-hosted dashboard. Durable queued work remains on disk and must resume safely after restart.
- The owner can stop the newsroom intentionally; do not override explicit stop/shutdown actions.

## Acceptance checklist — must be tested on the actual devices

- [ ] PC and Android are approved members of the same private tailnet.
- [ ] Dashboard remains bound to loopback; no public app/admin port is open.
- [ ] Android can reach the dashboard over mobile data from outside the home/office Wi-Fi.
- [ ] Unauthenticated requests are rejected; authenticated owner session can expire/re-authenticate safely.
- [ ] Android can inspect agents, queue, task status, logs, health and completed artifacts.
- [ ] Android can start, pause, resume, stop and retry only policy-permitted tasks.
- [ ] Owner can review/reject/approve exact immutable artifacts; publication remains separately gated.
- [ ] Closing the phone browser does not stop a running PC worker.
- [ ] PC restart restores dashboard, worker, queue and backups without duplicate task execution.
- [ ] PC shutdown stops processing as documented.
- [ ] External port scan/firewall review confirms no public RDP/VNC/SSH/Docker/admin exposure.
- [ ] Remote PC administration, if enabled, works only over the private tailnet.

## Manual owner actions to be handed over only after engineering is ready

The owner will need to:
1. Install/sign in to Tailscale on the PC and Android phone.
2. Approve both devices in the private tailnet and enable HTTPS/MagicDNS if prompted.
3. Run the final host setup commands MAC supplies for the confirmed operating system.
4. Provide the generated tailnet HTTPS URL back to MAC for verification.
5. Perform the requested real-device acceptance checks; MAC should automate all repository-side work and provide exact step-by-step instructions.

No purchase or paid upgrade is authorized by this note. Free-tier/account limits must be checked before any service is relied upon.
