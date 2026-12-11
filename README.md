<p>
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="assets/hero-dark-narrow.svg">
  <source media="(max-width: 600px)" srcset="assets/hero-light-narrow.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark-wide.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/hero-light-wide.svg">
  <img alt="emmzde — personal software archive. software / systems / internals" src="assets/hero-dark-narrow.svg">
</picture>
</p>

I build software I want to exist. Mostly native apps that keep their data on the device, show how they arrive at a result, and don't ask for an account first. I like knowing what happens underneath: how the data is stored, what a file format really looks like, which code path runs before anything appears on screen.

<samp><a href="#index">index</a> · <a href="#upstream">upstream</a> · <a href="#toolbox">toolbox</a> · <a href="https://t.me/hiraethsry">telegram</a></samp>

## index

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="assets/index-dark-narrow.svg">
  <source media="(max-width: 600px)" srcset="assets/index-light-narrow.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/index-dark-wide.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/index-light-wide.svg">
  <img alt="Archive index: 001 GiveMeJob, 002 Kento, 003 Initial D: Extreme Stage RUS, 004 TrackJudge, 005 call-you-bot, plus upstream pull requests to anilibria-app and postcards-markup-tool" src="assets/index-dark-narrow.svg">
</picture>

### 001 · [GiveMeJob](https://github.com/emmzde/GiveMeJob)

<samp>windows desktop · rust · tauri 2 · react · sqlite fts5</samp>

Offline job search with matching you can read. The app ships with a frozen catalog of 78,719 vacancies and searches it locally through SQLite FTS5: no backend, no sign-up. Profiles and the shortlist stay on the machine.

- **Explainable matching.** Scores are deterministic and split into skills, role, seniority, location and salary. Fields a vacancy doesn't specify drop out, and their weight goes to the rest.
- **Narrow IPC surface.** The React UI never touches the database. It calls typed Tauri commands, and Rust validates every request.
- **Emmy, optional.** A tool-calling assistant that uses the same local search, compare and match functions as the UI. Shortlist changes need confirmation, keys live in Windows Credential Manager, and providers range from OpenRouter, Groq and Gemini to a local Ollama or LM Studio.
- **Reproducible data.** A Python pipeline exports the catalog from PostgreSQL to SQLite deterministically. CI runs the Rust, TypeScript and Python suites and fails on Clippy warnings.

<img src="assets/givemejob.webp" alt="GiveMeJob: vacancy list on the left, match breakdown with a score gauge and per-factor bars on the right">

<samp><a href="https://github.com/emmzde/GiveMeJob">source</a> · <a href="https://github.com/emmzde/GiveMeJob/releases/latest">latest release</a> · installer and portable zip, unsigned</samp>

### 002 · [Kento](https://github.com/emmzde/Kento)

<samp>android · kotlin · jetpack compose · room · ndk</samp>

An Android client for language models with no server of its own. It talks to the provider's API directly with your key, which is encrypted with an Android Keystore key, and keeps chats, attachments and memory in a local Room database. The interface is OLED black and stays out of the way.

- **Streaming** over SSE with Markdown, code, tables and LaTeX. Reasoning models show their thinking live; the reasoning level is set per model from what the provider's catalogue publishes.
- **Web search as a tool.** The model decides when to search and which pages to read: Tavily, Brave, Serper or Exa with a key, DuckDuckGo Lite without one. Sources are linked under the answer.
- **Memory.** Long chats are folded into background summaries so the prompt prefix stays cacheable, and a separate model keeps a dossier of facts that the assistant can query with `memory_search`.
- **On-device media.** OCR with Tesseract and speech recognition with whisper.cpp, built through the NDK. Both work offline.
- **One-file backup** of chats, attachments, dossier and settings.

<img src="assets/kento.webp" alt="Kento screens: welcome, chat with visible reasoning, web search settings, settings">

<samp><a href="https://github.com/emmzde/Kento">source</a> · <a href="https://github.com/emmzde/Kento/releases/latest">latest release</a> · debug-signed apk, android 8.0+</samp>

### 003 · [Initial D: Extreme Stage — RUS](https://github.com/emmzde/Initial-D-Extreme-Stage-RUS)

<samp>ps3 · localization · python · xdelta3 · rpcs3 / cfw</samp>

A fan translation of the Japanese PS3 release (BLJM60055) into Russian, shipped as xdelta patches that contain no game files. The translation was half the job. The other half was a Python build pipeline that takes the game apart and puts it back together:

- reads and rebuilds the AFS archives, KMRS text tables and the game's bitmap fonts, now with Cyrillic glyphs;
- lays out 3,525 story lines inside the original speech balloons, with hooks in the EBOOT's PowerPC dialogue renderer;
- moves strings that no longer fit into a new read-only ELF segment, then wraps the result as a fake-signed SELF for RPCS3 and CFW consoles;
- redraws the intro credits inside the Sofdec video stream and re-letters UI textures in place;
- runs a separate QA audit before every build: byte limits, line widths, glyph coverage, archive and ELF structure.

<img src="assets/initial-d.webp" alt="Initial D: Extreme Stage in Russian: re-lettered course select screen and a story scene with a Cyrillic speech balloon">

<samp><a href="https://github.com/emmzde/Initial-D-Extreme-Stage-RUS">source</a> · <a href="https://github.com/emmzde/Initial-D-Extreme-Stage-RUS/releases/latest">release</a> · installer checks sha-256 of every file and keeps backups</samp>

### also in the archive

**[TrackJudge](https://github.com/emmzde/track-judge)** &nbsp;<samp>windows · python · numpy / scipy · react</samp><br>
Downloads up to five uploads of the same track with yt-dlp, ranks them by spectral evidence (STFT cutoff, bitrate, high-frequency structure, stereo correlation) and keeps the strongest source without re-encoding. Every candidate's spectrogram stays on screen, so the ranking can be checked rather than trusted.

**[call-you-bot](https://github.com/emmzde/call-you-bot)** &nbsp;<samp>python · aiogram · sqlite · docker</samp><br>
A Telegram bot that sends group mentions to private messages with a button back to the exact message. It started as a trial project for a fandub team. Notifications are written to SQLite before they're sent, so a restart loses nothing; retries respect Telegram's 429s; the container runs without root and without open ports.

## upstream

Merged pull requests in projects I don't maintain.

**[anilibria/anilibria-app](https://github.com/anilibria/anilibria-app)** · Android client for AniLibria
- [#299](https://github.com/anilibria/anilibria-app/pull/299) restore playback speed after the player is recreated: the speed was saved, but never applied to the new ExoPlayer
- [#302](https://github.com/anilibria/anilibria-app/pull/302) let debug builds run without private release-signing keys

**[sysblok/postcards-markup-tool](https://github.com/sysblok/postcards-markup-tool)** · Django and TypeScript tool for digitizing and transcribing postcards
- [#395](https://github.com/sysblok/postcards-markup-tool/pull/395) close user-list endpoints that exposed account data to anonymous and regular users, with a regression test
- [#396](https://github.com/sysblok/postcards-markup-tool/pull/396), [#397](https://github.com/sysblok/postcards-markup-tool/pull/397) transcription languages in profiles and user statistics, without an N+1 query
- [#398](https://github.com/sysblok/postcards-markup-tool/pull/398) city directory for moderators; a rename and its history record are written in one transaction
- [#413](https://github.com/sysblok/postcards-markup-tool/pull/413) postcard statistics for a date range (open)

## toolbox

Only what the projects above actually use.

| area | tools |
| :-- | :-- |
| <samp>native & desktop</samp> | Rust · Tauri 2 · React + TypeScript · pywebview / WebView2 |
| <samp>mobile</samp> | Kotlin · Jetpack Compose · Room · DataStore · WorkManager · NDK / JNI |
| <samp>automation</samp> | Python · asyncio / aiogram · yt-dlp · FFmpeg |
| <samp>data & storage</samp> | SQLite + FTS5 · Room migrations · PostgreSQL → SQLite export · Django REST Framework |
| <samp>formats & internals</samp> | ELF / SELF · AFS archives · DDS textures · bitmap fonts · xdelta3 / VCDIFF |
| <samp>delivery</samp> | GitHub Actions · Docker · NSIS · Inno Setup · PyInstaller · SHA-256 checksums |

<br>

<samp><a href="https://github.com/emmzde">github</a> · <a href="https://t.me/hiraethsry">telegram</a> · <a href="https://github.com/emmzde?tab=repositories">projects</a></samp>

<sub>The index is rebuilt weekly from release data by <a href="https://github.com/emmzde/emmzde/blob/main/.github/workflows/index.yml">a small workflow</a>. Type: IBM Plex Mono, drawn as outlines.</sub>
