# Home Assistant user guide

This guide covers v1.0.0-rc.1. Install the release-candidate companion once published; existing beta.13 firmware provides MDI sensor symbols and expanded text formatting and remains compatible. The stable companion remains v0.6.1; use its [version-specific guide](https://github.com/LeDomme/OrbDeck/blob/v0.6.1/docs/home-assistant.md) if you are not testing the candidate.

## Install the OrbDeck integration

First complete the [firmware installation](device-builder.md) and connect the ESPHome device to Home Assistant.

[![Open OrbDeck in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=LeDomme&repository=OrbDeck&category=integration)

1. Open the button above, or go to **Settings → Marketplace → Add from link** and enter `https://github.com/LeDomme/OrbDeck`. Connect GitHub if prompted and select Integration if needed.
2. Install the matching published OrbDeck release and restart HA.
3. Go to **Settings → Devices & services → Add integration → OrbDeck**.
4. Choose the action prefix for your ESPHome device (usually its name with underscores). If no device is offered, check the native ESPHome connection and firmware first.
5. Open **OrbDeck Designer** from the sidebar using an administrator account.

You now have two device pages:

| Device | Use |
| --- | --- |
| Native ESPHome | Clock, brightness, physical buttons, display test and diagnostics |
| OrbDeck companion | Select/activate scenes, assign rotations, return to clock and target notifications |

The companion reuses the native ESPHome connection. No MQTT broker, additional encryption key or mandatory cloud service is needed.

## Language

1. Open your Home Assistant user profile (your name in the sidebar).
2. Select English, German, French, Spanish, Italian, Dutch or Polish as your language.
3. Open OrbDeck Designer. It follows the profile language; unsupported languages use English. If an update is not visible yet, reopen the panel or refresh the browser.

The Designer translates its tabs, controls, widget names, help, templates, and common feedback and validation messages. Native HA configuration and companion actions use HA translations; existing user-defined entity names and raw device states are not changed. Native ESPHome controls, fixed firmware labels and technical errors without a translation remain unchanged. The Date widget’s automatic weekday/month language follows the HA system language, not an individual user profile. The existing explicit English and German choices remain compatible with older scene files. Physical labels use the limited display glyph set. Scene names, entity references, API settings and portable files are unchanged when you switch language.

The initial translations are available for practical testing and community review.

## Create widget scenes

A scene is a saved layout for all five displays. An entity is an item in Home Assistant, such as a temperature sensor, a switch or a weather forecast.

1. Open **OrbDeck Designer → Scenes**.
2. On a fresh installation the empty Default scene opens automatically. Otherwise, select a saved scene or click **New scene**. Enter a unique name.
3. Click one of the five preview orbs. Choose the widget type and source entity (when required).
4. Adjust its appearance and repeat for the other orbs.
5. Click **Save scene**. The layout is saved in Home Assistant, not flashed to the ESP32.
6. On the companion device page, select the layout under **Widget scene**. If it is already selected, press **Activate scene**.

You can use the integration's Configure menu as an alternative to the designer. The preview is a draft until saved, and saving alone does not activate a new scene. Unsaved changes can be discarded. The Designer remembers the saved scene and selected orb while switching tabs within the current session; leaving an unsaved draft requires confirmation. No selection is automatically made for an existing configured library when starting a new Designer session. The active device scene is independent of the Designer selection and is restored after HA restart, but it does not automatically replace the clock. **Return to clock** stops the normal scene override and rotation.

### Start from a scene template

Choose **Scene templates** at the top of the Scenes tab. Four built-in layouts are available:

| Template | Layout |
| --- | --- |
| Room climate | Temperature, humidity, CO₂, temperature history, date |
| Weather | Current conditions, today's, tomorrow's and day-after-tomorrow's forecasts, date |
| Energy | Current power, energy use, solar production, battery charge, power history |
| 3D printing | Print progress, printer status, nozzle and bed temperatures, time remaining |

Select the entities you actually have using the Home Assistant picker. A single temperature, power or weather source is shared by the relevant widgets; forecasts depend on the weather provider. Numeric progress and battery sources should report a percentage from 0 to 100. For the print countdown, explicitly choose seconds, minutes, hours or days according to the source sensor's actual unit. The templates do not assume specific units for temperature, power or energy, and no alert thresholds are imposed.

The setup shows how many source roles and displays are missing. You can leave a source empty and configure it in the new draft (the normal scene save validation requires entities for enabled data widgets), or check **Disable orbs without selected sources** to make those displays black. Entity-free date widgets remain enabled.

Click **Create draft** to open the layout in the regular editor. Discarding unsaved edits to an earlier scene requires confirmation. The new scene receives a suggested unique name (for example Weather (2)); everything is editable. Save and activate separately when you are ready. Templates are local starting layouts, not remote downloads or permanently linked presets. Saved template scenes use the existing scene files, configuration backups and rotation functionality.

### Rearrange the five orbs (from beta.3)

Drag the grip below an orb in **Live preview** onto another orb to swap all settings, including the entity, color, rules and widget type. The current selection follows its widget. Alternatively, select an orb and use the left/right buttons above the preview. Use a mouse or touch; scroll the page normally outside the grips. The preview updates immediately, but the saved scene and physical orbs are unchanged until the usual save path is used. Release on the starting orb or outside the preview, or press Escape, to cancel. Multi-Orb widgets share all five displays, so the rearrangement controls are unavailable for them.

### Widget types

The Designer lists widget types alphabetically within their categories, with Disabled first.

| Widget | What to configure |
| --- | --- |
| Sensor | Entity, optional symbol, label, unit, decimals and color |
| Large value | Enlarged value and optional unit; fallback label |
| Status | Entity state and optional state-to-text/color mappings |
| Text | Entity text or static message, up to 32 supported glyphs; automatically wraps |
| Gauge | Numeric entity, minimum and maximum, color |
| Progress | Numeric entity, minimum and maximum, color |
| Graph | Numeric entity, history window and scaling |
| Weather | Weather entity, current conditions or daily forecast, unit and color |
| Date | Full date or Month overview; language and color |
| Calendar | Calendar entity, Next event, Countdown, Agenda or Event count |
| Analog Clock | HA local time or named time zone, optional label, seconds hand and color |
| Countdown | HA timer, timestamp entity, fixed target date/time or remaining duration entity; optional label and color |
| Multi-Orb Value | Numeric entity and precision, one glyph per orb |
| Multi-Orb Text | Static text or entity state; automatically scrolls beyond five glyphs |
| Multi-Orb Progress | Numeric entity and range; one bar spanning all five displays |
| Multi-Orb Graph | Numeric entity and history window; one continuous curve |
| Disabled | Black screen, NO DATA, DISABLED or custom text up to eight glyphs |

Multi-Orb widgets replace all five draft slots after confirmation. Switching back to an independent widget resets the other four slots to Disabled after confirmation. Save to apply the change. Text uses a compact uppercase display font; unsupported characters may be replaced. Long text is shortened with an ellipsis where supported. Multi-Orb Value shows OVFL if the number cannot fit rather than silently dropping digits. Blank displays do not switch off the physical backlight.

### Sensor symbols and MDI

1. Choose **Sensor**, select a source entity, and open **Symbol**.
2. Select one of the original OrbDeck symbols or choose **Material Design Icon (MDI)**.
3. Search Home Assistant's icon picker, for example `mdi:molecule-co2`, `mdi:printer-3d`, `mdi:car-electric` or `mdi:air-filter`. The manual name option works when the native picker is unavailable. Use **None** to remove a symbol.
4. Save the scene and activate it on a device with the matching beta.13 firmware. The preview shows the same 24×24 monochrome mask, rendered in the configured accent or threshold color.

The companion ships a fixed local MDI 7.4.47 catalog of 7,447 named masks. Newer or custom icon sets, arbitrary SVGs, image URLs and the CSS-only `mdi:blank` pseudo-icon are not supported. If an icon from the HA picker is not included, choose a supported one; saving validates the name. The catalog is not downloaded at runtime. Previous firmware displays the sensor's value without the MDI symbol. The 12 original symbols retain their IDs and appearance.

Portable scene files containing MDI selections use version 4, and complete configuration files use version 6. Only the canonical icon name is stored; no image files or bitmaps are included in backups. Earlier files remain supported. Replace MDI selections with original symbols or None, or restore an older HA backup, before downgrading the companion. MDI selection applies only to Sensor widgets.

See the [asset provenance and license](../custom_components/orbdeck/mdi_licenses/NOTICE.md) for the pinned upstream source and rasterization process.

### Text formatting (from beta.11)

- **Text:** choose Center, Left or Right alignment, Auto, Medium or Small size, and a maximum of one to four lines. Auto fits the largest possible text; from beta.12, Medium and Small cap glyph height at approximately 42 and 28 pixels. For example, centered TEST with a two-line limit uses about 56, 42 and 28 pixels respectively. Existing Medium/Small settings intentionally render smaller than in beta.11; install matching beta.12 or newer companion and firmware for an accurate preview. The renderer still shrinks text as needed to fit the circular display. Alignment respects the safe circular text area.
- **Multi-Orb Text:** choose the alignment of static text across five displays. Auto scrolls messages longer than five glyphs, Always also scrolls short messages, and Off displays only the first five glyphs. Slow, Normal and Fast advance one glyph every 1000, 500 or 250 ms respectively. Fast can skip visible frames if the device needs more than 250 ms to redraw. These controls do not change Multi-Orb Value.
- The Designer preview and firmware use the same layout rules. Rotation and scene notifications use saved scene formatting; direct text notification actions keep their existing defaults.
- Firmware without the new text capability retains automatic centered single-orb layout and normal long-message scroll speed. Short always-scroll falls back to static text; static Multi-Orb alignment and scroll off work with the older display actions.
- Portable scenes with non-default formatting use file version 3 and complete configuration backups use version 5 unless a newer feature requires a higher version. Earlier versions remain readable by beta.11 and newer. Remove non-default formatting or restore a matching older HA backup before downgrading.

### Example: room temperature

1. Choose Sensor on Orb 1 and select your room temperature entity.
2. Leave the label and unit automatic, or enter a short label such as OFFICE.
3. Set one decimal place and select a color.
4. Save and activate the scene.

The display follows the entity as its value changes. Changing the unit label does not convert the measurement.

### Dynamic colors and status text

For a CO₂ warning, choose a numeric widget, set its base color to green and add thresholds for 1000 ppm (amber) and 1500 ppm (red). The highest matching threshold applies to the actual sensor value, not its rounded display value. Up to ten thresholds are supported.

For a switch, choose Status and create mappings for `on` → ONLINE (green) and `off` → OFFLINE (red). Unmatched states use the normal display text and color. Unknown or unavailable is not automatically treated as off.

The color picker offers presets, a color wheel, brightness and a precise HEX input. Paste or type six hexadecimal digits with or without a leading #; both `67E878` and `#67E878` become `#67E878`. Apply keeps the draft color; Cancel restores it.

### Graphs

Select Graph or Multi-Orb Graph, then choose a numeric entity and a history window from 15 minutes to 24 hours. Auto scale fits the observed values; turn it off to use a fixed minimum/maximum. Home Assistant Recorder history is used when available, otherwise recent live samples are used. You may initially see only the current value until enough samples exist. Recorder must record the entity to provide older history. The preview identifies the history source; independently refreshed curves can differ slightly.

### Weather, dates and calendars

Weather uses a Home Assistant weather entity. Choose current conditions or a supported daily forecast; missing forecasts show no data rather than current conditions.

Date requires no entity. Full date shows weekday, date and year; Month overview shows a Monday-first calendar with today's date and ISO week number. Choose automatic, English or German language.

Calendar uses a HA calendar entity:
- Next event: title, local start time or ALL DAY, and date.
- Countdown: time until the next event, or NOW/TODAY; refreshed periodically, not every second.
- Agenda: up to two ongoing/upcoming events with an overflow count; FREE when no remaining events.
- Event count: events overlapping the whole selected period, including completed events earlier today.

Agenda and Event count support Today, Tomorrow and Next 7 days. All-day dates remain calendar dates, without time-zone shifting. Analog Clock uses the selected time zone including daylight-saving changes, and optionally displays seconds.

### Standalone Countdown

Unlike Calendar's event countdown, Countdown does not require a calendar.

1. Select **Countdown** as the widget type in Scenes.
2. Choose a countdown source:
   - **Home Assistant timer:** select a `timer.*` helper. Start, pause, resume or cancel it using HA's normal timer controls. Active timers count down, paused timers freeze with PAUSED below the value, and idle timers show IDLE.
   - **Timestamp entity:** select an entity whose state is an ISO date/time.
   - **Fixed target date/time:** choose the date and time in Home Assistant's native pickers. A new target uses the HA time zone, not the browser's. An existing explicit UTC offset is preserved when editing. For an explicit offset or if the pickers cannot load, use **Enter ISO date/time manually**, for example `2027-01-01T00:00:00+01:00`. The integration's Configure form also accepts this ISO value. Use hours 00–23 (write midnight at the beginning of the next date, not 24:00). Use an explicit offset to disambiguate times during the daylight-saving transition; nonexistent or ambiguous local times are rejected by the Designer or show NO DATA if already stored.
   - **Remaining duration entity:** select a numeric entity and explicitly select seconds, minutes, hours or days. Its reported value is used directly, not estimated between updates.
3. Optionally enter a label (up to 10 glyphs), select a color, save and activate the scene.

The display uses HH:MM:SS below a day, rounded-up days/hours for longer durations and whole days for 1,000 days or more. Reached targets and zero rest durations show DONE; unavailable, invalid, negative duration or out-of-range values show NO DATA. Active HA timers normally return to IDLE when finished. Time-based countdowns update about once per second in the regular widget bank, with unchanged payloads suppressed; duration entities update on state changes and the normal heartbeat. Notification scenes refresh at the standard 15-second heartbeat. Countdown needs a connected HA companion; it is not an autonomous firmware timer and will expire with the normal widget lease if HA disconnects.

### Organize and share scenes

Use New scene, Duplicate scene and Delete scene to manage the shared library (up to 100 newly created scenes). Names are unique, 1–40 characters. Deleting a scene affects all devices and removes its rotation references; the last scene cannot be deleted.

Export scene downloads a saved layout as JSON. Import scene opens a new unsaved draft from a file up to 64 KiB. Check the entity IDs and save; it does not overwrite existing scenes. Scene files contain entity IDs and layout settings, not live values, device credentials or API source definitions. Review them before sharing.

Existing saved layouts migrate into the shared library, with name conflicts resolved. Back up HA and keep old entries until you have verified your layouts and playlists. If saving reports a conflict, reload and reapply your changes; another editor changed the saved configuration.

### Back up and import the complete configuration (development preview)

This feature is available from v1.0.0-beta.1, not in published v0.6.1. It is an administrator-only feature of the beta companion, with unchanged firmware.

1. Open **OrbDeck Designer → Backup**.
2. Select **Download configuration**. The resulting JSON file contains all saved scenes, named rotations, public API source definitions and fields, and device rotation assignments. Unsaved drafts are not included.
3. On the destination HA installation, open **Backup → Choose file** and select that file (maximum 2 MiB).
4. Review the preview. Conflicting definitions are added under unique names; identical definitions with matching IDs are reused. Existing scenes, playlists and sources are not deleted or overwritten. Check entity IDs used by widgets and rotation conditions, and select the target OrbDeck for each device assignment, or choose **Skip assignment**. Newly imported API fields are linked to their new sensor IDs automatically. Missing external entities may be kept but display no data or fail a rotation condition until available.
5. If you change any mapping, select **Review preview** again. Select **Import configuration** and confirm only after checking the preview. A changed destination configuration requires a fresh preview.
6. In **Data Sources**, re-enter the HTTP headers for each imported protected API source marked as requiring them. Choose **Replace / add headers** and save; if the source genuinely needs no headers, explicitly choose **Clear headers**. Protected imported sources do not poll until then. Check public API URLs before confirming import: new public sources may start polling automatically.
7. Check the imported scenes and rotations. Device assignments can change only for the selected targets; an affected previously enabled rotation restarts with a valid changed playlist, or waits for the device to reconnect. Imports do not activate a scene or start a previously disabled rotation.

The file intentionally excludes stored HTTP headers, live API values, ESPHome Wi-Fi/API/OTA secrets, clock and hardware preferences, device connections, current scene/rotation activation, and notifications. Use a standard Home Assistant backup and the ESPHome device configuration to restore those other persistent settings. The portable file is not encrypted and may include private entity IDs, URLs, source names, scene text and expected condition values. Never put credentials into an API URL or a condition; review files before sharing. Unconditional configuration files use version 1, original simple conditions use version 2 (beta.4 or later), and extended range or attribute conditions use version 3 (beta.5 or later). Countdown widgets require configuration version 4 (beta.7 or later) and single-scene version 2. Non-default text formatting requires configuration version 5 (beta.11) and scene version 3; MDI selections require configuration version 6 (beta.13) and scene version 4. Versions 1–6 can be imported in v1.0.0-rc.1; the export chooses the oldest compatible format. Dynamic thresholds and countdown entities are included in entity remapping; fixed targets need no mapping. Remove incompatible countdown widgets, text formatting and MDI selections, or restore a matching backup before downgrading. For a single scene, keep using **Export scene / Import scene** in Scenes.

**Before upgrading the companion:** create a Home Assistant backup. Existing API source definitions are migrated to the private shared catalog; the old API store is retained as a recovery snapshot but will no longer be updated. Do not downgrade to an older companion expecting it to see later changes. If an import reports an unverified storage write, restart HA and inspect the saved configuration before retrying.

## Clock and physical buttons

Open the native ESPHome device page, not the companion device, for these controls.

| Setting | Meaning |
| --- | --- |
| Clock Face | Digital, Nixie HD, Nixie, Digital Glow, VFD, Retro LED |
| Clock Format | 12-hour or 24-hour time |
| Clock Colon | Blinking, Steady or Off |
| Clock Brightness | Normal brightness, 10–100% |
| Digital Color / Digital Glow Color | Enable and choose custom colors for the respective face; turn off to restore its original palette |

The ESP32 stores clock preferences locally, normally within a minute. Clock time is synchronized over SNTP or the native HA API. The clock works without the companion after time synchronization.

By default, the left button reduces brightness, the middle cycles clock faces and the right increases brightness. Configure short and long presses separately using the six native Button Short/Long Press settings. A long press lasts at least 800 ms; actions execute on release. Choices include brightness, next/previous face, night mode, clock format, return to default, dismiss notification and redraw. Raw button states are also available to HA automations.

### Night mode

Enable Night Mode, set Night Mode Start and End and choose Night Brightness. The initial schedule is 22:00–07:00 at 30%, with Night Mode off by default. The lower of normal brightness and night brightness applies during the schedule, including notifications and widgets. Equal start/end disables the schedule. Night mode follows device time and runs locally. Dimming changes pixel colors, not the backlight.

### Display test and diagnostics

Stop rotation and dismiss notifications first for an uninterrupted test. Press Display Test on the native device page. Five colored panels with one to five dots appear for 30 seconds, then the saved clock returns. Return to Default cancels the local override early. Redraw Displays forces a redraw.

Effective Scene and Scene Layer report the actual display. WiFi Signal, Uptime, Free Internal Heap, Minimum Free Internal Heap, Largest Free Internal Block and Full Redraw Duration help diagnose problems. For normal use there is no need to change low-level firmware settings.

## Manage devices (from v1.0.0-beta.2)

1. Open **OrbDeck Designer → Devices**. Every configured OrbDeck companion has its own card. The view refreshes from Home Assistant every five seconds when open, except while using a selector or waiting for an action.
2. Review **Online**, **Unavailable**, **Connection unknown** or **Companion not loaded**. The actual firmware presentation (and scene layer) are shown only when the linked ESPHome diagnostics report them. A selected scene is not necessarily the scene currently visible: clock steps and notifications can overlay it.
3. Choose a saved **Widget scene**, then press **Activate scene**. Only this device is controlled. Press **Return to clock** to cancel normal scene rotation and return to the base clock without dismissing notifications.
4. Choose a saved rotation and click **Assign rotation**. This changes only the selected device. If its effective steps change, a previously enabled rotation restarts when at least two steps remain. A disabled device still needs **Start rotation**. **Stop rotation** also cancels a pending enable intent after a restart.
5. An offline device can have its rotation assignment changed, but display actions are unavailable. A missing/ambiguous native link does not guess another device; ambiguous matches disable all controls until the conflict is resolved. If status cannot be refreshed, controls are disabled until the next successful refresh. The existing HA entity controls remain available.
6. Use **ESPHome controls / diagnostics** to open the linked native device for brightness, clock face and diagnostic sensors, or **Companion settings** for the separate companion device. No native settings are duplicated here.

This tab uses the existing local Home Assistant connection, requires an administrator, and does not change the firmware or notification behavior.

## Scene rotation

A rotation is a reusable playlist, independent of the selected device.

1. Open **OrbDeck Designer → Rotation** and choose a saved playlist or **New rotation**. The selector starts empty and remembers the last saved selection while switching Designer tabs during the session. Unsaved changes retain the discard confirmation.
2. Name the playlist. Add Clock (base face) for 120 seconds, then a saved layout for 30 seconds.
3. Add more steps if desired. From beta.3, drag the grip beside a step number onto another row to move that complete step to its new position, keeping its scene and duration; neighboring steps shift accordingly. Holding the grip near a page edge scrolls longer lists. The up/down buttons also work with the keyboard. Click **Save rotation** when ready.
4. In **OrbDeck Designer → Devices** (from beta.2), choose the playlist on the desired card, click **Assign rotation**, then **Start rotation**. Alternatively choose it under **Rotation** and enable **Scene rotation** on the companion device page.

At least two steps are required. Up to 40 steps are supported, each lasting 5–3600 seconds. A rotation repeats; each device can select its own playlist. Editing or assigning different effective steps restarts affected previously enabled rotations from the first matching step after the save. Disabled rotations stay disabled. If the device is unavailable or the initial delivery fails, the new valid intent is pending until the next successful heartbeat. A playlist with fewer than two steps disables rotation. An interrupted save does not reactivate the changed playlist using stale activation state; if an interruption prevents rebinding the new epoch, manually start it again. Rename does not change scene references. Manual scene activation or Return to clock stops rotation. A temporary notification does not stop it.

Rotation enable state is retained across HA restart. Once the device is available, the playlist checks steps starting from the first; it does not resume a saved elapsed time. If the device remains disconnected, the switch may show a pending state. A playlist with fewer than two valid steps cannot start.

### Conditional rotation steps (from beta.4)

Use a condition to skip a scene when its information is not useful, without editing the playlist or creating an automation.

1. In **OrbDeck Designer → Rotation**, choose a saved playlist and click **Add condition** beside the desired step (clock steps are supported too).
2. Choose **State** or **Numeric state**, select a **Condition entity**, and optionally choose a scalar **Attribute**. The current state or attribute is shown below the settings.
3. For **State**, choose **Is** or **Is not** and type the expected text, for example `on` or `printing`. Comparisons are exact and case-sensitive. Boolean attributes use `True` or `False`; for numeric attributes prefer Numeric state.
4. For **Numeric state**, choose one or both limits. Each limit can be unset, a fixed number, or another entity's current numeric state. **Above** and **Below** are strict by default; enable **Include equality** to preserve greater/less-than-or-equal comparisons. Enter values in the actual units; there is no unit conversion. For example, show an air-quality scene above 1000 ppm, or between two configurable HA helper values.
5. Click **Done** to collapse the condition, or click its summary to edit it. Save the playlist. Previously enabled devices restart with the new valid steps. Dragging, duplicating or exporting a step keeps its condition. **Remove condition** makes that step unconditional again after saving.

There is one optional condition per step. If several checks must be combined, use a Home Assistant helper or template binary sensor and select its state here. Missing, unknown and unavailable entities or attributes never match, including Is not. Numeric comparisons also skip nonnumeric states and unavailable dynamic limits. Only scalar attributes are supported; there is no template evaluation. Existing steps without a condition always match. Each new step is checked before it starts, including after a restart. A step that is already displayed finishes its configured duration even if its condition changes. Skipped steps consume no duration.

If no step matches, the normal presentation returns to the base clock without dismissing notifications. The rotation remains enabled; **Devices** shows **Waiting for conditions** and the native rotation switch has the `rotation_waiting` attribute. HA checks the playlist again after five seconds, starting from the next candidate in its original order, and resumes automatically once a step matches. **Stop rotation** still cancels it. Existing behavior on ESPHome delivery failures or unavailable actions is unchanged. At least two saved steps are required, even if only one matches. If all steps are unconditional, the behavior is unchanged.

**Downgrading:** beta.4 understands only the original simple comparisons; earlier companions may ignore conditions. Stop affected rotations and remove incompatible conditions or restore a Home Assistant backup from the target version. Keep a version-3 backup of extended conditions for later reimport into beta.5 or newer.

## Home Assistant automations

Most users can use the visual automation editor. Open **Settings → Automations & scenes**, create an automation, select a trigger and add the desired action. Use the actual device or entity picker rather than copying entity IDs from another installation.

### Show a temporary message

For a completed print:

1. Choose the printer's completion event as your trigger.
2. Add **OrbDeck: Show notification**, select your companion device and enter a Notification ID such as printer_finished.
3. Choose Text message, enter PRINT COMPLETE, pick a color, set Duration to 60 seconds and Priority to Normal.
4. Save and test.

For a temporary saved layout, choose Widget scene instead and select it from the dropdown. Leave text fields unused. Short messages are centered across the displays; messages longer than five glyphs scroll automatically, up to 32 characters.

Notification IDs are unique per device, 1–64 letters, digits, dots, underscores or hyphens. Reusing an ID replaces it and restarts its timer. Duration is 0–86400 seconds; zero stays until dismissed or HA restarts. Up to 16 IDs can be active. Priorities are Low, Normal, High and Critical; newest wins ties. Hidden notifications continue to expire. When no notification remains, the normal presentation returns without stopping rotation. Use **OrbDeck: Dismiss notification** with the same ID, or **Dismiss all notifications**. Notifications are not stored across HA restart. If HA stops renewing the presentation, the firmware lease expires within 30 seconds. Local physical dismissal hides the current presentation, not the HA queue.

### Display a scene or control rotation

Add a standard Select: Select option action, choose the companion's Widget scene entity and a saved scene name. Use the Activate scene button action to show an already selected layout, or Return to clock to stop it. To start or stop a playlist, use Switch: Turn on/off with its Scene rotation entity. Assign the rotation first.

### Optional YAML examples

The visual editor is sufficient. If you prefer YAML, replace the example device/entity identifiers with your own values. For text notifications, templates are supported in YAML mode.

```yaml
action: orbdeck.show_notification
data:
  device_id: YOUR_ORBDECK_COMPANION_DEVICE_ID
  notification_id: printer_finished
  content_type: text
  message: "PRINT COMPLETE"
  color: [103, 232, 120]
  duration: 60
  priority: normal
```

```yaml
action: select.select_option
target:
  entity_id: select.your_orbdeck_widget_scene
data:
  option: Office
```

The native firmware actions are for advanced control. Use the companion actions for ordinary notifications and scenes so priorities and rotation remain coordinated.

## Reusable API data sources

A web API is an address that returns data in a machine-readable format. Use a Data Source when the information is not already a Home Assistant entity. Each field creates a sensor that you can use in widgets and automations. Prefer existing HA integrations for local devices. The Data Sources selector starts empty, just like Rotation. Select a saved source or click **New source**; the chosen source remains selected when you switch Designer tabs during the session. Unsaved edits still require confirmation before they are discarded.

### Example: display a repository's star count

1. Open **OrbDeck Designer → Data Sources** and select New source.
2. Give it a name such as OrbDeck stars. Enter `https://api.github.com/repos/LeDomme/OrbDeck`, choose JSON and set an interval of at least 300 seconds.
3. Expand a sensor field, name it Stars, choose Number and enter the path `stargazers_count`.
4. Click Test API. If the server responds successfully, the returned number should be shown.
5. Click Save source, then reload the Data Sources view to see the registered sensor entity.
6. In Scenes, select that sensor for a Sensor or Large value widget.

The public example endpoint is provided by GitHub and may be unavailable or rate-limited. JSON paths can contain nested names and array indices, such as `current.temperature_2m` or `items[0].count`. Plain text or a scalar root uses an empty path. A Number field requires a valid finite number. A Text field is limited to 255 HA-state characters; the widget applies its own display limit.

### Source settings and safety

Use up to 16 sources, 16 fields per source and an interval of 60–86400 seconds. Each source shares one request across its fields. Missing or invalid values mark the affected sensors unavailable until recovery. Rename fields without deleting them to keep their identity. Deleting a source or field removes its sensors; duplication does not copy saved HTTP credentials.

Advanced HTTP headers can be configured for HTTPS sources with Keep, Replace or Clear. Changing the origin requires clearing or replacing the headers. Credentials are stored in HA private storage, not an encrypted vault; protect backups. Never put credentials in the URL or map sensitive response values to sensors. Sensor states and Recorder history may be visible to others. Header-echo filtering is best effort, not a general secret detector; never select fields containing credentials or other sensitive values. Do not publish headers or raw responses.

Public HTTP(S) GET endpoints on standard ports are supported; private/local destinations, redirects, proxy settings and embedded credentials are blocked. Local APIs should use native HA integrations or REST sensors. Remove any existing unsupported local-address API sources before upgrading. The destination checks are an application-level safeguard, not a replacement for network egress controls. The request has a 10-second timeout and 256 KiB response limit; only UTF-8 JSON/plain text and uncompressed responses are supported. Test API displays discovered scalar paths and selected values, not the entire response.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| No device during setup | Native ESPHome integration online and firmware actions present |
| Designer missing/blank | Restart HA, use an admin account and refresh the browser |
| NO DATA | Correct entity selected and available; calendar/weather source supports selected view |
| STALE | Connection to HA, entity state and delivery; regular widget data expires after 60 seconds without updates |
| Graph missing history | Recorder records the entity, enough samples and correct history window |
| Scene saved but not shown | Activate it on the companion device; preview alone does not activate |
| Notification doesn't appear | Correct companion device, valid content, compatible firmware and priority |
| Rotation not running | Assign a playlist, at least two valid steps, device online, enable switch |
| Save conflict | Reload, review and reapply changes |
| Device link missing | Connect ESPHome and reload the companion |

For firmware problems see [installation troubleshooting](device-builder.md#troubleshooting). For deeper diagnostics see [developer guide](development.md). Do not share real credentials or private logs.

## Manual installation (fallback)

If Marketplace is unavailable, obtain the matching published release, copy the complete `custom_components/orbdeck` directory into your Home Assistant configuration directory under `custom_components/orbdeck`, and restart HA. Follow the normal integration setup above. This is not the recommended first installation method.

## Updates and migration

Back up HA before upgrading. Use matching published stable releases, retain the native ESPHome credentials and device name, and verify your existing scenes and rotations before removing old entries. The firmware and companion are separate; an integration-only fix need not reflash the device. Older firmware may display simplified widgets or lack newer actions. Existing storage migration has host regression coverage; independent two-device operation, compatible USB recovery and OTA have been accepted on existing devices. Fresh HA onboarding, physical legacy multi-device migration and final endurance have not separately been verified. See the [firmware update guide](device-builder.md#future-updates).
