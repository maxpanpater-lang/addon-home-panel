# Home Panel Community 2.1.0

A dashboard for Home Assistant OS with a configurable glass theme, device discovery, live readings, history charts and a kiosk view. Runs through Ingress on amd64 and aarch64. Existing Home Assistant dashboards stay separate.

[![Add this repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fmaxpanpater-lang%2Faddon-home-panel)

## Install

1. Use the button above or add `https://github.com/maxpanpater-lang/addon-home-panel` under **Settings → Apps → App store → Repositories**.
2. Install **Home Panel Community**. The first build needs access to Docker Hub and PyPI.
3. In Configuration, select fixed entities or enable discovery for trusted users. Save, start the app and open its web UI.
4. Choose a language and follow the optional guide. Return any time via **Settings → Setup**.

Upgrading from 2.0? Back up the app and export your layout first. Update the existing Community app. It keeps its slug and server-side selection. The local preview is a separate installation. Browser profiles, credentials and radar consent from the preview are not migrated automatically.

## Choose a workflow

- **Manual or local rules** work without AI. Drag and resize tiles in fixed, fine or free layouts.
- **External AI** prepares a prompt for your preferred chat. Check it before sharing and review the returned JSON locally.
- **Ollama or OpenAI** can suggest groups on request. OpenAI requires separate API billing or credits.
- **Display profiles** include phone, wall tablet, desktop and energy presets. English and German are the main languages. Another 38 language packs cover core actions with English fallback.

Read the [setup and provider guide](home-panel/DOCS.md) and [release notes](home-panel/CHANGELOG.md).

## Access and privacy

All panel users share the server-side device selection, configured controls, camera permissions and access to enabled providers. Provider requests can incur charges. Leave controls, pictures and provider options empty unless you trust everyone with access. Browser profiles are preferences, not user accounts. Nearby aircraft is opt-in and shares an approximate location with adsb.lol. Treat exported layouts and backups as private.

## Development

Open `home-panel/index.html` in a browser to explore simulated data. Run `python -m unittest discover -s home-panel` for backend tests. With Playwright and Google Chrome installed, run `node home-panel/onboarding.cjs` from the repository root for the simulated first-run and import tests.

This fork continues the [original add-on](https://github.com/hassio-addons/addon-home-panel/tree/367ed2e3979acbea12ecdd042ae687d40dc5c5bc) with a new Python service and frontend. The legacy rootfs is not included in the image. Legacy timmo001 layouts are not imported. See [UPSTREAM.md](UPSTREAM.md) and [LICENSE.md](LICENSE.md).
