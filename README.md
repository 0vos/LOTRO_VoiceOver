# LOTRO VoiceOver — Offline Voiceover Plugin for The Lord of the Rings Online

[中文文档 (README_CN.md)](./README_CN.md)

An **offline** voiceover companion & official Lua plugin for **The Lord of the Rings Online (LOTRO)** covering **49,596** voiced NPC `/say` lines across the game:

- **All 717 `Instance:` quests** (Epic Story solo instances, fellowship instances, and story dramas)
- **Full-game expansion**: Epic `Interlude:`, `Prologue:`, `Foreword:`, `Book/Chapter` open-world dialogues, `Mission:`, `Raid:`, `Skirmish:`, seasonal festival instances (e.g., *Yule: The Battle at Frostbluff*), and world NPC `/say` lines
- **100% offline**: Zero cloud TTS calls, zero `.dat` extraction on end-user machines, zero external `ffmpeg`/`ffplay` needed on Windows (native `winmm.dll` MCI playback with Windows MediaPlayer fallback)
- **Dual-Channel Capture**: Works via the official LOTRO Lua plugin (`VoiceOver`) **and/or** LOTRO's built-in `/chatlog on` live watcher
- **Dual-Layer Official-VO Guard**: Never talks over official in-game voice acting
  - **Layer 1**: 2,823-line official-VO blacklist + in-game `/vo blacklist` (or HUD `HasVO` button) one-click learning
  - **Layer 2 (Optional)**: Live audio loopback VAD gate (`pyaudiowpatch` on Windows / BlackHole + `sounddevice` on macOS)
- **Loudness Normalized**: All 49,694 clips losslessly normalized to `92.0 dB` (`~ -16 LUFS`) via `mp3gain` (CBR 32 kbps mono 24 kHz)

## Repository Structure

```text
LOTRO_VoiceOver/
├── Plugins/LotroVO/
│   ├── VoiceOver.plugin              # LOTRO Lua plugin descriptor
│   └── VoiceOver/Main.lua            # Official Turbine Lua bridge + HUD
├── companion/
│   ├── lotro_vo_bridge.py          # Cross-platform dual-channel audio companion
│   └── official_vo_blacklist.json     # 2,823 known official-VO lines
├── voice_pack/
│   ├── VOICE_PACK_INDEX.json          # 49,596 normalized dialogue -> clip mappings
│   └── (*.mp3 — download from Releases)
├── 0_Build_Portable_Runtime.bat       # Optional: bundles portable Python 3.12 (AMD64/ARM64)
├── 1_Install_Plugin.bat               # One-click plugin install + silent auto-start
├── 2_Start_VoiceOver.bat              # Foreground console mode (live debug logs)
├── 3_Disable_AutoStart.bat            # Remove Windows Registry auto-start
└── 4_Test_Audio.bat                   # Standalone audio playback test
```

## Quick Start (Windows)

1. **Download the Voice Pack**
   - Grab the latest `voice_pack.zip` (~950 MB, 49,694 `.mp3` clips) from this repository's **Releases** page and extract all `.mp3` files into `LOTRO_VoiceOver/voice_pack/`.
   - Place the `LOTRO_VoiceOver` folder in a permanent path (e.g., `D:\LOTRO_VoiceOver\`, avoiding Desktop).
2. **Portable Python (if Python 3 is not installed)**
   - Double-click `0_Build_Portable_Runtime.bat` to fetch the official ~10 MB embeddable Python 3.12 runtime into `.\runtime\python\`.
3. **Install & Start (One-Time Setup)**
   - Double-click `1_Install_Plugin.bat`. It installs the Lua plugin into `Documents\The Lord of the Rings Online\Plugins\LotroVO\`, registers silent Windows startup, and starts the background companion immediately.
4. **Enable in LOTRO**
   - Open **Manage Plugins** -> click the green Refresh button -> select `VoiceOver` -> click **Load** -> set *Automatically Load For* to **All Characters**.
   - *(Recommended for full coverage including chat-only NPC lines)* Type `/chatlog on` in-game chat.
   - Type `/vo test` in chat to verify playback!

## In-Game Commands

| Command | Action |
| :--- | :--- |
| `/vo test` | Play a test clip to verify audio output |
| `/vo on` / `/vo off` | Enable or pause voiceover playback |
| `/vo vol 80` | Set volume (`0`–`100`) |
| `/vo stop` | Immediately stop the current clip |
| `/vo blacklist` | Stop & permanently add the last line to the official-VO blacklist |
| `/vo ui` | Toggle the compact in-game HUD bar |

## Troubleshooting

- **Check live status**: Open `companion\lotro_vo.log` (the banner should show `49596 clips ready`), or run `2_Start_VoiceOver.bat` for a live console window.
- **Standalone audio test**: Run `4_Test_Audio.bat` outside the game.
- **Disable auto-start**: Double-click `3_Disable_AutoStart.bat`.

## Disclaimer

This is an unofficial fan-made accessibility & immersion plugin. *The Lord of the Rings Online* and all related names, scripts, and trademarks belong to Standing Stone Games and Middle-earth Enterprises. The plugin code in this repository is licensed under the MIT License.
