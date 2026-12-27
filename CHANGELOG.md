# Changelog

## 0.2.0 (unreleased)

### Audiobookshelf 3
- Connect with an API key. Audiobookshelf 3.0 removed the login tokens the
  plugin relied on, so password login only works on version 2 servers; on
  version 3 the form now says an API key is needed.
- When the server rejects the saved login, the plugin says to connect again
  instead of showing a bare HTTP 401.
- The logo loads from its new address on version 3.
- The settings page fills in the current server address, and connecting again
  keeps the chosen libraries.
- Listening progress is only saved once an item has really started, and progress
  that was waiting to be sent no longer overwrites newer progress on the server.

### Security
- Server-supplied text (titles, authors, episode names) is always shown as
  plain text, so markup in a title can't make the shell load remote content.
- The login token is no longer put in stream or cover URLs: mpv sends it as a
  request header (mpv publishes the playing URL over MPRIS), and covers load
  without it. It also stays out of log lines.
- Server addresses must be http:// or https://.
- Ids from the server are escaped as single URL path segments, and the cover
  cache uses sanitized file names.
- Server responses are read with size caps (64 MB for listings, 10 MB per
  cover, 1 MB for small replies) and an overall 60-second deadline that is
  checked as data trickles in, plus a hard 2-minute limit per backend call, so
  a misbehaving server can't exhaust memory or disk or hang the plugin.

### DankMaterialShell
- A DankMaterialShell version of the plugin in `dms/`, sharing the backend and
  player with the Omarchy one. Title and cover are published over MPRIS
  (mpv-mpris) for DMS's media widget and media keys.
- The DMS plugin is a daemon plus a bar widget: the player, new-episode poller
  and IPC handler run once, however many bars show the widget, and the IPC
  `toggle` opens the popout on the focused screen. Popout sizes come from DMS
  Theme tokens that exist since 1.6.0.

### Keyboard and polish
- Keyboard-first navigation, matching the FreshRSS plugin's keys where they
  overlap: `j`/`k` and Home/End to move through the list, Enter to play or open,
  `r`/`f` to toggle finished, `1`/`2`/`3` for Home/Books/Podcasts, Tab to switch
  type, `h`/`l` to skip 30s, `n`/`p` for chapters, `[`/`]` for speed, `c` for the
  chapter list, `/` or `a` to search, `q`/`R` to refresh, `z` for the pop-out
  window and `,` for settings.
- **Changed:** `r` now toggles finished (FreshRSS's "mark read"); refresh moved
  to `q` / `R`.
- Keyboard reference at the bottom of the settings page, which now scrolls;
  the header reads "Settings" once connected. Button tooltips show their keys.
- Esc in the pop-out window returns to the dropdown instead of leaving the
  window open.
- The refresh icon spins while the library reloads (click, `q` or `R`).
- DMS popout gets the same keys (all but `z`, which DMS has no window for),
  the keyboard reference in settings, key hints in tooltips, a spinning refresh
  button and one shared speed value. It takes focus from DMS's popout container
  right after opening; Esc with nothing to go back from still closes it.
- Fix: the two player layouts kept separate speed selections and could
  disagree; speed is now one shared value.

### Rebuild

Rebuilt after the first hands-on test on Omarchy.

- Library and player now live in one dropdown hosted by the bar icon, built on
  the shell's own `qs.Ui` kit and `qs.Commons` theme (fonts, colors, controls
  follow the Omarchy theme). Replaces the separate library window and the
  cross-entry-point singleton, which never instantiated for plugins loaded
  outside Quickshell's shell directory, so clicking an item didn't play.
- Home view: a large player (cover, seek, ±30s, play/pause, speed, chapters,
  show notes), or the Audiobookshelf logo when nothing is loaded, with search
  and Books / Podcasts underneath. Search spans both types.
- Podcast episodes: open a show to list its episodes; unplayed dots, per-show
  "N unplayed" counts, progress bars, collapsible show notes.
- Cover thumbnails for books, podcasts and Now Playing.
- Right-click to mark a book or episode finished / not finished (with tooltip).
- Pop-out to half the screen; home button and clickable title.
- Setup inside the dropdown; libraries are auto-detected at login, so
  books-only and podcasts-only servers work.
- Bar icon is a theme glyph (headphones); lights up for new episodes, dims when
  the server is unreachable.
- Tested against a real Audiobookshelf server: session start, stream playback
  in mpv, podcast episodes and covers, in daily use on Omarchy.

## 0.1.0 — initial release

- Browse books and podcasts in a single, searchable, type-filterable library
  window
- mpv playback control via JSON-IPC (play/pause, ±30s, seek, speed, chapter
  seek) — no shell exec
- Selecting a book/podcast in the library window sets shared player state,
  starts a real ABS playback session (`POST /api/items/<id>/play`), loads the
  resulting stream URL into mpv, seeks to saved progress once mpv confirms
  the file loaded, populates the now-playing popup's chapters, and opens the
  popup. Cross-entry-point state sharing (library window is a separate
  `panel` entryPoint from the bar widget, per `manifest.json`) uses
  Quickshell's own `pragma Singleton` mechanism — see `PlayerState.qml`.
  **The streaming URL/auth approach (auth token as a `?token=` query
  parameter) is unverified against a real Audiobookshelf server** — see
  README's Known Limitations.
- Progress sync to the Audiobookshelf server during playback, with a local
  retry queue for network blips that now drains automatically on every poll
  cycle (`flush-pending`, wired into `PollTimer.qml`)
- Background polling for new podcast episodes with jittered scheduling and
  desktop notifications; bar badge shows new-episode count
- Setup wizard: server URL, credentials, library selection; checks for mpv
  before allowing connection; skipped on restart once `config.json` already
  exists
- Middle-click on the bar icon toggles play/pause without opening the popup
- Credentials stored in the system keyring via `secret-tool`, never in a
  config file

### Known limitations in this release

- **`Quickshell.pluginDir`, used for every backend call, may not be a real
  Quickshell API.** Quickshell's own docs don't list it; several real
  Omarchy plugins compute a plugin-local directory a different way instead
  (`manifest.__sourceDir`, `Qt.resolvedUrl(".")`, or an `$HOME`-based
  path). If it's undefined at runtime, the plugin does nothing at all with
  no on-screen error. Verify this first on live load — see README's Known
  Limitations for the full explanation and workarounds.
- **The streaming URL/auth approach is unverified against a real
  Audiobookshelf server** — no task in this build has had a live
  Audiobookshelf server or Quickshell desktop to test against; see README's
  Known Limitations.
- **No sleep timer**, despite being an original design goal.
- **Podcast "new episode" detection diffs shows, not episodes.**
  `check_new_episodes` compares `/api/libraries/<id>/items` results, whose
  elements are podcast library items (shows), not individual episodes. In
  practice this means the notification/badge fires when you subscribe to a
  brand-new podcast, not when an already-subscribed show releases a new
  episode — a real gap against the intended "notify on new episodes"
  feature.
- **No way to select a specific podcast episode to play.**
  `PlayerState.playItem()` always starts playback of the library item itself
  with no episode selected, even though the backend already supports
  episode-level playback (`start_playback(..., episode_id)`). Selecting a
  podcast in the library window doesn't let you choose which episode to
  play.
