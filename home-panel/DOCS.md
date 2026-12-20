# First use

Open the panel through Home Assistant Ingress. The interface starts in English. Choose a language on the welcome screen or in Settings.

## First-run guide

Choose your language, decide whether to use AI, compare the methods if desired, then select an editor. The optional flight radar asks for separate consent. Skip setup to leave radar disabled on a fresh profile. Reopen Settings → Setup to repeat the guide. To enable radar later, use Settings → Flight radar.

Choose Fixed grid for aligned rows, Fine grid for smaller steps, or Free position for pixel-level placement with possible overlap. The editor choice applies to the current screen size. Select Review devices and save to return to the guide. Provider configuration is optional. OpenAI API credits and billing are separate from a ChatGPT subscription.

## External AI without a provider key

1. Open Settings → External AI. The inventory includes selected entities only. Use Devices to change the selection first. The discovery selection can affect all panel users.
2. Enter optional layout preferences before copying. Review the prompt. By default it uses temporary IDs, numbered devices and rooms, coarse categories and tags. These can reveal household equipment. Enabling names or typing private details exposes them in the prompt.
3. Choose Copy AI prompt. Paste into your preferred chat only if you accept sharing this text with that provider. Leave the panel dialog open. Changing preferences generates a new reference. No provider request is made by this feature.
4. Paste the complete JSON reply and select Preview. Unknown or repeated IDs, mismatched references and unsupported fields are rejected. For large inventories ask for just the highest priority groups. Omitted entities are left out of the suggestions.
5. Check every suggestion. Hiding is unchecked by default. Choose Back up & apply. Use Settings → Restore layout to recover the previous layout, or export before more changes. Keep exports private. They may include entity IDs, pictures, notes and links.

## Local customization

- Manual group uses the first selected item as the main tile. Add up to nine secondary readings. Select a single item to remove it from a custom group. Automatic grouping can still apply.
- Dashboards provides phone, wall tablet, desktop and energy starting points. Profiles share HA permissions and entity selection. They are browser preferences, accessible to everyone using the browser. Choose Export before importing into a new profile. Restore layout covers the last layout, not every image and preference.
- Save readings is off by default. It retains a last known snapshot on this browser for connection loss while the app shell is available. Disable it to remove the snapshot. It does not enable offline startup.
- English is the default. Choose Auto for the browser locale. Languages marked β translate core actions and use English for missing strings. For a trusted community translation, edit a copy of translations.example.json and use Settings → Help → Import translation. Use plain text values and leave keys unchanged. Reset translation removes that override for this profile and language.


## Nearby aircraft

Choose **No, keep off** to skip external requests. To opt in, select the Home Assistant location or enter coordinates and choose **Allow & show radar**. Change this choice in Settings → Flight radar. Each browser stores its choice locally. Anyone using the same browser profile can see its settings, including manually entered coordinates. Disabling radar here does not turn it off on other displays.

While enabled and visible, the panel requests an update every minute. The app sends coordinates rounded to one decimal place and a search radius of 100 nautical miles to adsb.lol. The provider sees the server’s public IP. No Home Assistant credentials are included. The server limits outbound requests to one per minute across all displays. Different areas may need to wait for the next available request. The app calculates distances locally and displays up to five recent airborne contacts. Coverage and individual fields vary. For information only.

## Devices and access

The app starts with empty lists. Set entities to the fixed entity IDs to display. Enable discovery and restart to browse supported entities, rooms and update information. All panel users can see the catalog and change the shared selection. Review suggestions before saving. Keep discovery off for a restricted list. Only include trusted users with Ingress access. Keep controls and pictures empty unless all panel users should have the corresponding access to those fixed entities.

## Layout

Use Layout on Overview to move and resize tiles. Fixed and fine grids avoid overlaps. Free positioning allows overlaps. Use the image button on a device tile to add a local icon. Browser storage limits apply. Settings includes appearance, language and setup. Web links open on demand.

Shared layouts include entity ordering, names, favorites, sizes and positions. Themes, notes, web links, images and radar settings stay local. A manually exported layout can include entity IDs, notes, links and theme settings. Keep exports private. Images can be included. Radar consent and provider keys are excluded.


## Appearance and grouping

Use Settings > Home banner to change the title, show or hide each count, select weather effects and a scene, or add a photo or GIF up to 1.8 MB. Automatic landscape is an approximation based on latitude and elevation when discovery is enabled. No geocoding service is used. Weather and sun depend on available HA data. Reduced motion stops canvas animation. Animated GIFs have their own playback.

Use the heading to move the appearance panel on a desktop or collapse it on mobile. Compare and apply or discard changes. Automatic tile height follows content. In Layout, use the reset arrow on a resized tile to return to automatic sizing.

Smart groups suggests related items among the currently selected entities. Check the preview and apply it locally. Restore last grouping restores the preceding browser grouping. Browser storage can be cleared, so this is not a permanent archive. Shared HA selections and device permissions stay unchanged.

Local rules are the default. Optional app settings for an administrator:

- ollama_url accepts a trusted LAN address such as http://192.168.1.10:11434. Set ollama_model to an installed chat model. LAN HTTP is unencrypted.
- openai_key enables OpenAI. Set openai_model to a compatible chat model. Keep credentials in protected HA app options. Administrators and app backups may have access. Never publish your options.

Restart after changes. All panel users can trigger the enabled provider, which may incur costs. Only enable this for trusted users. Each analysis requires confirmation and only sends standardized device and metric categories, predefined hints and numbered groups. The provider also receives normal connection metadata. The server validates returned index groups. No background model calls. One request per minute per app instance.

## Smart groups with Ollama or OpenAI

Home Panel 2.1.0 · Home Assistant app

Use **Settings → Smart groups** to combine related readings into one tile. For example, a room's temperature and humidity can share a tile. Start with **Local rules** for an offline preview without any setup. Use the installed app for AI features. The standalone HTML demo uses sample data.

| Option | Where the analysis runs | What Test connection checks |
| --- | --- | --- |
| Local rules | In your browser | No connection needed |
| Ollama · LAN | On your own computer with a locally installed model | Generates a result for two synthetic sensors |
| OpenAI · API | In an OpenAI API project | Reads the model list only. Generation and available credit remain untested. |

### Before you start

Select 2–250 entities in Home Panel. The assistant works on this selection. To configure either provider, open **Home Assistant → Settings → Apps → Home Panel Community → Configuration**. Show unused optional configuration options. Only configure providers you intend to use. Anyone who can access the panel can trigger requests, including paid requests.

### Option A · Ollama on your LAN

1. [Install Ollama](https://ollama.com/download) on a computer that can stay on during analysis. In its terminal, run the following commands to download an example model and check its installed name.

   ```sh
   ollama pull llama3.2
   ollama ls
   ```

2. Make the server reachable from Home Assistant. For these examples, replace `192.168.1.10` with the Ollama computer's private IPv4 address. By default Ollama listens on the computer itself. On Windows, quit Ollama from the system tray, open **Edit environment variables for your account**, set the user variable `OLLAMA_HOST` to `192.168.1.10:11434` and restart Ollama. See the [Ollama FAQ](https://docs.ollama.com/faq) for Linux and macOS.
3. Restrict inbound TCP port 11434 to the Home Assistant server in the host firewall. Keep the port off the public internet. The local API normally has no login and HTTP is unencrypted. Use a trusted network and a local model.
4. In the app configuration, set `ollama_url` to `http://192.168.1.10:11434` and `ollama_model` to the name from `ollama ls`, for example `llama3.2:latest`. 2.1.0 requires a private IPv4 address and port 11434. Omit endpoint paths. A hostname or `localhost` will not work.
5. Save, restart **Home Panel Community**, then reload the panel. Choose **Settings → Smart groups → Ollama · LAN → Test connection**. Confirm the sample test. After success, wait one minute before running the real analysis.

### Option B · OpenAI

1. Choose the correct organization and project on the [OpenAI API platform](https://platform.openai.com/). Check [API billing](https://platform.openai.com/settings/organization/billing/overview). ChatGPT subscriptions and API usage are billed separately.
2. Create a dedicated [project API key](https://platform.openai.com/api-keys). Allow model listing and Chat Completions requests. Set a spending limit for the key where available.
3. Paste the secret only into `openai_key` in the HA app configuration. Leave `openai_model` empty for automatic selection. Save, restart the app and reload the panel. Protect app backups and never post configuration screenshots containing keys.
4. Choose **Settings → Smart groups → OpenAI · API**. 2.1.0 loads the available model list and filters for likely text models. **Test connection** refreshes this list without generating text or sending entities.
5. Choose a model that supports structured Chat Completions. A saved browser choice takes priority, followed by an available configured model, then `gpt-6-luna` if listed. Changing models resets consent. An actual analysis can cost money.

### Review, apply and undo

1. Open **Review request**. The preview is prepared locally. It includes the prompt, model, categories, predefined hints and numbered room and device groups. It excludes entity IDs, raw device names, readings, images and coordinates. Categories can still reveal what equipment you own.
2. Check **Send once to the selected provider** and choose **Analyze once**. There are no scheduled analyses or automatic retries. If the selection changed, reopen Smart groups and review again.
3. Uncheck unsuitable groups. Choose **Back up & apply** to save the previous grouping in this browser and update Overview. Close the dialog instead to leave the layout unchanged.
4. To undo, reopen **Smart groups → Restore last grouping** in the same browser. Only the previous grouping is saved. Clearing browser storage removes this recovery option. The HA entity selection and device permissions stay unchanged.

### Troubleshooting

| Message or symptom | What to check |
| --- | --- |
| Setup required | Show optional settings, save the correct field, restart the app and reload the panel. |
| Ollama timeout or missing model | Check the computer is awake, the LAN address, firewall and exact model tag. A model that takes over 45 seconds may time out. Try a smaller model or fewer entities. |
| Model list available | The list request worked. Only an analysis verifies generation access. |
| HTTP 401 / 403 | Check the API key, project and endpoint permissions. Never send anyone the key. |
| HTTP 429 · credit_balance_exhausted | Check the paying organization for that key. Switching models does not replenish credit. |
| HTTP 429 · rate_limit_exceeded | Wait for the indicated interval. For a project, organization or key spending limit, review that specific limit instead. |
| Invalid response or unsupported format | Try a model that supports structured JSON and reduce the selection. No grouping is applied on error. |

To disable a provider, clear its key or URL, save and restart the app. Revoke any compromised key at the provider.

[Ollama CLI](https://docs.ollama.com/cli) · [Ollama authentication](https://docs.ollama.com/api/authentication) · [OpenAI billing](https://help.openai.com/en/articles/9039756) · [OpenAI API errors](https://developers.openai.com/api/docs/guides/error-codes)
