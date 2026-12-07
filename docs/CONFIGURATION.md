# Configuration

All integration settings are available from **Settings > Devices & services > Blink Plus > Configure**. Credentials and verification codes are entered during setup or reauthentication. Options changes reload the entry and may interrupt active playback.

## Polling and live video

- **Polling interval:** 300 seconds by default; range 30-3600. Controls refresh state after commands; motion otherwise follows polling (see [Motion sensors](#motion-sensors)). Polling reads Blink's cloud and does not ask the Sync Module for anything (see [Sync Module load](#sync-module-load)).
- **Read the USB clip list every N minutes:** 0 (never) by default; range 0-1440. Only matters for a Sync Module 2 with a USB drive.
- **Live view enabled:** on by default. Disable to prevent new live streams and local recordings.
- **Maximum live duration:** 120 seconds; range 15-300.
- **Reconnect cooldown:** 30 seconds; range 5-300. Applies after a session reaches its time limit, fails, or is ended by the camera, so a player that keeps reconnecting cannot wake the camera repeatedly. Closing live view normally does not start the cooldown.

## USB clip archive

Without a Blink plan, clips are only saved to the USB drive of a Sync Module 2. The archive copies them into a folder Home Assistant may write to, for example a network share mounted under `/media`:

```
<folder>/<camera>/<YYYY-MM-DD>/<camera>_<YYYY-MM-DD_HH-MM-SS>.mp4
```

- **USB clip archive folder:** empty (off) by default. An absolute path inside a media folder or `allowlist_external_dirs`.
- **Archive every N minutes:** 60 by default; 0 runs it only through `blink_plus.archive_clips`. The first run starts two minutes after Home Assistant.
- **Archive clips from the last N hours:** 24 by default; range 1-720.
- **Delete archived USB clips older than N days:** 0 (never) by default.

A run reads the drive's clip list, then copies each new clip: the module uploads it to Blink's cloud on request and the file is downloaded from there. A clip that is already in the folder under its name is recognised and not copied again. A clip whose copy fails is retried in the next runs and skipped after three. Each run copies at most 50 clips, one at a time with a pause in between, never while a live view of the account is starting or open (it stops and the next run carries on). The memory of what was copied is kept per folder.

**Deleting from the drive** is permanent: the clip is also gone from the Blink app. After every complete run (not paused, nothing left over), clips older than N days are deleted, but only if they are provably archived: copied to this folder or found there by name, the file exists and it is at least 50 KB. A clip whose copy failed, or that the archive does not know, stays on the drive. Keep the archive itself longer than N days. `blink_plus.delete_usb_clips` does the same on demand, with `dry_run: true` to see first what would be deleted:

```yaml
action: blink_plus.delete_usb_clips
data:
  older_than_days: 30
  dry_run: true
```

It returns `deleted` (or, in a dry run, what would be), `skipped` with the reason for each clip, `errors` and `remaining`. `blink_plus.archive_clips` and `blink_plus.delete_usb_clips` can only be called by an administrator. The **Last archived clip** sensor (device *Blink Plus clip archive*) shows when the last clip was saved, with `saved_total`, `saved_last_run`, `last_result`, `last_error`, `deleted_last_run`, `deleted_total` and `last_delete_error`.

## Sync Module load

A Sync Module works on one request at a time. While it is busy, the Blink app shows "system busy" and live view can fail. Blink Plus keeps its polling away from the module:

| On every poll, blinkpy would | Blink Plus instead |
|---|---|
| Ask the module for the network state (armed, online) | Takes it from Blink's overview, which the same poll already loads |
| Ask a Sync Module 2 for its USB clip list, which makes the module scan the drive | Asks only every N minutes as configured; never with the default 0 |
| Make the module upload every new USB clip to the cloud | Never |
| Ask every outdoor camera for its signals (calibrated temperature) | At most once an hour per camera |

No poll runs while a camera of the account is starting or showing a live view.

These replacements apply only to Blink Plus's own connection; the built-in Blink integration is not affected. blinkpy ships with Home Assistant, so an update can change it. If a replaced method is missing, Blink Plus logs a warning and keeps blinkpy's behaviour for that part. Diagnostics list which reductions are active (`blinkpy_load_reductions`).

## Local recording

- **Recording duration:** 30 seconds; range 15-60. Maximum live duration must allow the recording plus 10 seconds for startup.
- **Recording directory:** empty by default, selecting the first configured HA media directory with a `blink_plus` subdirectory. A custom path must be permitted by HA's allowed-directory rules. Grant additional directory access in HA configuration only if needed.

Local files persist across reloads and restarts. Manage disk space and retention yourself. Successful completion updates the camera's `last_local_recording` attribute and emits `blink_plus_recording_completed`. Cloud browsing does not list these files; use HA's local media browser for directories exposed there.

## Cloud media

- **Cloud browsing enabled:** on by default.
- **History window:** 30 days; range 1-90.
- **Maximum listed clips:** 1000; range 50-5000.
- **Catalogue refresh interval:** 60 seconds; range 15-600. This controls catalogue reuse when browsing, rather than continuously downloading clips.
- **Temporary cache:** 128 MiB; range 16-1024. Full clip downloads are cached privately so HA can support seeking. Size limits apply; oversized clips may be rejected. Cache files are removed when the entry unloads.

These settings do not change Blink cloud retention or subscription entitlement. No recordings are downloaded until requested by a player.

## Pan/tilt mount

Select only cameras with a compatible mount; the default list is empty. Selection exposes left, right, up, down, and home buttons.

- Pan step: 15 by default; range 1-45.
- Tilt step: 10 by default; range 1-30.
- Invert pan: on by default.
- Invert tilt: off by default.

A mount command uses a live connection. This feature does not turn a fixed camera into a motorized camera.

## Entity availability

Temperature is reported in Fahrenheit by Blink and converted by HA. Voltage readings are converted from hundredths of a volt. Battery bars and Sync Module bars remain raw reported scales, not invented percentages. Missing values do not create fabricated sensor readings. Additional supported sensors can appear after later polls.

Network arming and camera motion detection are separate switches. A camera can have detection disabled while its network remains armed.

**Alarm panel per Blink system** (off by default) adds an alarm panel (`alarm_control_panel.<system>`, arm away / disarm) next to each system's **Armed** switch, for alarm cards, HomeKit and automations written for the built-in Blink integration. It does the same as the switch. Turning the option off removes the panels again.

## Automation examples

Replace these illustrative entity IDs with the ones created on your system.

```yaml
actions:
  - action: button.press
    target:
      entity_id: button.example_camera_take_snapshot
```

```yaml
actions:
  - action: button.press
    target:
      entity_id: button.example_camera_record_local_clip
```

```yaml
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.example_network_armed
```

Use HA's automation UI to choose actual entities and triggers. Motion is polled, so a Motion sensor turns on up to one polling interval after the event; assess suitability before relying on it for time-sensitive automations.

## Actions

These act on Blink Plus camera entities (target `entity_id: camera.…`).

| Action | What it does |
|---|---|
| `blink_plus.trigger_camera` | Takes a new snapshot, like the **Take snapshot** button: wakes the camera and waits until Blink has published the picture. |
| `blink_plus.start_live_view` | Opens the camera's live view and keeps it open for `seconds` (default 60, at most the maximum live session), so a player or `play_audio` finds it streaming. Calling it again extends the time. Returns `state` (`idle`, `starting`, `streaming`), `holding`, `seconds` left, `cooldown_s` and `last_error`. A camera in cooldown is not touched. |
| `blink_plus.stop_live_view` | Ends what `start_live_view` keeps open and closes the camera's live session. |
| `blink_plus.play_audio` | Plays an audio file (`file_path`, any format PyAV reads: MP3, WAV, M4A …, at most 8 MB, the first 60 seconds) through the camera speaker. The live view must be open; if it is still starting, the action waits up to 20 seconds for it. The file must be in a folder Home Assistant allows (a media folder or `allowlist_external_dirs`). |

While a camera's live view is open, its camera image (the still that dashboards, `camera.snapshot`, image analysis and wall displays fetch) is a frame of the live view, at most one second old, instead of Blink's last stored still. The image never starts a live view; without one it stays Blink's still.

Each camera entity has a `live_view_state` attribute (`idle`, `starting`, `streaming`) and `live_view_last_error`, so a script can wait for the live view:

```yaml
sequence:
  - action: blink_plus.start_live_view
    target:
      entity_id: camera.front_door
    data:
      seconds: 75
  - wait_template: "{{ state_attr('camera.front_door', 'live_view_state') == 'streaming' }}"
    timeout: 40
    continue_on_timeout: false
  - action: blink_plus.play_audio
    target:
      entity_id: camera.front_door
    data:
      file_path: /media/sounds/be_right_there.mp3
  - action: blink_plus.stop_live_view
    target:
      entity_id: camera.front_door
```

### Thumbnail time

Each camera entity also has a `thumbnail_time` attribute: when Blink took the camera's current still (UTC, ISO 8601), read from the `ts=` of Blink's thumbnail URL. The URL itself is not reported, since it holds account, network and camera ids. After a motion, an automation can wait until the still is newer than the motion before it saves or analyses the camera image:

```yaml
  - wait_template: >-
      {{ as_timestamp(state_attr('camera.front_door', 'thumbnail_time'), 0)
         >= as_timestamp(trigger.to_state.last_changed) - 5 }}
    timeout: "00:01:00"
    continue_on_timeout: true
```

## Two-way talk

Talk uses the existing Live view option and camera entity. Open live video before posting audio. No new account login, entity or talk-specific option is required when updating from 0.1.x.

A compatible client captures the microphone and streams AAC-LC, 16 kHz mono, in ADTS frames to POST /api/blink_plus/talk/{entity_id}, with HA authentication and camera control permission. One talker is accepted per camera and each request is limited to 60 seconds. Browser microphone access requires HTTPS or trusted localhost.

See the [complete talk guide](TWO_WAY_TALK.md) for upgrade steps, a command-line example, status codes, client lifecycle and tested camera scope.


## Native HA microphone button

Register /blink_plus/frontend/blink-plus-ptt.js?v=1.5.0 as a JavaScript module resource, then add a custom:blink-plus-ptt element with your camera entity. The [native PTT guide](NATIVE_PTT.md) provides a complete live camera example.

The element uses your authenticated HA session and camera control permission. The integration encodes microphone audio using HA's existing media libraries. Browser capture requires HTTPS or trusted localhost. Hold to speak, release to stop, and wait for stopping to finish before pressing again.


### Sidebar page

**Show the Blink Plus page in the sidebar** (on by default) adds a page listing every camera with live view on request and its controls. Switch it off to remove the page; the Blink Plus camera card stays available for your own dashboards. See the [dashboard guide](DASHBOARD.md).

### Motion sensors

Each camera's **Motion** binary sensor turns on when Blink lists a newer clip for that camera, and off again two minutes later. Blink Plus reads Blink's list of the last 30 minutes of clips at every poll and after every command (a snapshot, a switch), so a clip that Blink lists late still counts.

- The sensor follows recorded clips. Motion that records nothing (system disarmed, the camera's motion detection off, the camera inside its retrigger time) does not turn it on.
- It turns on at the first poll or command after Blink lists the clip. With the default 300-second polling interval that is up to five minutes after the event; a shorter interval shortens the delay.
- Clips already listed when Home Assistant starts are not reported as new motion.
- **Without a Blink plan**, clips are only saved to a Sync Module's USB drive and Blink's cloud list stays empty. Set **Read the USB clip list every N minutes** above 0 (for example 2): the Motion sensor then also turns on when the USB clip list shows a newer clip for the camera. It turns on at the first poll after the list was read, so with 2 minutes it is up to about two minutes plus one polling interval after the event. Clips already on the drive when Home Assistant starts are not reported. Each read makes the module scan the drive, see [Sync Module load](#sync-module-load).

### Camera lighting

Two camera models get a light entity automatically:

| Camera | Product type | Entity |
|--------|--------------|--------|
| Blink Wired Floodlight | `superior` | **Floodlight** |
| Blink Mini 2 | `hawk` | **Spotlight** |

Both are on/off only. Other models do not get this entity. Battery floodlight
accessories, brightness and the lamp's timer settings are not exposed.

**State.** From 1.0.2 the entity shows the lamp state Blink reports for the
camera, so it also follows changes Home Assistant did not make:

- The lamp's own timer switching it off. A manually switched lamp turns itself
  off after the duration set in the Blink app, unless that is set to stay on.
- Motion lighting, and switching it in the Blink app.

Blink Plus reads the state when it starts, on every poll (the polling interval
option), about 6 and 26 seconds after a command, and every 30 seconds while the lamp
is on, for up to 10 minutes. A lamp switched on outside Home Assistant is
therefore noticed at the next poll, not instantly. If Blink's report cannot be
read, the entity keeps the last accepted command and is marked as an assumed
state until a report arrives.

**During live view.** Blink refuses its normal lights request while a live view
is open on the camera. From 1.1.2, when the live view is Blink Plus's own (a
dashboard card, the sidebar page, or any Home Assistant player), the lamp is
switched on the live session instead, as the Blink app does, and the camera
confirms it at once. While that session is open the entity also follows the
lamp instantly. A live view held by the Blink app, or a recording in progress,
still makes Blink answer busy; try again afterwards.

Floodlight added in 1.0.1; reported state and the Mini 2 spotlight in 1.0.2.
Example automation action:

```yaml
action: light.turn_on
target:
  entity_id: light.driveway_floodlight
```

### Login renewal

There is nothing to configure. Blink Plus stores the tokens Blink returns at
sign-in, together with the registered hardware ID; it never stores the password
or verification code. From 1.0.1 it renews the token itself when Home Assistant
starts and shortly before the token expires.

- Blink refuses the token (HTTP 400 or 401): Home Assistant shows
  **Reauthenticate**. Sign in again; the hardware ID is kept.
- Blink is unreachable, times out, throttles or returns a server error: the
  entry retries on its own and no sign-in is requested. Entities are unavailable
  until Blink answers again.

An entry that holds no refresh token (not produced by current sign-ins) uses
blinkpy's own startup instead, as earlier versions did.
