#!/usr/bin/env python3
"""
Procedural foley, urban ambience, tactical UI, and orchestral stinger SFX generator
for SANA PEARL: CORRIDOR PURSUIT (SIIDONA ENTERTAINMENT | MELAX DIGITALS).

Generates all 19 studio-grade 44.1kHz OGG Vorbis SFX files in assets/audio/sfx/.
"""

import json
import os
import sys
import numpy as np
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from synth_engine import (
    SR,
    add_voice,
    apply_hall_reverb,
    butter_filter,
    make_buffer,
    master_and_export_ogg,
    note_to_hz,
    resonant_peak,
    synth_brass_note,
    synth_djembe,
    synth_dunun,
    synth_pearl_bell,
    synth_pearl_pad,
    synth_string_note,
    synth_sub_boom,
)

OUT_DIR = "/home/antigravity/sana_pearl_corridor_pursuit/assets/audio/sfx"


def pink_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    """Voss-McCartney / FFT 1/f pink noise generator."""
    white = rng.standard_normal(n)
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    scale = np.ones_like(freqs)
    nz = freqs > 0
    scale[nz] = 1.0 / np.sqrt(freqs[nz])
    scale[0] = 0.0
    pink = np.fft.irfft(np.fft.rfft(white) * scale, n=n)
    std = np.std(pink)
    return pink / std if std > 1e-9 else pink


def periodic_noise(n: int, rng: np.random.Generator, low_hz: float, high_hz: float, pink: bool = True) -> np.ndarray:
    """Generate 100% cyclically periodic band-shaped noise of exact length n (zero loop seam!)."""
    spec = np.fft.rfft(rng.standard_normal(n))
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    mask = np.zeros_like(freqs)
    in_band = (freqs >= low_hz) & (freqs <= high_hz)
    # Smooth cosine roll-off edges
    mask[in_band] = 1.0
    if pink:
        nz = freqs > 0
        mask[nz] *= (1.0 / np.sqrt(np.maximum(freqs[nz], 20.0)))
    # Smooth bandpass transition
    lo_edge = (freqs >= low_hz * 0.65) & (freqs < low_hz)
    if np.any(lo_edge):
        u = (freqs[lo_edge] - low_hz * 0.65) / (low_hz * 0.35)
        mask[lo_edge] = (0.5 - 0.5 * np.cos(np.pi * u)) / np.sqrt(np.maximum(freqs[lo_edge], 20.0))
    hi_edge = (freqs > high_hz) & (freqs <= high_hz * 1.45)
    if np.any(hi_edge):
        u = (freqs[hi_edge] - high_hz) / (high_hz * 0.45)
        mask[hi_edge] = (0.5 + 0.5 * np.cos(np.pi * u)) / np.sqrt(np.maximum(freqs[hi_edge], 20.0))
    mask[0] = 0.0
    out = np.fft.irfft(spec * mask, n=n)
    std = np.std(out)
    return out / std if std > 1e-9 else out


def make_concrete_footstep(filename: str, seed: int, heel_pitch: float, toe_delay: float, brightness: float) -> dict:
    rng = np.random.default_rng(seed)
    dur = 0.22
    buf = make_buffer(dur)
    n = buf.shape[0]
    t = np.arange(n) / SR

    # Heel rubber impact
    t_h = np.maximum(0.0, t - 0.004)
    f_h = heel_pitch * (1.0 + 0.85 * np.exp(-t_h / 0.007))
    heel_thud = np.sin(np.cumsum(2 * np.pi * f_h / SR)) * np.exp(-t_h / 0.018) * (t >= 0.004)
    heel_slap = butter_filter(rng.standard_normal(n), [750.0, 3600.0 * brightness], "band", 2) * np.exp(-t_h / 0.010) * (t >= 0.004)

    # Fine asphalt grit scatter
    grit = butter_filter(rng.standard_normal(n), [2800.0, 7800.0], "band", 2) * np.exp(-t_h / 0.022) * (t >= 0.004) * 0.25

    # Toe roll impact
    t_toe = np.maximum(0.0, t - toe_delay)
    active_toe = (t >= toe_delay)
    f_t = (heel_pitch * 0.78) * (1.0 + 0.65 * np.exp(-t_toe / 0.008))
    toe_thud = np.sin(np.cumsum(2 * np.pi * f_t / SR)) * np.exp(-t_toe / 0.022) * active_toe * 0.75
    toe_scuff = butter_filter(rng.standard_normal(n), [550.0, 2400.0 * brightness], "band", 2) * np.exp(-t_toe / 0.016) * active_toe * 0.65

    mono = heel_thud * 0.75 + heel_slap * 0.68 + grit + toe_thud + toe_scuff
    mono *= np.clip((dur - t) / 0.025, 0.0, 1.0)
    add_voice(buf, mono, 0.0, gain=1.0, pan=0.0)
    wet = apply_hall_reverb(buf, wet_mix=0.14, rt60=0.40, brightness_hz=3500.0, seed=seed + 10)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, filename), target_peak_dbfs=-1.8, fade_out_sec=0.025)


def make_metal_footstep(filename: str, seed: int, modes: list[float], toe_delay: float) -> dict:
    rng = np.random.default_rng(seed)
    dur = 0.30
    buf = make_buffer(dur)
    n = buf.shape[0]
    t = np.arange(n) / SR

    # Boot rubber strike
    t_h = np.maximum(0.0, t - 0.004)
    active_h = (t >= 0.004)
    rubber = np.sin(2 * np.pi * 125.0 * t_h) * np.exp(-t_h / 0.016) * active_h * 0.48
    tap = butter_filter(rng.standard_normal(n), [900.0, 4200.0], "band", 2) * np.exp(-t_h / 0.009) * active_h * 0.55

    # Inharmonic metallic catwalk/dock grate modes excited at heel & toe
    metal = np.zeros(n, dtype=np.float64)
    for idx, mf in enumerate(modes):
        tau = 0.11 / (1.0 + 0.35 * idx)
        amp_m = 0.45 / (1.0 + 0.4 * idx)
        metal += amp_m * np.sin(2 * np.pi * mf * t_h) * np.exp(-t_h / tau) * active_h

    t_toe = np.maximum(0.0, t - toe_delay)
    active_t = (t >= toe_delay)
    for idx, mf in enumerate(modes[:4]):
        tau = 0.085 / (1.0 + 0.35 * idx)
        metal += (0.28 / (1.0 + 0.4 * idx)) * np.sin(2 * np.pi * (mf * 1.04) * t_toe) * np.exp(-t_toe / tau) * active_t

    # Slight steel grate micro-rattle
    rattle = butter_filter(rng.standard_normal(n), [1800.0, 5600.0], "band", 2) * np.exp(-t_toe / 0.022) * active_t * 0.24

    mono = (rubber + tap + metal + rattle) * np.clip((dur - t) / 0.03, 0.0, 1.0)
    add_voice(buf, mono, 0.0, gain=1.0, pan=0.0)
    wet = apply_hall_reverb(buf, wet_mix=0.20, rt60=0.55, brightness_hz=4500.0, seed=seed + 10)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, filename), target_peak_dbfs=-1.8, fade_out_sec=0.03)


def make_jump() -> dict:
    rng = np.random.default_rng(601)
    dur = 0.36
    buf = make_buffer(dur)
    n = buf.shape[0]
    t = np.arange(n) / SR

    # Push-off scuff
    scuff_n = butter_filter(rng.standard_normal(n), [420.0, 2200.0], "band", 2) * np.exp(-t / 0.025) * 0.55
    push = np.sin(2 * np.pi * (120.0 - 40.0 * np.clip(t / 0.04, 0, 1)) * t) * np.exp(-t / 0.025) * 0.42

    # Swept upward athletic whoosh (split-band crossfade for smooth upward sweep)
    pn = pink_noise(n, rng)
    low_w = butter_filter(pn, [220.0, 620.0], "band", 2)
    mid_w = butter_filter(pn, [550.0, 1500.0], "band", 2)
    hi_w = butter_filter(pn, [1100.0, 2800.0], "band", 2)
    u = np.clip((t - 0.02) / 0.24, 0.0, 1.0)
    whoosh_env = np.sin(np.pi * u) ** 1.2 * (t >= 0.02) * (t <= 0.28)
    whoosh = (low_w * (1.0 - u) + mid_w * np.sin(np.pi * u) + hi_w * (u ** 1.3)) * whoosh_env * 0.55

    # Crisp tactical jacket cloth snap around 95ms
    t_c = np.maximum(0.0, t - 0.095)
    cloth = butter_filter(rng.standard_normal(n), [1100.0, 3400.0], "band", 2) * np.exp(-t_c / 0.024) * (t >= 0.095) * 0.45

    mono = (scuff_n + push + whoosh + cloth) * np.clip((dur - t) / 0.04, 0.0, 1.0)
    add_voice(buf, mono, 0.0, gain=1.0, pan=0.0)
    wet = apply_hall_reverb(buf, wet_mix=0.14, rt60=0.45, brightness_hz=3600.0, seed=602)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, "jump.ogg"), target_peak_dbfs=-1.8, fade_out_sec=0.03)


def make_land() -> dict:
    rng = np.random.default_rng(603)
    dur = 0.34
    buf = make_buffer(dur)
    n = buf.shape[0]
    t = np.arange(n) / SR

    # Heavy two-foot impact weight thump
    t1 = np.maximum(0.0, t - 0.004)
    a1 = (t >= 0.004)
    f1 = 44.0 + 78.0 * np.exp(-t1 / 0.018)
    thump1 = np.sin(np.cumsum(2 * np.pi * f1 / SR)) * np.exp(-t1 / 0.055) * a1 * 0.95
    slap1 = butter_filter(rng.standard_normal(n), [240.0, 1400.0], "band", 2) * np.exp(-t1 / 0.022) * a1 * 0.72

    # Secondary boot settle + gravel scatter
    t2 = np.maximum(0.0, t - 0.026)
    a2 = (t >= 0.026)
    thump2 = np.sin(2 * np.pi * 62.0 * t2) * np.exp(-t2 / 0.040) * a2 * 0.55
    gravel = butter_filter(rng.standard_normal(n), [1600.0, 5200.0], "band", 2) * np.exp(-t2 / 0.030) * a2 * 0.38

    mono = (thump1 + slap1 + thump2 + gravel) * np.clip((dur - t) / 0.04, 0.0, 1.0)
    add_voice(buf, mono, 0.0, gain=1.0, pan=0.0)
    wet = apply_hall_reverb(buf, wet_mix=0.16, rt60=0.45, brightness_hz=3200.0, seed=604)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, "land.ogg"), target_peak_dbfs=-1.6, fade_out_sec=0.03)


def make_enemy_step() -> dict:
    rng = np.random.default_rng(605)
    dur = 0.27
    buf = make_buffer(dur)
    n = buf.shape[0]
    t = np.arange(n) / SR

    # Heavy guard tactical boot
    t_h = np.maximum(0.0, t - 0.004)
    ah = (t >= 0.004)
    f = 46.0 + 62.0 * np.exp(-t_h / 0.015)
    thud = np.sin(np.cumsum(2 * np.pi * f / SR)) * np.exp(-t_h / 0.034) * ah * 0.90
    crunch = butter_filter(rng.standard_normal(n), [350.0, 1750.0], "band", 2) * np.exp(-t_h / 0.018) * ah * 0.62

    # Toe + tactical nylon gear micro-rustle
    t_t = np.maximum(0.0, t - 0.050)
    at = (t >= 0.050)
    toe = np.sin(2 * np.pi * 68.0 * t_t) * np.exp(-t_t / 0.025) * at * 0.50
    gear = butter_filter(rng.standard_normal(n), [1900.0, 4600.0], "band", 2) * np.exp(-t_t / 0.026) * at * 0.20

    mono = (thud + crunch + toe + gear) * np.clip((dur - t) / 0.03, 0.0, 1.0)
    add_voice(buf, mono, 0.0, gain=1.0, pan=0.0)
    wet = apply_hall_reverb(buf, wet_mix=0.18, rt60=0.45, brightness_hz=3000.0, seed=606)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, "enemy_step.ogg"), target_peak_dbfs=-1.8, fade_out_sec=0.025)


def make_city_ambience_loop() -> dict:
    rng = np.random.default_rng(701)
    dur = 20.0
    n = int(round(dur * SR))
    t = np.arange(n) / SR
    buf = make_buffer(dur)

    # 1. Gentle urban wind (stereo decorrelated periodic pink bands modulated smoothly over 20s)
    w_l1 = periodic_noise(n, rng, 140.0, 480.0, pink=True)
    w_r1 = periodic_noise(n, rng, 140.0, 480.0, pink=True)
    w_l2 = periodic_noise(n, rng, 320.0, 920.0, pink=True)
    w_r2 = periodic_noise(n, rng, 320.0, 920.0, pink=True)
    wind_mod_l = 0.65 + 0.35 * np.sin(2 * np.pi * (t / dur) + 0.4)
    wind_mod_r = 0.65 + 0.35 * np.sin(2 * np.pi * (t / dur) + 1.8)
    gust = 0.72 + 0.28 * np.sin(2 * np.pi * (2.0 * t / dur) + 0.9)
    buf[:, 0] += (w_l1 * 0.28 + w_l2 * 0.14) * wind_mod_l * gust
    buf[:, 1] += (w_r1 * 0.28 + w_r2 * 0.14) * wind_mod_r * gust

    # 2. Distant NY avenue traffic rumble + slow distant car-pass swells
    traf_l = periodic_noise(n, rng, 42.0, 165.0, pink=True)
    traf_r = periodic_noise(n, rng, 42.0, 165.0, pink=True)
    # 3 subtle car pass swells across 20s (at t=3s, t=10.5s, t=17s)
    car_swells = np.zeros((n, 2), dtype=np.float64)
    for tc, pan_dir in [(3.2, -1), (10.8, 1), (17.2, -1)]:
        dt = ((t - tc + dur / 2.0) % dur) - dur / 2.0
        env_c = np.exp(-0.5 * (dt / 1.35) ** 2)
        pan_c = np.clip(pan_dir * dt * 0.35, -0.6, 0.6)
        gl = np.cos((pan_c + 1.0) * np.pi / 4.0)
        gr = np.sin((pan_c + 1.0) * np.pi / 4.0)
        car_swells[:, 0] += env_c * gl * 0.35
        car_swells[:, 1] += env_c * gr * 0.35
    buf[:, 0] += traf_l * (0.32 + car_swells[:, 0])
    buf[:, 1] += traf_r * (0.32 + car_swells[:, 1])

    # 3. Very faint muted faraway NY city siren hint (t=5.5s - 9.2s, soft distant low-passed reverb)
    siren_t = np.arange(int(round(3.8 * SR))) / SR
    s_env = np.sin(np.pi * (siren_t / 3.8)) ** 2.2
    s_freq = 470.0 + 95.0 * np.sin(2 * np.pi * 0.48 * siren_t)
    s_ph = np.cumsum(2 * np.pi * s_freq / SR)
    siren_sig = (0.7 * np.sin(s_ph) + 0.25 * np.sin(2 * s_ph)) * s_env * 0.045
    siren_sig = butter_filter(siren_sig, 820.0, "low", 2)
    add_voice(buf, siren_sig, 5.4, gain=1.0, pan=-0.35, wrap_loop=True)

    # 4. Subtle harbor foghorn & distant gull hint (t=12.6s - 15.8s)
    horn_t = np.arange(int(round(2.4 * SR))) / SR
    h_env = np.sin(np.pi * (horn_t / 2.4)) ** 1.8
    horn = (0.65 * np.sin(2 * np.pi * 104.0 * horn_t) + 0.35 * np.sin(2 * np.pi * 156.0 * horn_t)) * h_env * 0.055
    horn = butter_filter(horn, 420.0, "low", 2)
    add_voice(buf, horn, 12.8, gain=1.0, pan=0.40, wrap_loop=True)

    # Distant soft harbor gull shimmer (subtle & misty)
    gull_t = np.arange(int(round(0.42 * SR))) / SR
    g_f = 1320.0 + 260.0 * np.sin(np.pi * gull_t / 0.42) - 180.0 * (gull_t / 0.42)
    g_env = np.sin(np.pi * gull_t / 0.42) ** 1.8
    gull = np.sin(np.cumsum(2 * np.pi * g_f / SR)) * g_env * 0.022
    gull = butter_filter(gull, 1800.0, "low", 2)
    add_voice(buf, gull, 16.4, gain=1.0, pan=0.45, wrap_loop=True)
    add_voice(buf, gull * 0.72, 16.95, gain=1.0, pan=0.42, wrap_loop=True)

    wet = apply_hall_reverb(buf, wet_mix=0.42, rt60=2.2, brightness_hz=2600.0, wrap_loop=True, seed=702)
    # Keep ambient bed intentionally subtle and non-fatiguing
    return master_and_export_ogg(
        wet, os.path.join(OUT_DIR, "city_ambience_loop.ogg"),
        target_peak_dbfs=-11.5, is_loop=True, sat_drive=1.04, warm_lp_hz=6500.0
    )


def make_enemy_alert() -> dict:
    rng = np.random.default_rng(801)
    dur = 0.78
    buf = make_buffer(dur)
    n = buf.shape[0]
    t = np.arange(n) / SR

    # Sharp tactical radio squelch + crisp dual chirp (0.00 - 0.14s)
    sq_env = np.exp(-t / 0.024) * (t <= 0.12)
    squelch = butter_filter(rng.standard_normal(n), [1100.0, 3600.0], "band", 2) * sq_env * 0.45
    chirp1_mask = (t >= 0.015) & (t <= 0.065)
    chirp2_mask = (t >= 0.072) & (t <= 0.130)
    c1 = np.sin(2 * np.pi * 1380.0 * t) * chirp1_mask * np.sin(np.pi * np.clip((t - 0.015) / 0.050, 0, 1)) * 0.30
    c2 = np.sin(2 * np.pi * 1840.0 * t) * chirp2_mask * np.sin(np.pi * np.clip((t - 0.072) / 0.058, 0, 1)) * 0.32
    add_voice(buf, squelch + c1 + c2, 0.0, pan=0.12)

    # Dramatic orchestral thriller alert stinger (D3 + Ab3 + D4 + F4 punchy brass & sub impact)
    add_voice(buf, synth_sub_boom(freq_end=44.0, dur_sec=0.68, amp=0.72, seed=802), 0.06, pan=0.0)
    add_voice(buf, synth_djembe("slap", amp=0.58, seed=803), 0.06, pan=-0.12)
    for idx, n_name in enumerate(["D3", "Ab3", "D4", "F4"]):
        br = synth_brass_note(
            note_to_hz(n_name), 0.28, amp=0.34, attack_sec=0.016, release_sec=0.32,
            brightness=1.25, is_horn=False, voices=3, seed=810 + idx
        )
        add_voice(buf, br, 0.065, pan=-0.24 + 0.16 * idx)

    wet = apply_hall_reverb(buf, wet_mix=0.28, rt60=1.35, brightness_hz=4200.0, seed=804)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, "enemy_alert.ogg"), target_peak_dbfs=-1.5, fade_out_sec=0.08)


def make_enemy_search() -> dict:
    rng = np.random.default_rng(805)
    dur = 0.64
    buf = make_buffer(dur)
    n = buf.shape[0]
    t = np.arange(n) / SR

    # Pulse 1: warm resonant telemetry scan up-sweep (370 -> 470 Hz)
    t1 = np.arange(int(round(0.18 * SR))) / SR
    f1 = 370.0 + 100.0 * (t1 / 0.18)
    p1 = np.cumsum(2 * np.pi * f1 / SR)
    e1 = np.sin(np.pi * (t1 / 0.18)) ** 0.85
    sig1 = (0.75 * np.sin(p1) + 0.28 * np.sin(2 * p1) + 0.10 * np.sin(3 * p1)) * e1 * 0.45
    add_voice(buf, sig1, 0.02, pan=-0.08)

    # Pulse 2: questioning lower-bent pulse (450 -> 340 Hz)
    t2 = np.arange(int(round(0.24 * SR))) / SR
    f2 = 450.0 - 110.0 * ((t2 / 0.24) ** 1.1)
    p2 = np.cumsum(2 * np.pi * f2 / SR)
    e2 = np.sin(np.pi * (t2 / 0.24)) ** 0.90
    sig2 = (0.75 * np.sin(p2) + 0.28 * np.sin(2 * p2) + 0.10 * np.sin(3 * p2)) * e2 * 0.42
    add_voice(buf, sig2, 0.25, pan=0.08)

    # Subtle soft scanner static whisper
    static = butter_filter(rng.standard_normal(n), [900.0, 2600.0], "band", 2) * np.exp(-t / 0.04) * 0.14
    add_voice(buf, static, 0.01, pan=0.0)

    wet = apply_hall_reverb(buf, wet_mix=0.26, rt60=0.9, brightness_hz=3500.0, seed=806)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, "enemy_search.ogg"), target_peak_dbfs=-2.0, fade_out_sec=0.06)


def make_mission_notify() -> dict:
    dur = 0.92
    buf = make_buffer(dur)
    # Sleek modern gold HUD confirmation chime: tactile micro-click + A4 -> E5 -> B5
    add_voice(buf, synth_pearl_bell(note_to_hz("A4"), amp=0.45, decay_sec=0.45, shimmer=0.7), 0.005, pan=-0.12)
    add_voice(buf, synth_pearl_bell(note_to_hz("E5"), amp=0.48, decay_sec=0.58, shimmer=0.9), 0.11, pan=0.12)
    add_voice(buf, synth_pearl_bell(note_to_hz("B5"), amp=0.24, decay_sec=0.65, shimmer=1.0), 0.16, pan=0.0)

    wet = apply_hall_reverb(buf, wet_mix=0.28, rt60=1.2, brightness_hz=4800.0, seed=901)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, "mission_notify.ogg"), target_peak_dbfs=-1.8, fade_out_sec=0.08)


def make_pearl_chime() -> dict:
    dur = 2.15
    buf = make_buffer(dur)
    # Radiant golden pearl harmonic swell
    pad = synth_pearl_pad(
        [note_to_hz("D4"), note_to_hz("A4"), note_to_hz("E5"), note_to_hz("F#5")],
        dur_sec=1.15, amp=0.26, attack_sec=0.16, release_sec=0.80
    )
    add_voice(buf, pad, 0.0)

    # Crystalline ascending pearl bell cascade
    cascade = [
        (0.01, "D5", 0.34, -0.32),
        (0.08, "F#5", 0.34, -0.18),
        (0.15, "A5", 0.38, -0.05),
        (0.23, "C#6", 0.36, 0.10),
        (0.31, "E6", 0.40, 0.24),
        (0.42, "A6", 0.32, 0.35),
    ]
    for t_c, n_c, amp_c, pan_c in cascade:
        add_voice(buf, synth_pearl_bell(note_to_hz(n_c), amp=amp_c, decay_sec=1.25, shimmer=1.25), t_c, pan=pan_c)

    wet = apply_hall_reverb(buf, wet_mix=0.38, rt60=2.0, brightness_hz=5600.0, seed=902)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, "pearl_chime.ogg"), target_peak_dbfs=-1.5, fade_out_sec=0.18)


def make_ui_click() -> dict:
    rng = np.random.default_rng(903)
    dur = 0.11
    buf = make_buffer(dur)
    n = buf.shape[0]
    t = np.arange(n) / SR

    # Sleek modern gold/glass micro-tap
    glass = (
        0.70 * np.sin(2 * np.pi * 1240.0 * t) * np.exp(-t / 0.013)
        + 0.42 * np.sin(2 * np.pi * 2490.0 * t) * np.exp(-t / 0.008)
        + 0.55 * np.sin(2 * np.pi * 285.0 * t) * np.exp(-t / 0.010)
    )
    tick = butter_filter(rng.standard_normal(n), [1600.0, 5200.0], "band", 2) * np.exp(-t / 0.0025) * 0.40
    mono = (glass + tick) * np.clip(t / 0.0015, 0.0, 1.0) * np.clip((dur - t) / 0.015, 0.0, 1.0)
    add_voice(buf, mono, 0.0)
    wet = apply_hall_reverb(buf, wet_mix=0.12, rt60=0.32, brightness_hz=4500.0, seed=904)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, "ui_click.ogg"), target_peak_dbfs=-2.5, fade_out_sec=0.015)


def make_ui_sweep(filename: str, rising: bool, seed: int) -> dict:
    dur = 0.34
    buf = make_buffer(dur)
    n = buf.shape[0]
    t = np.arange(n) / SR

    f0, f1 = (240.0, 680.0) if rising else (640.0, 210.0)
    f = f0 + (f1 - f0) * ((t / dur) ** 0.85)
    ph = np.cumsum(2 * np.pi * f / SR)
    env = np.sin(np.pi * (t / dur)) ** 1.1
    sweep = (0.72 * np.sin(ph) + 0.32 * np.sin(1.5 * ph) + 0.14 * np.sin(2.0 * ph)) * env * 0.38
    add_voice(buf, sweep, 0.0)

    if rising:
        add_voice(buf, synth_pearl_bell(note_to_hz("D5"), amp=0.25, decay_sec=0.24, shimmer=0.7), 0.02, pan=-0.12)
        add_voice(buf, synth_pearl_bell(note_to_hz("A5"), amp=0.30, decay_sec=0.26, shimmer=0.9), 0.11, pan=0.12)
    else:
        add_voice(buf, synth_pearl_bell(note_to_hz("A5"), amp=0.26, decay_sec=0.24, shimmer=0.6), 0.02, pan=0.12)
        add_voice(buf, synth_pearl_bell(note_to_hz("D5"), amp=0.24, decay_sec=0.26, shimmer=0.5), 0.11, pan=-0.12)

    wet = apply_hall_reverb(buf, wet_mix=0.24, rt60=0.75, brightness_hz=3800.0, seed=seed)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, filename), target_peak_dbfs=-2.5, fade_out_sec=0.04)


def make_mission_success() -> dict:
    dur = 1.90
    buf = make_buffer(dur)
    add_voice(buf, synth_dunun(73.4, amp=0.65, damp=0.28, seed=910), 0.01, pan=-0.05)
    add_voice(buf, synth_djembe("slap", amp=0.48, seed=911), 0.01, pan=0.15)
    add_voice(buf, synth_djembe("tone", amp=0.42, seed=912), 0.16, pan=-0.15)

    # Bright triumphant D Major reward chord + ascending pearl fanfare
    for idx, n_name in enumerate(["D3", "A3", "F#4", "A4", "D5"]):
        add_voice(
            buf,
            synth_brass_note(note_to_hz(n_name), 0.72, amp=0.28, attack_sec=0.03, release_sec=0.45, brightness=1.22, is_horn=False, voices=3, seed=920 + idx),
            0.02, pan=-0.25 + 0.12 * idx
        )
        add_voice(
            buf,
            synth_string_note(note_to_hz(n_name), 0.85, amp=0.22, attack_sec=0.04, release_sec=0.55, brightness=1.18, voices=3, seed=930 + idx),
            0.02, pan=0.25 - 0.12 * idx
        )
    for t_c, n_c, pan_c in [(0.02, "A4", -0.2), (0.14, "D5", 0.0), (0.26, "F#5", 0.15), (0.38, "A5", 0.25)]:
        add_voice(buf, synth_pearl_bell(note_to_hz(n_c), amp=0.34, decay_sec=1.05, shimmer=1.1), t_c, pan=pan_c)

    wet = apply_hall_reverb(buf, wet_mix=0.30, rt60=1.6, brightness_hz=4600.0, seed=915)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, "mission_success.ogg"), target_peak_dbfs=-1.5, fade_out_sec=0.14)


def make_mission_fail() -> dict:
    dur = 2.05
    buf = make_buffer(dur)
    add_voice(buf, synth_sub_boom(freq_end=35.0, dur_sec=1.7, amp=0.88, seed=940), 0.02)
    add_voice(buf, synth_dunun(54.0, amp=0.65, damp=0.35, seed=941), 0.02, pan=-0.05)

    # Somber descending minor brass & cello sting: F4 -> E4 -> D4 over D2 -> Bb1 -> A1
    bass_notes = [(0.02, "D2", 0.55), (0.52, "Bb1", 0.55), (1.02, "A1", 0.70)]
    for idx, (t_n, n_n, d_n) in enumerate(bass_notes):
        add_voice(buf, synth_string_note(note_to_hz(n_n), d_n, amp=0.34, attack_sec=0.04, release_sec=0.35, brightness=0.68, voices=4, seed=950 + idx), t_n, pan=-0.10)
        add_voice(buf, synth_brass_note(note_to_hz(n_n) * 2.0, d_n, amp=0.30, attack_sec=0.04, release_sec=0.32, brightness=0.72, is_horn=True, voices=3, seed=960 + idx), t_n, pan=0.12)

    mel_notes = [(0.02, "F4", 0.45), (0.52, "E4", 0.45), (1.02, "D4", 0.65)]
    for idx, (t_n, n_n, d_n) in enumerate(mel_notes):
        add_voice(buf, synth_brass_note(note_to_hz(n_n), d_n, amp=0.32, attack_sec=0.04, release_sec=0.35, brightness=0.78, is_horn=True, voices=3, seed=970 + idx), t_n, pan=0.0)

    wet = apply_hall_reverb(buf, wet_mix=0.32, rt60=1.8, brightness_hz=2800.0, seed=942)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, "mission_fail.ogg"), target_peak_dbfs=-1.5, fade_out_sec=0.18)


def make_player_hurt() -> dict:
    rng = np.random.default_rng(980)
    dur = 0.54
    buf = make_buffer(dur)
    n = buf.shape[0]
    t = np.arange(n) / SR

    # Heavy chest/body impact thud
    f_thud = 46.0 + 88.0 * np.exp(-t / 0.020)
    thud = np.sin(np.cumsum(2 * np.pi * f_thud / SR)) * np.exp(-t / 0.055) * 0.90

    # Brief electric taser arc snap + pulse buzz (0.005s - 0.19s)
    taser_env = np.exp(-np.maximum(0.0, t - 0.005) / 0.070) * (t >= 0.005) * (t <= 0.22)
    pulse_60 = 0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 68.0 * t))
    arc = butter_filter(rng.standard_normal(n), [1100.0, 4800.0], "band", 2) * pulse_60 * taser_env * 0.72
    buzz = np.sin(2 * np.pi * 136.0 * t + 1.2 * np.sin(2 * np.pi * 68.0 * t)) * taser_env * 0.35

    # Vocal-formant pained breath/grunt
    t_g = np.maximum(0.0, t - 0.025)
    ag = (t >= 0.025) & (t <= 0.42)
    g_env = np.sin(np.pi * np.clip((t - 0.025) / 0.32, 0, 1)) ** 1.1 * ag
    f_g = 142.0 - 48.0 * np.clip(t_g / 0.30, 0, 1)
    ph_g = np.cumsum(2 * np.pi * f_g / SR)
    glottal = sum((1.0 / k) * np.sin(k * ph_g) for k in range(1, 8))
    grunt_raw = glottal * 0.25 + butter_filter(rng.standard_normal(n), [350.0, 1900.0], "band", 2) * 0.35
    grunt = (resonant_peak(grunt_raw, 540.0, q=2.5, gain_db=6.0) + resonant_peak(grunt_raw, 1180.0, q=2.5, gain_db=4.0)) * g_env * 0.55

    mono = (thud + arc + buzz + grunt) * np.clip(t / 0.0025, 0.0, 1.0) * np.clip((dur - t) / 0.05, 0.0, 1.0)
    add_voice(buf, mono, 0.0)
    wet = apply_hall_reverb(buf, wet_mix=0.18, rt60=0.55, brightness_hz=3600.0, seed=981)
    return master_and_export_ogg(wet, os.path.join(OUT_DIR, "player_hurt.ogg"), target_peak_dbfs=-1.5, fade_out_sec=0.04)


def make_helicopter_loop() -> dict:
    rng = np.random.default_rng(990)
    dur = 6.0  # Exact 6.000s seamless loop!
    n = int(round(dur * SR))
    t = np.arange(n) / SR
    buf = make_buffer(dur)

    # Main rotor blade-slap frequency: 9.0 Hz (exact 54 cycles in 6.000s!), phase shifted to quiet valley at t=0
    f_rotor = 9.0
    cycles = f_rotor * t + 0.65
    frac = cycles - np.floor(cycles)  # 0..1 within each blade pass

    # Asymmetric blade pressure thump waveform per blade cycle
    slap_env = np.exp(-frac / 0.20) * np.sin(np.pi * np.clip(frac / 0.14, 0, 1))
    # Low pressure wave (exact 36 Hz = 4*9 Hz & 72 Hz locked to rotor!)
    pressure = (
        0.80 * np.sin(2 * np.pi * (f_rotor * 4.0) * t)
        + 0.45 * np.sin(2 * np.pi * (f_rotor * 6.0) * t + 0.5)
        + 0.25 * np.sin(2 * np.pi * (f_rotor * 9.0) * t + 1.1)
    ) * (0.38 + 0.85 * slap_env)

    # Rotor vortex air chop (periodic band-shaped noise modulated by blade pass!)
    chop_noise_l = periodic_noise(n, rng, 150.0, 1150.0, pink=True)
    chop_noise_r = periodic_noise(n, rng, 150.0, 1150.0, pink=True)
    chop_env = 0.25 + 0.95 * (np.exp(-frac / 0.26) * (0.3 + 0.7 * np.sin(np.pi * np.clip(frac / 0.18, 0, 1))))

    # Subtle tail rotor & turbine engine hum (integer cycles over 6.0s!)
    tail_rotor = 0.14 * np.sin(2 * np.pi * 36.0 * t) + 0.08 * np.sin(2 * np.pi * 72.0 * t)
    turbine = 0.04 * np.sin(2 * np.pi * 540.0 * t) + 0.02 * np.sin(2 * np.pi * 1080.0 * t)

    # Gentle slow patrol hover drift over 6.0s
    drift_l = 0.90 + 0.10 * np.sin(2 * np.pi * t / dur)
    drift_r = 0.90 - 0.10 * np.sin(2 * np.pi * t / dur)

    buf[:, 0] = (pressure * 0.55 + chop_noise_l * chop_env * 0.48 + tail_rotor + turbine) * drift_l
    buf[:, 1] = (pressure * 0.55 + chop_noise_r * chop_env * 0.48 + tail_rotor + turbine) * drift_r

    wet = apply_hall_reverb(buf, wet_mix=0.20, rt60=0.90, brightness_hz=2400.0, wrap_loop=True, seed=991)
    return master_and_export_ogg(
        wet, os.path.join(OUT_DIR, "helicopter_loop.ogg"),
        target_peak_dbfs=-2.5, is_loop=True, sat_drive=1.10, warm_lp_hz=4800.0
    )


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    print("Synthesizing SANA PEARL SFX library (19 assets)...")
    results = [
        make_concrete_footstep("footstep_concrete_1.ogg", seed=101, heel_pitch=132.0, toe_delay=0.042, brightness=1.0),
        make_concrete_footstep("footstep_concrete_2.ogg", seed=102, heel_pitch=148.0, toe_delay=0.049, brightness=1.12),
        make_metal_footstep("footstep_metal_1.ogg", seed=201, modes=[258.0, 412.0, 685.0, 1140.0, 1790.0], toe_delay=0.045),
        make_metal_footstep("footstep_metal_2.ogg", seed=202, modes=[286.0, 452.0, 742.0, 1235.0, 1920.0], toe_delay=0.052),
        make_jump(),
        make_land(),
        make_city_ambience_loop(),
        make_enemy_step(),
        make_enemy_alert(),
        make_enemy_search(),
        make_mission_notify(),
        make_pearl_chime(),
        make_ui_click(),
        make_ui_sweep("ui_pause.ogg", rising=False, seed=905),
        make_ui_sweep("ui_resume.ogg", rising=True, seed=906),
        make_mission_success(),
        make_mission_fail(),
        make_player_hurt(),
        make_helicopter_loop(),
    ]
    for r in results:
        print(f"  -> {os.path.basename(r['file']):24s} | {r['duration_sec']:6.3f}s | peak={r['peak_dbfs']:6.2f} dBFS | rms={r['rms_dbfs']:6.2f} dBFS | seam={r['seam_diff']}")

    with open("/tmp/sfx_stats.json", "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
