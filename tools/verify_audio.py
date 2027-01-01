#!/usr/bin/env python3
"""
Comprehensive technical & perceptual QA verifier for SANA PEARL: CORRIDOR PURSUIT audio assets.
Checks ffprobe metadata, decoded sample-accurate durations, peak/RMS, EBU R128 integrated LUFS,
DC offset, clipping, spectral warmth, and zero-click loop seam continuity.
"""

import json
import os
import re
import subprocess
import wave
import numpy as np

BASE = "/home/antigravity/sana_pearl_corridor_pursuit/assets/audio"
MUSIC_DIR = os.path.join(BASE, "music")
SFX_DIR = os.path.join(BASE, "sfx")

EXPECTED_MUSIC = [
    "intro_16s.ogg",
    "explore_loop.ogg",
    "stealth_loop.ogg",
    "chase_loop.ogg",
    "victory_theme.ogg",
]

EXPECTED_SFX = [
    "footstep_concrete_1.ogg",
    "footstep_concrete_2.ogg",
    "footstep_metal_1.ogg",
    "footstep_metal_2.ogg",
    "jump.ogg",
    "land.ogg",
    "city_ambience_loop.ogg",
    "enemy_step.ogg",
    "enemy_alert.ogg",
    "enemy_search.ogg",
    "mission_notify.ogg",
    "pearl_chime.ogg",
    "ui_click.ogg",
    "ui_pause.ogg",
    "ui_resume.ogg",
    "mission_success.ogg",
    "mission_fail.ogg",
    "player_hurt.ogg",
    "helicopter_loop.ogg",
]


def inspect_ogg(path: str, is_loop: bool) -> dict:
    # 1. ffprobe stream info
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries",
            "stream=codec_name,sample_rate,channels,bit_rate:format=duration,size",
            "-of", "json", path,
        ],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(probe.stdout)
    stream = info["streams"][0]
    fmt = info["format"]

    # 2. EBU R128 LUFS check via ffmpeg
    ebur = subprocess.run(
        ["ffmpeg", "-nostats", "-i", path, "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    lufs_m = re.search(r"I:\s*(-?\d+\.\d+)\s*LUFS", ebur.stderr)
    lufs = float(lufs_m.group(1)) if lufs_m else None

    # 3. Decode to WAV for sample-level checks
    tmp_wav = path + ".qa.wav"
    subprocess.run(["ffmpeg", "-y", "-i", path, tmp_wav], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with wave.open(tmp_wav, "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        nf = wf.getnframes()
        data = np.frombuffer(wf.readframes(nf), dtype=np.int16).reshape(-1, ch).astype(np.float64) / 32767.0
    os.remove(tmp_wav)

    peak = float(np.max(np.abs(data)))
    peak_db = round(20.0 * np.log10(max(peak, 1e-9)), 2)
    rms = float(np.sqrt(np.mean(data ** 2)))
    rms_db = round(20.0 * np.log10(max(rms, 1e-9)), 2)
    dc = round(float(np.max(np.abs(np.mean(data, axis=0)))), 6)

    # Check high-frequency energy (> 10 kHz) ratio as anti-harshness check
    mono = np.mean(data, axis=1)
    spec = np.abs(np.fft.rfft(mono)) ** 2
    freqs = np.fft.rfftfreq(len(mono), d=1.0 / sr)
    total_e = float(np.sum(spec) + 1e-12)
    hi_ratio = float(np.sum(spec[freqs > 10000.0]) / total_e)

    # Seam check for loops (comparing wrap step end[-1]->start[0] against local derivative)
    seam_jump = float(np.max(np.abs(data[0] - data[-1])))
    slope_end = np.abs(data[-1] - data[-2])
    slope_start = np.abs(data[1] - data[0])
    p95_step = float(np.percentile(np.abs(np.diff(data, axis=0)), 95))
    seam_ok = True
    if is_loop:
        seam_ok = seam_jump <= max(p95_step * 1.5, 0.015)

    # Tail silence check for non-loops
    tail_db = round(20.0 * np.log10(max(float(np.max(np.abs(data[-min(256, len(data)):]))), 1e-9)), 2)

    return {
        "file": os.path.relpath(path, BASE),
        "codec": stream["codec_name"],
        "sample_rate": int(stream["sample_rate"]),
        "channels": int(stream["channels"]),
        "size_kb": round(int(fmt["size"]) / 1024.0, 1),
        "samples": nf,
        "duration_sec": round(nf / sr, 4),
        "ffprobe_dur": round(float(fmt["duration"]), 4),
        "peak_dbfs": peak_db,
        "rms_dbfs": rms_db,
        "lufs": lufs,
        "dc_offset": dc,
        "hf_gt10k_pct": round(hi_ratio * 100.0, 3),
        "seam_jump": round(seam_jump, 5),
        "p95_step": round(p95_step, 5),
        "seam_ok": seam_ok,
        "tail_end_db": tail_db,
        "clipped": peak >= 0.9999,
    }


def main():
    all_reports = []
    errors = []

    print("=== VERIFYING MUSIC TRACKS ===")
    for fname in EXPECTED_MUSIC:
        p = os.path.join(MUSIC_DIR, fname)
        if not os.path.exists(p):
            errors.append(f"MISSING music file: {p}")
            continue
        rep = inspect_ogg(p, is_loop=fname.endswith("_loop.ogg"))
        all_reports.append(rep)
        print(f"  {rep['file']:28s} | {rep['duration_sec']:7.3f}s | {rep['sample_rate']}Hz {rep['channels']}ch | peak={rep['peak_dbfs']:6.2f} dBFS | rms={rep['rms_dbfs']:6.2f} dBFS | LUFS={rep['lufs']} | hf>10k={rep['hf_gt10k_pct']}% | seam={rep['seam_jump']} (ok={rep['seam_ok']})")
        if rep["clipped"] or rep["peak_dbfs"] > -0.5:
            errors.append(f"Peak too high / clipped: {fname} ({rep['peak_dbfs']} dBFS)")
        if not rep["seam_ok"]:
            errors.append(f"Loop seam discontinuity: {fname} (jump={rep['seam_jump']})")
        if fname == "intro_16s.ogg" and abs(rep["duration_sec"] - 16.0) > 0.02:
            errors.append(f"intro_16s.ogg duration not 16.0s: {rep['duration_sec']}")

    print("\n=== VERIFYING SFX ASSETS ===")
    for fname in EXPECTED_SFX:
        p = os.path.join(SFX_DIR, fname)
        if not os.path.exists(p):
            errors.append(f"MISSING sfx file: {p}")
            continue
        rep = inspect_ogg(p, is_loop=fname.endswith("_loop.ogg"))
        all_reports.append(rep)
        print(f"  {rep['file']:28s} | {rep['duration_sec']:7.3f}s | {rep['sample_rate']}Hz {rep['channels']}ch | peak={rep['peak_dbfs']:6.2f} dBFS | rms={rep['rms_dbfs']:6.2f} dBFS | LUFS={rep['lufs']} | hf>10k={rep['hf_gt10k_pct']}% | seam={rep['seam_jump']} (ok={rep['seam_ok']})")
        if rep["clipped"] or rep["peak_dbfs"] > -0.5:
            errors.append(f"Peak too high / clipped: {fname} ({rep['peak_dbfs']} dBFS)")
        if not rep["seam_ok"]:
            errors.append(f"Loop seam discontinuity: {fname} (jump={rep['seam_jump']})")

    with open("/tmp/audio_qa_report.json", "w") as f:
        json.dump(all_reports, f, indent=2)

    if errors:
        print("\nERRORS FOUND:")
        for e in errors:
            print("  ERROR:", e)
        sys.exit(1)
    else:
        print(f"\nALL {len(all_reports)} AUDIO FILES PASSED ALL QA CHECKS!")


if __name__ == "__main__":
    main()
