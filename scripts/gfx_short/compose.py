"""Compose a graphics-first Short: jump-cut speaker video + HyperFrames graphics + VFX + B-roll + audio."""

import json
import re
import subprocess
from pathlib import Path

from scripts.gfx_short.sfx_rules import TARGET_PEAK_DB

ASSETS = Path.home() / "Documents" / "MediaHouseAssets"
FPS = "30000/1001"
TARGET_LUFS = -14.0
TARGET_TP = -1.5


def manifest_sfx() -> dict[str, list[Path]]:
    m = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    out: dict[str, list[Path]] = {}
    for e in m["files"]:
        if e["kind"] == "sfx":
            parts = e["path"].split("/")
            out.setdefault(f"{parts[1]}/{parts[2]}", []).append(ASSETS / e["path"])
    return {k: sorted(v) for k, v in out.items()}


def pick(sfx: dict[str, list[Path]], cat: str, k: int = 0) -> Path:
    files = sfx[cat]
    return files[k % len(files)]


_PEAKS: dict[str, float] = {}


def file_peak_db(path: Path) -> float:
    """Peak level (dBFS) of an effect file, measured once."""
    key = str(path)
    if key not in _PEAKS:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-i", key, "-af", "volumedetect", "-f", "null", "-"],
                           capture_output=True, text=True, check=False)
        m = re.search(r"max_volume: (-?[\d.]+) dB", r.stderr)
        _PEAKS[key] = float(m.group(1)) if m else -3.0
    return _PEAKS[key]


def _run(cmd: list[str], what: str) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if r.returncode != 0:
        raise SystemExit(f"ffmpeg {what} failed:\n{r.stderr[-3000:]}")
    return r.stderr


def mix_audio(src: Path, cuts: list, music: dict, sfx_cues: list[dict], duration: float, out: Path) -> None:
    """Voice (cut, levelled) + music ducked by the voice + SFX at their cues -> two-pass loudnorm WAV."""
    sfx = manifest_sfx()
    inputs: list[str] = ["-i", str(src)]
    fc: list[str] = []
    parts = []
    for i, c in enumerate(cuts):
        fc.append(f"[0:a]atrim=start={c.src_start:.3f}:end={c.src_end:.3f},asetpts=PTS-STARTPTS,"
                  f"afade=t=in:d=0.012,afade=t=out:st={c.src_end - c.src_start - 0.012:.3f}:d=0.012[a{i}]")
        parts.append(f"[a{i}]")
    fc.append("".join(parts) + f"concat=n={len(cuts)}:v=0:a=1,aresample=48000,loudnorm=I=-17:TP=-3:LRA=7,"
              f"apad=whole_dur={duration:.3f}[voice]")
    inputs += ["-ss", f"{music['start']}", "-stream_loop", "-1", "-i", str(music["file"])]
    fc.append(f"[1:a]aresample=48000,volume={music['gain_db']}dB,atrim=duration={duration:.3f},"
              f"afade=t=in:d=0.4,afade=t=out:st={duration - 1.2:.3f}:d=1.2[mus]")
    fc.append("[voice]asplit=2[vo][vsc]")
    fc.append("[mus][vsc]sidechaincompress=threshold=0.03:ratio=8:attack=15:release=250[musd]")
    mix = ["[vo]", "[musd]"]
    idx = 2
    for k, c in enumerate(sfx_cues):
        path = pick(sfx, c["cat"], c.get("k", 0))
        inputs += ["-i", str(path)]
        ms = max(0, round(c["t"] * 1000))
        # every effect is peak-normalised to its category's target: the same kind of moment is always equally loud
        gain = TARGET_PEAK_DB.get(c["cat"], -20.0) - file_peak_db(path) + c.get("db", 0.0)
        fc.append(f"[{idx}:a]aresample=48000,volume={gain:.2f}dB,adelay={ms}|{ms},apad[s{k}]")
        mix.append(f"[s{k}]")
        idx += 1
    fc.append("".join(mix) + f"amix=inputs={len(mix)}:duration=first:normalize=0,atrim=duration={duration:.3f}[mixed]")
    raw = out.with_suffix(".raw.wav")
    _run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(fc), "-map", "[mixed]",
          "-ar", "48000", "-c:a", "pcm_s16le", str(raw)], "audio mix")
    # pass 1: measure
    err = _run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af",
                f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA=9:print_format=json", "-f", "null", "-"], "loudness measure")
    m = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", err, re.S).group(0))
    # pass 2: linear gain to the target, then a true-peak safety limiter
    af = (f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA=9:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
          f"alimiter=limit=0.82:level=false")
    _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", af, "-ar", "48000", "-c:a", "pcm_s16le", str(out)],
         "loudness apply")
    raw.unlink(missing_ok=True)


def compose(src: Path, cuts: list, punches: list[float], gfx: Path, fx: list[dict], broll: list[dict],
            sfx_cues: list[dict], music: dict, duration: float, out: Path, tail: float = 0.0) -> None:
    wav = out.with_suffix(".final.wav")
    mix_audio(src, cuts, music, sfx_cues, duration, wav)
    inputs: list[str] = ["-i", str(src), "-i", str(gfx), "-i", str(wav)]
    fc: list[str] = []
    vparts = []
    for i, c in enumerate(cuts):
        cw = round(608 / punches[i]) // 2 * 2
        ch = round(cw * 16 / 9) // 2 * 2
        x = 960 - cw // 2
        y = max(0, min(1080 - ch, round((1080 - ch) * 0.18)))
        fc.append(f"[0:v]trim=start={c.src_start:.3f}:end={c.src_end:.3f},setpts=PTS-STARTPTS,fps={FPS},"
                  f"crop={cw}:{ch}:{x}:{y},scale=1080:1920:flags=lanczos,setsar=1[v{i}]")
        vparts.append(f"[v{i}]")
    pad = f",tpad=stop_mode=clone:stop_duration={tail:.3f}" if tail else ""
    fc.append("".join(vparts) + f"concat=n={len(cuts)}:v=1:a=0{pad}[base]")
    cur = "base"
    idx = 3
    for k, b in enumerate(broll):
        inputs += ["-ss", f"{b.get('ss', 0)}", "-t", f"{b['dur']:.3f}", "-i", str(b["file"])]
        fc.append(f"[{idx}:v]fps={FPS},scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                  f"setsar=1,format=yuva420p,fade=t=in:d=0.1:alpha=1,fade=t=out:st={b['dur'] - 0.12:.3f}:d=0.12:alpha=1,"
                  f"setpts=PTS-STARTPTS+{b['t']:.3f}/TB[b{k}]")
        fc.append(f"[{cur}][b{k}]overlay=eof_action=pass:format=auto[o{k}]")
        cur = f"o{k}"
        idx += 1
    fc.append(f"[{cur}][1:v]overlay=format=auto:eof_action=pass[g]")
    cur = "g"
    for k, f in enumerate(fx):
        inputs += ["-i", str(f["file"])]
        fc.append(f"[{idx}:v]fps={FPS},format=rgba,lumakey=threshold=0.03:tolerance=0.2:softness=0.4,"
                  f"setpts=PTS-STARTPTS+{f['t']:.3f}/TB[x{k}]")
        fc.append(f"[{cur}][x{k}]overlay=eof_action=pass:format=auto[f{k}]")
        cur = f"f{k}"
        idx += 1
    fc.append(f"[{cur}]trim=duration={duration:.3f},setpts=PTS-STARTPTS,format=yuv420p[vout]")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(fc),
           "-map", "[vout]", "-map", "2:a", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
           "-pix_fmt", "yuv420p", "-r", FPS, "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart",
           "-t", f"{duration:.3f}", str(out)]
    _run(cmd, "video compose")
    wav.unlink(missing_ok=True)
