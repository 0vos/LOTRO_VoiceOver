# LOTRO VoiceOver — Offline Voiceover Plugin for The Lord of the Rings Online

[中文安装与使用指南 (README_CN.md)](./README_CN.md) · [GitHub Repository](https://github.com/0vos/LOTRO_VoiceOver)

A **100% offline** NPC overhead `/say` voiceover companion & Lua plugin for **The Lord of the Rings Online (LOTRO)** covering **49,596** lines across the entire game (all 717 `Instance:` quests, Epic `Interlude / Prologue / Book / Chapter` dialogues, `Mission`, `Raid`, `Skirmish`, seasonal festivals, and open-world NPCs).

- **Zero external audio tools**: Native Windows `winmm.dll` playback (no `ffmpeg`/`ffplay` needed)
- **Dual-channel capture**: Official Lua plugin (`VoiceOver`) + live `/chatlog on` watcher
- **Official-VO Guard**: 2,823-line official-VO blacklist + `/vo blacklist` one-click learning so it never talks over official voice acting
- **Loudness normalized**: All 49,694 clips losslessly leveled to `92.0 dB` (`~ -16 LUFS`)

### How It Was Made
- **TTS Engine**: Synthesized offline in bulk using Bilibili's open-source **IndexTTS-2.5** model with emotion & pacing control.
- **Voice Casting & Deduplication**: Zero-shot voice cloning anchored to 1,208 canonical official LOTRO character voice references (with gender/race fallback pools for uncredited world NPCs), paired with Whisper-based transcription to build the 2,823-line official-VO skip list.
- **Audio Mastering**: Encoded as lightweight 32 kbps mono CBR MP3s and losslessly loudness-normalized via `mp3gain` to `92.0 dB` (`~ -16 LUFS`).

---

## 1. First-Time Setup (Follow Steps 1–5 in Order)

### Step 1: Prepare the `voice_pack` Audio Files First (Required Before Launch)
1. Download this repository and place the `LOTRO_VoiceOver` folder in a permanent location (e.g. `D:\LOTRO_VoiceOver\` — **do not run from inside a zip or on the Desktop**).
2. Download `voice_pack.zip` (~950 MB, 49,694 `.mp3` files) from the **Releases** page.
3. Extract all `.mp3` files directly into `LOTRO_VoiceOver\voice_pack\` alongside `VOICE_PACK_INDEX.json`:
   ```text
   LOTRO_VoiceOver\voice_pack\
   ├── VOICE_PACK_INDEX.json
   ├── 0000xxxx.mp3
   └── ... (49,694 .mp3 files — make sure you do NOT create a nested voice_pack\voice_pack\ folder)
   ```

### Step 2: Double-Click `0_Build_Portable_Runtime.bat`
- Automatically detects your Windows CPU architecture (supports both **AMD64/x64** and **ARM64**) and downloads the official ~10 MB portable Python 3.12 runtime into `runtime\python\`.
- Wait until you see `[DONE]`, then close the window.

### Step 3: Double-Click `1_Install_Plugin.bat`
- Installs the Lua plugin into `Documents\The Lord of the Rings Online\Plugins\LotroVO\`.
- Registers silent Windows auto-start and immediately launches the background voice companion (no console window, won't steal fullscreen focus).

### Step 4: Enable the Plugin on the LOTRO Character Select Screen
1. Launch LOTRO and open **Manage Plugins** on the **Character Select screen**.
2. Click the green **Refresh** button -> select **`VoiceOver`**.
3. Under **Automatically Load For**, select **`All Characters`**.

### Step 5: Turn On Chat Logging In-Game
1. Enter Middle-earth and type the following in the in-game chat box:
   ```text
   /chatlog on
   ```
2. *(Optional check)* Type `/vo test` in chat to verify audio immediately!

---

## 2. Daily Use (After First-Time Setup)

- **You do NOT need to click any `.bat` file again.**
- The background Python companion stays running silently and **automatically restarts every time you reboot Windows**.
- Every time you launch LOTRO and enter the game world, just type **`/chatlog on`** in chat and play!

---

## 3. Chat Log Location & Cleanup

Running `/chatlog on` makes LOTRO save chat log files (e.g., `General_20261217_1.txt`) in:
```text
C:\Users\<YourUsername>\Documents\The Lord of the Rings Online\
```
This plugin **never deletes** your chat logs automatically. If old `.txt` logs build up over time, you can safely delete older files manually from that folder anytime.

---

## 4. Background Process, Reinstalling & Updating

- **Reinstalling / Updating `voice_pack` / Moving the Folder**:
  1. Press `Ctrl + Shift + Esc` to open **Task Manager**.
  2. Find the background **`Python` / `pythonw.exe`** process, **right-click -> End task**.
  3. Finish updating/replacing your files, then double-click **`1_Install_Plugin.bat`** again.
- **Disable Auto-Start**: Double-click `3_Disable_AutoStart.bat` anytime to remove the Windows Registry startup entry.
- **Troubleshooting & Testing**:
  - Standalone audio test (outside the game): double-click `4_Test_Audio.bat`.
  - Live `[PLAY]` / `[MISS]` console window: end the background `pythonw.exe` first, then double-click `2_Start_VoiceOver.bat`.
  - Silent background log: open `companion\lotro_vo.log` (the startup banner should say `49596 clips ready`).

---

## 5. In-Game Commands

| Command | Action |
| :--- | :--- |
| `/chatlog on` | Enable chat logging (type once after entering the game) |
| `/vo test` | Play a test clip to verify audio output |
| `/vo on` / `/vo off` | Enable or pause voiceover playback |
| `/vo vol 80` | Set volume (`0`–`100`) |
| `/vo stop` | Immediately stop the current clip |
| `/vo blacklist` | Stop & permanently add the last line to the official-VO blacklist |
| `/vo ui` | Toggle the compact in-game HUD bar |

## Limitations

This pack covers **49,596** overhead `/say` lines extracted from the LOTRO client prior to **Update 50.4 (Dec 2026)**. The following are not included:
- **Newer game updates**: Quests and festival instances added in Update 50.4 and later (e.g., the 2026 Yuletide Festival's new Falinda Gawkes questline).
- **Quest / NPC dialog popups**: Focused on live overhead `/say` speech rather than quest windows (~7,316 dialog popup lines and ~2,913 long text blocks >220 chars were intentionally excluded).
- **Single-word exclamations**: ~1,771 one-word barks (e.g., `Argh!`, `Burn!`, `Charge!`).
- **Remaining edge cases**: ~741 minor legacy instance lines and scattered unquoted ambient townsperson remarks.
- **Official-VO lines**: 2,823 officially voiced lines are intentionally skipped to avoid talking over original voice acting.

## Acknowledgments

- [Mirarkitty/lotro_mesh_viewer](https://github.com/Mirarkitty/lotro_mesh_viewer) — offline `.dat` archive parsing used during voice-pack creation to extract dialogue tables and canonical voice references (this plugin repository itself contains no code from `lotro_mesh_viewer`).
- **Bilibili IndexTTS-2.5** — open-source TTS model used for offline voice synthesis.
- **Whisper** & `mp3gain` — used for official-VO deduplication and lossless loudness normalization.

## Disclaimer

Unofficial fan-made offline voiceover plugin. *The Lord of the Rings Online* and all related trademarks and text belong to Standing Stone Games and Middle-earth Enterprises. Code in this repository is licensed under the MIT License.
