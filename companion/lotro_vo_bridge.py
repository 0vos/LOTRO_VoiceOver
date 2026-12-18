#!/usr/bin/env python3
"""
LOTRO VoiceOver Local Audio Companion (macOS / Windows / Linux)

Bridges the official LOTRO Lua plugin (`Plugins/LotroVO/VoiceOver`) to the
offline 49,596-clip IndexTTS-2.5 voice pack (`vo_pipeline/voice_pack/`).

Core pipeline:
  1. Official LOTRO Lua plugin hooks `Turbine.Chat.Received` for yellow overhead
     NPC `/say` lines and writes `VoiceOver_Bridge.plugindata` in real time.
  2. This companion watches `VoiceOver_Bridge.plugindata` (or optionally a
     LOTRO chat log via `--chatlog`) with <30 ms latency.
  3. Dual-layer Official-VO Guard ("if official VO exists, do NOT play ours"):
     - Layer 1 (Static + In-Game Learning): checks `official_vo_blacklist.json`.
       Clicking `HasVO` on the in-game HUD or typing `/vo blacklist` immediately
       stops playback and permanently adds that line to the blacklist.
     - Layer 2 (Real-Time Game Audio Loopback Speech/VAD Gate):
       When loopback audio capture is available (Windows WASAPI loopback via
       `pyaudiowpatch`, or macOS/Linux loopback device like BlackHole via
       `sounddevice`), maintains an adaptive ambient/BGM noise floor and
       samples a short 220 ms window when a yellow `/say` triggers. If human
       speech (official VO) is detected in the game audio stream, our TTS clip
       is skipped automatically.
  4. Otherwise, plays the matched 24 kbps Opus `.ogg` clip locally via `ffplay`
     (or `afplay`), cleanly interrupting any previous overlapping line.
"""

import argparse
import collections
import difflib
import glob
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths & Constants
# ---------------------------------------------------------------------------
if getattr(sys, "frozen", False):
    SCRIPT_DIR = Path(sys.executable).resolve().parent
else:
    SCRIPT_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = SCRIPT_DIR.parent if SCRIPT_DIR.name == "companion" else SCRIPT_DIR
DEFAULT_PACK_DIR = (
    (PLUGIN_ROOT / "voice_pack")
    if (PLUGIN_ROOT / "voice_pack" / "VOICE_PACK_INDEX.json").exists()
    else (
        (SCRIPT_DIR / "voice_pack")
        if (SCRIPT_DIR / "voice_pack" / "VOICE_PACK_INDEX.json").exists()
        else (PLUGIN_ROOT.parent / "vo_pipeline" / "voice_pack")
    )
)
DEFAULT_BLACKLIST = SCRIPT_DIR / "official_vo_blacklist.json"

TS_PREFIX_RE = re.compile(r"^\[\d+:\d+(?::\d+)?\]\s*")
SAY_LOG_RE = re.compile(
    r"^(.+?)\s+(?:calls out|says|say|shouts|shout|yells|yell|cries|cry|whispers|whisper|exclaims|mutters|roars|snarls|bellows|hisses|growls|calls|laughs)(?:\s+to\s+[^,:]+)?\s*[:,]\s*(.+)$",
    re.I,
)


def parse_chatlog_line(raw_line: str):
    line = raw_line.strip()
    if not line:
        return None
    line = TS_PREFIX_RE.sub("", line)
    # Skip channel-prefixed player lines like [World], [Fellowship], [Say]
    if line.startswith("["):
        return None
    m = SAY_LOG_RE.match(line)
    if not m:
        return None
    speaker = m.group(1).strip()
    dlg = m.group(2).strip()
    # Strip surrounding ''...'' / '...' / "..." / curly quotes
    for lq, rq in (("''", "''"), ("'", "'"), ('"', '"'), ("‘", "’"), ("“", "”")):
        if len(dlg) >= len(lq) + len(rq) and dlg.startswith(lq) and dlg.endswith(rq):
            dlg = dlg[len(lq):-len(rq)].strip()
            break
    return (speaker, dlg) if (speaker and dlg) else None


def norm_text(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


# ---------------------------------------------------------------------------
# Pure-Python LOTRO `.plugindata` Lua Table Parser
# ---------------------------------------------------------------------------
LUA_KV_RE = re.compile(
    r'\["([^"]+)"\]\s*=\s*(?:"((?:\\.|[^"\\])*)"|(true|false)|(-?\d+(?:\.\d+)?))'
)


def parse_plugindata(text: str) -> dict:
    """Parse flat key/value fields written by Turbine.PluginData.Save."""
    out = {}
    for m in LUA_KV_RE.finditer(text):
        key, s_val, b_val, n_val = m.groups()
        if s_val is not None:
            # Unescape basic Lua string escapes
            val = (
                s_val.replace('\\"', '"')
                .replace("\\'", "'")
                .replace("\\n", "\n")
                .replace("\\r", "\r")
                .replace("\\t", "\t")
                .replace("\\\\", "\\")
            )
            out[key] = val
        elif b_val is not None:
            out[key] = (b_val == "true")
        elif n_val is not None:
            out[key] = float(n_val) if "." in n_val else int(n_val)
    return out


# ---------------------------------------------------------------------------
# Auto-discover LOTRO Documents / PluginData Directory
# ---------------------------------------------------------------------------
def candidate_lotro_roots() -> list:
    home = Path.home()
    roots = []
    # On Windows, query Registry for the real "Documents" folder (handles D:\Documents / OneDrive redirects)
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            ) as k:
                val, _ = winreg.QueryValueEx(k, "Personal")
                real_docs = Path(os.path.expandvars(val))
                roots.append(real_docs / "The Lord of the Rings Online")
        except Exception:
            pass
    roots.extend([
        home / "Documents" / "The Lord of the Rings Online",
        home / "My Documents" / "The Lord of the Rings Online",
        home / "OneDrive" / "Documents" / "The Lord of the Rings Online",
    ])
    # CrossOver / Wine on macOS (common for macOS LOTRO players)
    cx_base = home / "Library" / "Application Support" / "CrossOver" / "Bottles"
    if cx_base.exists():
        for bottle in cx_base.iterdir():
            p = bottle / "drive_c" / "users" / "crossover" / "Documents" / "The Lord of the Rings Online"
            if p.exists():
                roots.append(p)
    # Wine / Steam Proton on Linux
    steam_compat = home / ".local" / "share" / "Steam" / "steamapps" / "compatdata" / "212500" / "pfx" / "drive_c" / "users" / "steamuser" / "Documents" / "The Lord of the Rings Online"
    if steam_compat.exists():
        roots.append(steam_compat)
    seen = set()
    out = []
    for r in roots:
        if not r.exists():
            continue
        try:
            norm_key = str(r.resolve()).lower()
        except Exception:
            norm_key = str(r).lower()
        if norm_key not in seen:
            seen.add(norm_key)
            out.append(r)
    return out


def find_bridge_files(explicit_dir: str = "") -> list:
    if explicit_dir:
        p = Path(os.path.expanduser(explicit_dir))
        if p.is_file():
            return [p]
        if p.exists():
            return sorted(p.rglob("VoiceOver_Bridge.plugindata"), key=lambda x: x.stat().st_mtime, reverse=True)
        return []
    found = []
    for root in candidate_lotro_roots():
        pd = root / "PluginData"
        if pd.exists():
            found.extend(pd.rglob("VoiceOver_Bridge.plugindata"))
    found.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    return found


def find_latest_chatlogs() -> list:
    """Auto-discover active LOTRO /chatlog files (e.g. General_20261215_1.txt)."""
    found = []
    cutoff = time.time() - 86400
    for root in candidate_lotro_roots():
        for p in root.glob("*_20??????_*.txt"):
            try:
                if p.stat().st_mtime >= cutoff:
                    found.append(p)
            except OSError:
                pass
    found.sort(key=lambda x: x.stat().st_mtime, reverse=True)
    return found[:3]


# ---------------------------------------------------------------------------
# Layer 1: Static + In-Game Learnable Official-VO Blacklist
# ---------------------------------------------------------------------------
class OfficialVOBlacklist:
    def __init__(self, path: Path):
        self.path = path
        self.lines = set()
        self._raw_meta = {}
        self.load()

    def load(self):
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                self._raw_meta = {k: v for k, v in data.items() if k != "lines"}
                self.lines = {norm_text(x) for x in data.get("lines", []) if x.strip()}
            except Exception as e:
                print(f"[WARN] Could not load blacklist {self.path}: {e}")

    def contains(self, text: str) -> bool:
        return norm_text(text) in self.lines

    def add(self, text: str) -> bool:
        nt = norm_text(text)
        if not nt or nt in self.lines:
            return False
        self.lines.add(nt)
        self.save()
        return True

    def save(self):
        payload = dict(self._raw_meta)
        payload.setdefault(
            "description",
            "Normalized dialogue lines known to already have official LOTRO in-game voiceover. Auto-updated when you click 'HasVO' or run '/vo blacklist' in-game.",
        )
        payload["total_blacklisted_lines"] = len(self.lines)
        payload["lines"] = sorted(self.lines)
        self.path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------------------
# Layer 2: Real-Time Game Audio Loopback Speech/VAD Guard
# ---------------------------------------------------------------------------
class LiveOfficialVOGuard:
    """
    Monitors system/game loopback audio in a background thread.
    Maintains an adaptive ambient/BGM noise floor when OUR player is idle,
    and checks a short window (e.g. 220 ms) right after a yellow /say line
    triggers to detect whether LOTRO itself is playing official voiceover.
    """

    def __init__(self, device_hint: str = "", window_ms: int = 220, threshold_ratio: float = 2.0):
        self.device_hint = device_hint
        self.window_ms = window_ms
        self.threshold_ratio = threshold_ratio
        self.available = False
        self.backend = "none"
        self.sample_rate = 16000
        self._lock = threading.Lock()
        self._frames = collections.deque(maxlen=150)  # ~3s of 20ms PCM frames
        self._noise_floor = 0.008
        self._our_playing = False
        self._stop_evt = threading.Event()
        self._vad = None
        self._init_vad()
        self._start_capture()

    def _init_vad(self):
        try:
            import webrtcvad  # type: ignore
            self._vad = webrtcvad.Vad(2)
        except Exception:
            self._vad = None

    def set_our_playing(self, playing: bool):
        with self._lock:
            self._our_playing = playing

    def _push_pcm16(self, pcm_bytes: bytes, sr: int):
        # Downsample naively to 16kHz mono int16 if needed
        if sr != 16000 and len(pcm_bytes) >= 4:
            step = max(1, round(sr / 16000))
            samples = struct.unpack(f"<{len(pcm_bytes)//2}h", pcm_bytes)
            ds = samples[::step]
            pcm_bytes = struct.pack(f"<{len(ds)}h", *ds)
        # Split into 20ms (320 samples = 640 bytes) chunks
        chunk_bytes = 640
        now = time.time()
        with self._lock:
            for i in range(0, len(pcm_bytes) - chunk_bytes + 1, chunk_bytes):
                chunk = pcm_bytes[i:i + chunk_bytes]
                rms = self._rms(chunk)
                self._frames.append((now, chunk, rms))
                if not self._our_playing:
                    # Slow EMA update of ambient/BGM floor
                    alpha = 0.03 if rms > self._noise_floor else 0.08
                    self._noise_floor = (1.0 - alpha) * self._noise_floor + alpha * rms

    @staticmethod
    def _rms(chunk: bytes) -> float:
        n = len(chunk) // 2
        if n == 0:
            return 0.0
        samples = struct.unpack(f"<{n}h", chunk)
        acc = sum(s * s for s in samples)
        return math.sqrt(acc / n) / 32768.0

    @staticmethod
    def _speech_band_ratio(chunk: bytes) -> float:
        """Estimate zero-crossing / mid-band speechiness without requiring scipy."""
        n = len(chunk) // 2
        if n < 16:
            return 0.0
        samples = struct.unpack(f"<{n}h", chunk)
        # First-order high-pass to attenuate low-frequency BGM bass (<300Hz)
        hp_energy = 0.0
        total_energy = 1e-9
        zc = 0
        prev = samples[0]
        for s in samples[1:]:
            diff = s - prev
            hp_energy += diff * diff
            total_energy += s * s
            if (s >= 0) != (prev >= 0):
                zc += 1
            prev = s
        # Human speech typically has ZCR in ~0.04..0.28 at 16kHz and strong mid-band energy
        zcr = zc / n
        if 0.03 <= zcr <= 0.30 and (hp_energy / total_energy) >= 0.12:
            return 1.0
        return 0.0

    def _start_capture(self):
        # 1. Windows WASAPI Loopback (pyaudiowpatch) — zero virtual cable needed!
        if sys.platform == "win32":
            try:
                import pyaudiowpatch as pyaudio  # type: ignore

                pa = pyaudio.PyAudio()
                wasapi = pa.get_host_api_info_by_type(pyaudio.paWASAPI)
                default_out = pa.get_device_info_by_index(wasapi["defaultOutputDevice"])
                loopback = None
                for dev in pa.get_loopback_device_info_generator():
                    if default_out["name"] in dev["name"]:
                        loopback = dev
                        break
                if loopback is None:
                    loopback = next(pa.get_loopback_device_info_generator(), None)
                if loopback:
                    sr = int(loopback["defaultSampleRate"])
                    ch = int(loopback["maxInputChannels"])

                    def _worker():
                        stream = pa.open(
                            format=pyaudio.paInt16,
                            channels=ch,
                            rate=sr,
                            input=True,
                            input_device_index=loopback["index"],
                            frames_per_buffer=int(sr * 0.02),
                        )
                        while not self._stop_evt.is_set():
                            raw = stream.read(int(sr * 0.02), exception_on_overflow=False)
                            if ch > 1:
                                vals = struct.unpack(f"<{len(raw)//2}h", raw)
                                mono = [int(sum(vals[i:i+ch]) / ch) for i in range(0, len(vals), ch)]
                                raw = struct.pack(f"<{len(mono)}h", *mono)
                            self._push_pcm16(raw, sr)
                        stream.stop_stream()
                        stream.close()
                        pa.terminate()

                    threading.Thread(target=_worker, daemon=True).start()
                    self.available = True
                    self.backend = f"WASAPI loopback ({loopback['name']})"
                    return
            except Exception:
                pass

        # 2. Cross-platform `sounddevice` (BlackHole / Soundflower / Monitor / Stereo Mix)
        try:
            import sounddevice as sd  # type: ignore
            devs = sd.query_devices()
            target_idx = None
            target_name = ""
            hints = [self.device_hint.lower()] if self.device_hint else ["blackhole", "soundflower", "loopback", "stereo mix", "monitor"]
            for idx, d in enumerate(devs):
                if d.get("max_input_channels", 0) <= 0:
                    continue
                nm = d.get("name", "").lower()
                if any(h and h in nm for h in hints):
                    target_idx = idx
                    target_name = d["name"]
                    break
            if target_idx is not None:
                def _cb(indata, frames, time_info, status):
                    pcm = (indata[:, 0].clip(-1.0, 1.0) * 32767.0).astype("<i2").tobytes()
                    self._push_pcm16(pcm, 16000)

                self._sd_stream = sd.InputStream(
                    device=target_idx, channels=1, samplerate=16000, blocksize=320, callback=_cb
                )
                self._sd_stream.start()
                self.available = True
                self.backend = f"sounddevice ({target_name})"
                return
        except Exception:
            pass

    def detect_official_vo(self) -> tuple:
        """
        Wait `window_ms` for official game VO to start, then inspect the captured
        frames. Returns (is_official_vo_detected: bool, debug_info: str).
        """
        if not self.available:
            return False, "no_loopback"

        t0 = time.time()
        time.sleep(self.window_ms / 1000.0)

        with self._lock:
            recent = [(ts, chunk, rms) for (ts, chunk, rms) in self._frames if ts >= t0 - 0.04]
            floor = max(self._noise_floor, 0.006)

        if not recent:
            return False, "no_frames"

        speech_hits = 0
        peak_rms = 0.0
        for _, chunk, rms in recent:
            peak_rms = max(peak_rms, rms)
            if rms < floor * self.threshold_ratio:
                continue
            if self._vad is not None:
                try:
                    if self._vad.is_speech(chunk, 16000):
                        speech_hits += 1
                except Exception:
                    pass
            else:
                if self._speech_band_ratio(chunk) > 0.5:
                    speech_hits += 1

        ratio = speech_hits / max(len(recent), 1)
        detected = (speech_hits >= 3 and ratio >= 0.35)
        info = f"hits={speech_hits}/{len(recent)} peak={peak_rms:.4f} floor={floor:.4f}"
        return detected, info

    def close(self):
        self._stop_evt.set()
        if hasattr(self, "_sd_stream"):
            try:
                self._sd_stream.stop()
                self._sd_stream.close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Cross-Platform Offline Audio Player
# ---------------------------------------------------------------------------
def find_ffplay() -> str:
    candidates = [
        str(PLUGIN_ROOT / "runtime" / "ffplay.exe"),
        str(PLUGIN_ROOT / "runtime" / "ffmpeg" / "ffplay.exe"),
        str(SCRIPT_DIR / "ffplay.exe"),
        str(Path(sys.executable).resolve().parent / "ffplay.exe"),
        shutil.which("ffplay"),
        "/opt/homebrew/bin/ffplay",
        "/usr/local/bin/ffplay",
        r"C:\ffmpeg\bin\ffplay.exe",
    ]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.insert(0, str(Path(meipass) / "ffplay.exe"))
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return str(candidate)
    return ""


class OfflineAudioPlayer:
    def __init__(self, volume: int = 90, guard: LiveOfficialVOGuard = None):
        self.volume = max(0, min(100, int(volume)))
        self.guard = guard
        self.ffplay = find_ffplay()
        self.proc = None
        self._lock = threading.Lock()
        self._mci_queue = None
        self._mci_failed = False
        self._ps_proc = None
        if sys.platform == "win32":
            self._start_winmm_worker()

    def _start_winmm_worker(self):
        import ctypes, queue
        self._mci_queue = queue.Queue()
        winmm = ctypes.windll.winmm
        mci = winmm.mciSendStringW
        mci.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
        mci.restype = ctypes.c_uint
        mci_err = winmm.mciGetErrorStringW
        mci_err.argtypes = [ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint]
        mci_err.restype = ctypes.c_int

        def _send(cmd_str: str) -> int:
            return int(mci(cmd_str, None, 0, None))

        def _err_text(code: int) -> str:
            buf = ctypes.create_unicode_buffer(256)
            mci_err(code, buf, 256)
            return buf.value or f"code={code}"

        def _worker():
            while True:
                item = self._mci_queue.get()
                if item is None:
                    _send("close lotro_vo")
                    break
                action, payload = item
                if action == "stop":
                    _send("stop lotro_vo")
                    _send("close lotro_vo")
                elif action == "volume":
                    _send(f"setaudio lotro_vo volume to {int(payload) * 10}")
                elif action == "play":
                    path_str, vol = payload
                    _send("stop lotro_vo")
                    _send("close lotro_vo")
                    rc = _send(f'open "{path_str}" type mpegvideo alias lotro_vo')
                    if rc != 0:
                        print(f"[WARN] winmm MCI failed ({rc}: {_err_text(rc)}), switching to Windows MediaPlayer.", flush=True)
                        self._mci_failed = True
                        self._play_windows_mediaplayer(path_str, vol)
                        continue
                    _send(f"setaudio lotro_vo volume to {int(vol) * 10}")
                    rc2 = _send("play lotro_vo")
                    if rc2 != 0:
                        print(f"[WARN] winmm MCI play failed ({rc2}: {_err_text(rc2)}), switching to Windows MediaPlayer.", flush=True)
                        self._mci_failed = True
                        self._play_windows_mediaplayer(path_str, vol)

        threading.Thread(target=_worker, daemon=True).start()

    def _ensure_ps_player(self):
        if self._ps_proc is not None and self._ps_proc.poll() is None:
            return self._ps_proc
        ps_script = (
            "Add-Type -AssemblyName PresentationCore; "
            "$p = New-Object System.Windows.Media.MediaPlayer; "
            "while (($line = [Console]::In.ReadLine()) -ne $null) { "
            "  if ($line -eq 'STOP') { $p.Stop(); $p.Close(); } "
            "  elseif ($line.StartsWith('VOL|')) { $p.Volume = [double]$line.Substring(4); } "
            "  elseif ($line.StartsWith('PLAY|')) { "
            "    $parts = $line.Split('|', 3); "
            "    $p.Stop(); $p.Close(); "
            "    $p.Volume = [double]$parts[1]; "
            "    $p.Open([Uri]::new($parts[2])); "
            "    $p.Play(); "
            "  } "
            "}"
        )
        popen_kw = {
            "stdin": subprocess.PIPE,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "text": True,
            "encoding": "utf-8",
            "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
        }
        self._ps_proc = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-STA", "-Command", ps_script],
            **popen_kw,
        )
        return self._ps_proc

    def _play_windows_mediaplayer(self, path_str: str, vol: int):
        try:
            proc = self._ensure_ps_player()
            if proc.stdin:
                proc.stdin.write(f"PLAY|{vol / 100.0:.2f}|{path_str}\n")
                proc.stdin.flush()
        except Exception as e:
            print(f"[ERR] Windows MediaPlayer fallback failed: {e}", flush=True)

    def _stop_windows_mediaplayer(self):
        try:
            if self._ps_proc is not None and self._ps_proc.poll() is None and self._ps_proc.stdin:
                self._ps_proc.stdin.write("STOP\n")
                self._ps_proc.stdin.flush()
        except Exception:
            pass

    def set_volume(self, volume: int):
        self.volume = max(0, min(100, int(volume)))
        if self._mci_queue is not None and not self._mci_failed:
            self._mci_queue.put(("volume", self.volume))
        if self._ps_proc is not None and self._ps_proc.poll() is None and self._ps_proc.stdin:
            try:
                self._ps_proc.stdin.write(f"VOL|{self.volume / 100.0:.2f}\n")
                self._ps_proc.stdin.flush()
            except Exception:
                pass

    def play(self, audio_path: Path):
        self.stop()
        ext = audio_path.suffix.lower()
        # Native zero-latency Windows playback for .mp3 / .wav (0 ffplay needed)
        if sys.platform == "win32" and ext in (".mp3", ".wav"):
            if self._mci_queue is not None and not self._mci_failed:
                self._mci_queue.put(("play", (str(audio_path.resolve()), self.volume)))
                return
            self._play_windows_mediaplayer(str(audio_path.resolve()), self.volume)
            return
        with self._lock:
            if sys.platform == "darwin" and ext != ".ogg":
                cmd = ["afplay", "-v", str(self.volume / 100.0), str(audio_path)]
            elif self.ffplay:
                cmd = [
                    self.ffplay, "-nodisp", "-autoexit", "-vn", "-sn",
                    "-loglevel", "error", "-volume", str(self.volume), str(audio_path),
                ]
            else:
                print(f"[ERR] ffplay not found! Please install ffmpeg/ffplay to play {audio_path.name}.")
                return
            if self.guard:
                self.guard.set_our_playing(True)
            popen_kw = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
            if sys.platform == "win32":
                popen_kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            self.proc = subprocess.Popen(cmd, **popen_kw)
            proc_ref = self.proc

        def _watch_end():
            proc_ref.wait()
            with self._lock:
                if self.proc is proc_ref and self.guard:
                    self.guard.set_our_playing(False)

        threading.Thread(target=_watch_end, daemon=True).start()

    def stop(self):
        if self._mci_queue is not None and not self._mci_failed:
            self._mci_queue.put(("stop", None))
        if self._ps_proc is not None:
            self._stop_windows_mediaplayer()
        with self._lock:
            if self.proc and self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=0.2)
                except Exception:
                    self.proc.kill()
            self.proc = None
            if self.guard:
                self.guard.set_our_playing(False)


# ---------------------------------------------------------------------------
# Voice Pack Matcher
# ---------------------------------------------------------------------------
class VoicePackIndex:
    def __init__(self, pack_dir: Path):
        self.pack_dir = pack_dir
        idx_path = pack_dir / "VOICE_PACK_INDEX.json"
        if not idx_path.exists():
            raise SystemExit(f"VOICE_PACK_INDEX.json not found in {pack_dir}")
        self.index = json.loads(idx_path.read_text(encoding="utf-8"))
        self.keys_by_len = collections.defaultdict(list)
        for k in self.index:
            self.keys_by_len[len(k)].append(k)

    def _resolve_clip(self, hit: dict):
        rel = hit["file"]
        p = self.pack_dir / rel
        # On Windows, prefer native .mp3 if present (zero-latency winmm MCI, no ffplay needed)
        if sys.platform == "win32" and p.suffix.lower() == ".ogg":
            mp3 = p.with_suffix(".mp3")
            if mp3.exists():
                return mp3
        if p.exists():
            return p
        alt = p.with_suffix(".mp3" if p.suffix.lower() == ".ogg" else ".ogg")
        return alt if alt.exists() else None

    def lookup(self, dialogue: str):
        nt = norm_text(dialogue)
        if not nt:
            return None
        hit = self.index.get(nt)
        if not hit and len(nt) >= 10:
            nlen = len(nt)
            lo = max(1, int(nlen * 0.78))
            hi = int(nlen * 1.28) + 1
            candidates = []
            for L in range(lo, hi + 1):
                candidates.extend(self.keys_by_len.get(L, ()))
            if candidates:
                close = difflib.get_close_matches(nt, candidates, n=1, cutoff=0.84)
                if close:
                    hit = self.index[close[0]]
        if not hit:
            return None
        clip = self._resolve_clip(hit)
        return (hit, clip) if clip else None


# ---------------------------------------------------------------------------
# Main Event Loop
# ---------------------------------------------------------------------------
def handle_dialogue(
    speaker: str,
    dialogue: str,
    vpack: VoicePackIndex,
    blacklist: OfficialVOBlacklist,
    guard: LiveOfficialVOGuard,
    player: OfflineAudioPlayer,
    guard_enabled: bool,
    is_test: bool = False,
):
    res = vpack.lookup(dialogue)
    if not res:
        print(f"[MISS] {speaker}: {dialogue}", flush=True)
        return
    hit, clip = res

    if not is_test and guard_enabled and blacklist.contains(dialogue):
        print(f"[SKIP: Official VO Blacklist] {speaker}: {dialogue}", flush=True)
        return

    if not is_test and guard_enabled and guard.available:
        detected, info = guard.detect_official_vo()
        if detected:
            print(f"[SKIP: Live Official VO Detected ({info})] {speaker}: {dialogue}", flush=True)
            return

    print(f"[PLAY] {speaker} ({hit.get('instance', '')}): {dialogue} -> {clip.name}", flush=True)
    player.play(clip)


def run_self_test(pack_dir: Path, blacklist_path: Path):
    print("=== LOTRO VoiceOver Bridge Self-Test ===")
    vpack = VoicePackIndex(pack_dir)
    print(f"1. Voice pack loaded: {len(vpack.index)} indexed lines from {pack_dir}")
    sample_pd = (
        'return\n{\n'
        '\t["seq"] = 1.000000,\n'
        '\t["cmd"] = "play",\n'
        '\t["speaker"] = "Pêk-dhug-Bhôd",\n'
        '\t["text"] = "I can move. I can move.",\n'
        '\t["chatType"] = "Say",\n'
        '\t["enabled"] = true,\n'
        '\t["guard"] = true,\n'
        '\t["volume"] = 85.000000\n'
        '}\n'
    )
    parsed = parse_plugindata(sample_pd)
    assert parsed["seq"] == 1 and parsed["text"] == "I can move. I can move." and parsed["enabled"] is True
    print(f"2. .plugindata parser OK: {parsed}")
    res = vpack.lookup(parsed["text"])
    assert res is not None, "Expected test line to match voice pack!"
    hit, clip = res
    print(f"3. Index match OK: {clip.name} (speaker={hit['speaker']}, size={clip.stat().st_size} bytes)")
    ffp = find_ffplay()
    print(f"4. Audio player: {'ffplay -> ' + ffp if ffp else 'NOT FOUND (install ffmpeg)'}")
    bl = OfficialVOBlacklist(blacklist_path)
    print(f"5. Official-VO blacklist loaded: {len(bl.lines)} entries")
    print("Self-test PASSED!")


def main():
    ap = argparse.ArgumentParser(description="LOTRO VoiceOver Companion Bridge for LOTRO Official Lua Plugin")
    ap.add_argument("--pack-dir", type=Path, default=DEFAULT_PACK_DIR, help="Path to voice_pack directory")
    ap.add_argument("--plugindata", default="", help="Optional path to PluginData dir or VoiceOver_Bridge.plugindata")
    ap.add_argument("--chatlog", default="", help="Optional fallback: watch a LOTRO chat log .txt instead of PluginData")
    ap.add_argument("--blacklist", type=Path, default=DEFAULT_BLACKLIST, help="Path to official_vo_blacklist.json")
    ap.add_argument("--volume", type=int, default=90, help="Initial playback volume (0-100)")
    ap.add_argument("--no-guard", action="store_true", help="Disable Official-VO detection guard")
    ap.add_argument("--live-guard", action="store_true", help="Enable optional real-time WASAPI/loopback audio VAD guard")
    ap.add_argument("--guard-window-ms", type=int, default=220, help="Audio loopback probe window in ms (default: 220)")
    ap.add_argument("--audio-device", default="", help="Optional loopback input device name hint (e.g. BlackHole)")
    ap.add_argument("--log-file", default="", help="Optional log file path for hidden background mode")
    ap.add_argument("--self-test", action="store_true", help="Run quick self-test and exit")
    ap.add_argument("--play-test", action="store_true", help="Play one test voice clip immediately and print audio status")
    args = ap.parse_args()

    if args.log_file:
        lf = open(args.log_file, "a", encoding="utf-8", buffering=1)
        sys.stdout = lf
        sys.stderr = lf

    if args.self_test:
        run_self_test(args.pack_dir, args.blacklist)
        return

    if args.play_test:
        vpack = VoicePackIndex(args.pack_dir)
        res = vpack.lookup("I can move. I can move.")
        if not res:
            print("[ERR] Test clip not found in voice_pack!")
            return
        hit, clip = res
        print(f"[TEST] Playing: {clip} (size={clip.stat().st_size} bytes)", flush=True)
        player = OfflineAudioPlayer(volume=args.volume, guard=None)
        player.play(clip)
        time.sleep(3.5)
        player.stop()
        print("[TEST] Done.", flush=True)
        return

    # Pure-Python single-instance guard via localhost TCP socket with clean STOP handoff
    import errno, socket
    _singleton_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    _singleton_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    bound = False
    for attempt in range(4):
        try:
            _singleton_sock.bind(("127.0.0.1", 47831))
            _singleton_sock.listen(1)
            bound = True
            break
        except OSError as e:
            if getattr(e, "errno", None) not in (errno.EADDRINUSE, 10048, 48):
                break
            if attempt == 0:
                try:
                    with socket.create_connection(("127.0.0.1", 47831), timeout=0.2) as s:
                        s.sendall(b"STOP")
                except OSError:
                    pass
            time.sleep(0.2)
    if not bound:
        print("[INFO] LOTRO VoiceOver Companion is already running; exiting duplicate.", flush=True)
        return

    vpack = VoicePackIndex(args.pack_dir)
    blacklist = OfficialVOBlacklist(args.blacklist)
    if args.live_guard:
        guard = LiveOfficialVOGuard(device_hint=args.audio_device, window_ms=args.guard_window_ms)
    else:
        guard = LiveOfficialVOGuard.__new__(LiveOfficialVOGuard)
        guard.available = False
        guard.backend = "disabled"
        guard._stop_evt = threading.Event()
        guard._lock = threading.Lock()
        guard._our_playing = False
    player = OfflineAudioPlayer(volume=args.volume, guard=guard)

    print("=" * 64)
    print(f"  LOTRO VoiceOver Companion  |  {len(vpack.index)} clips ready")
    print(f"  Voice Pack : {args.pack_dir}")
    print(f"  Audio Out  : {player.ffplay or 'MISSING ffplay (install ffmpeg)'}")
    print(f"  VO Guard L1: Blacklist ({len(blacklist.lines)} lines) — use /vo blacklist in-game")
    if guard.available:
        print(f"  VO Guard L2: LIVE audio loopback ACTIVE [{guard.backend}]")
    else:
        print("  VO Guard L2: Inactive (optional: Windows `pip install pyaudiowpatch`, macOS BlackHole + `pip install sounddevice`)")
    print("=" * 64)

    # Optional fallback mode: direct chat log tailing
    if args.chatlog:
        matches = sorted(glob.glob(os.path.expanduser(args.chatlog)), key=os.path.getmtime, reverse=True)
        log_path = Path(matches[0]) if matches else Path(os.path.expanduser(args.chatlog))
        print(f"[MODE: ChatLog] Watching {log_path} (Ctrl+C to stop)")
        with log_path.open("r", encoding="utf-8", errors="replace") as f:
            f.seek(0, os.SEEK_END)
            try:
                while True:
                    line = f.readline()
                    if not line:
                        time.sleep(0.04)
                        continue
                    parsed = parse_chatlog_line(line)
                    if parsed:
                        handle_dialogue(
                            parsed[0], parsed[1],
                            vpack, blacklist, guard, player,
                            guard_enabled=(not args.no_guard),
                        )
            except KeyboardInterrupt:
                pass
            finally:
                player.stop()
                guard.close()
        return

    # Primary mode: Watch BOTH official Lua PluginData bridge AND auto-discovered /chatlog .txt files
    print("[MODE: Dual-Channel (Lua Plugin Bridge + Auto /chatlog Watcher)]")
    print("In LOTRO, either load VoiceOver plugin OR turn on `/chatlog on` (or both!).")
    print("Waiting for dialogue events... (Ctrl+C to stop)\n", flush=True)

    last_mtimes = {}
    last_seqs = {}
    chatlog_offsets = {}
    recent_played = {}
    enabled = True
    guard_enabled = not args.no_guard
    announced = set()
    startup_time = time.time()

    def dispatch_dialogue(speaker: str, text: str, is_test: bool = False):
        nt = norm_text(text)
        if not nt:
            return
        now_ts = time.time()
        if not is_test and (now_ts - recent_played.get(nt, 0.0) < 3.0):
            return
        recent_played[nt] = now_ts
        handle_dialogue(
            speaker, text, vpack, blacklist, guard, player,
            guard_enabled=guard_enabled,
            is_test=is_test,
        )

    def process_bridge_files(files_list):
        nonlocal enabled, guard_enabled
        for fpath in files_list:
            key = str(fpath)
            try:
                mtime = fpath.stat().st_mtime
            except OSError:
                continue
            if key not in announced:
                print(f"[BRIDGE] Connected to: {fpath}", flush=True)
                announced.add(key)
                if mtime < startup_time - 2.0:
                    try:
                        init_data = parse_plugindata(fpath.read_text(encoding="utf-8", errors="replace"))
                        last_seqs[key] = (init_data.get("seq", 0), init_data.get("ts", 0))
                        last_mtimes[key] = mtime
                    except Exception:
                        pass
                    continue

            if last_mtimes.get(key) == mtime:
                continue
            last_mtimes[key] = mtime

            try:
                raw = fpath.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            ev = parse_plugindata(raw)
            seq = ev.get("seq")
            ev_id = (seq, ev.get("ts", 0))
            if seq is None or ev_id == last_seqs.get(key):
                continue
            last_seqs[key] = ev_id

            if "volume" in ev:
                player.set_volume(int(ev["volume"]))
            if "enabled" in ev:
                enabled = bool(ev["enabled"])
            if "guard" in ev and not args.no_guard:
                guard_enabled = bool(ev["guard"])

            cmd = ev.get("cmd", "play")
            speaker = ev.get("speaker", "")
            text = ev.get("text", "")
            chat_type = ev.get("chatType", "")

            if cmd == "stop" or cmd == "disable":
                player.stop()
                print(f"[CTRL] {cmd}", flush=True)
            elif cmd == "blacklist":
                player.stop()
                if blacklist.add(text):
                    print(f"[BLACKLIST+] Marked as official VO: {text}", flush=True)
            elif cmd == "play" and enabled and text:
                dispatch_dialogue(speaker, text, is_test=(chat_type == "Test"))

    chatlog_handles = {}

    def process_chatlogs(log_files):
        if not enabled:
            return
        active_keys = {str(p) for p in log_files}
        for stale in list(chatlog_handles.keys()):
            if stale not in active_keys:
                try:
                    chatlog_handles[stale].close()
                except OSError:
                    pass
                del chatlog_handles[stale]
                chatlog_offsets.pop(stale, None)

        for lpath in log_files:
            key = str(lpath)
            if key not in chatlog_handles:
                try:
                    f = lpath.open("rb")
                    st = lpath.stat()
                    if st.st_mtime < startup_time + 1.0:
                        f.seek(0, os.SEEK_END)
                    chatlog_handles[key] = f
                    chatlog_offsets[key] = f.tell()
                    print(f"[CHATLOG] Tailing (live handle): {lpath}", flush=True)
                except OSError:
                    continue
                continue

            f = chatlog_handles[key]
            try:
                # Read directly from open handle — bypasses Windows NTFS stale st_size cache!
                chunk = f.read()
                if not chunk:
                    continue
                chatlog_offsets[key] = f.tell()
            except OSError:
                try:
                    f.close()
                except OSError:
                    pass
                chatlog_handles.pop(key, None)
                continue

            for raw_line in chunk.decode("utf-8", errors="replace").splitlines():
                parsed = parse_chatlog_line(raw_line)
                if parsed:
                    dispatch_dialogue(parsed[0], parsed[1], is_test=False)

    # Pure-Python ultra-lightweight dual watcher (~0.0% CPU)
    try:
        cached_files = find_bridge_files(args.plugindata)
        process_bridge_files(cached_files)
        cached_logs = find_latest_chatlogs()
        process_chatlogs(cached_logs)
        last_scan_time = time.time()
        last_log_scan = time.time()

        def _stop_listener():
            while True:
                try:
                    conn, _ = _singleton_sock.accept()
                    data = conn.recv(16)
                    conn.close()
                    if data.startswith(b"STOP"):
                        player.stop()
                        guard.close()
                        _singleton_sock.close()
                        os._exit(0)
                except OSError:
                    break

        threading.Thread(target=_stop_listener, daemon=True).start()

        while True:
            now = time.time()
            if not cached_files and (now - last_scan_time >= 2.0):
                cached_files = find_bridge_files(args.plugindata)
                last_scan_time = now
            elif cached_files:
                process_bridge_files(cached_files)
            if now - last_log_scan >= 3.0:
                cached_logs = find_latest_chatlogs()
                last_log_scan = now
            if cached_logs:
                process_chatlogs(cached_logs)
            time.sleep(0.02)
    except KeyboardInterrupt:
        print("\nStopping LOTRO VoiceOver Companion...")
    finally:
        player.stop()
        guard.close()


if __name__ == "__main__":
    main()
