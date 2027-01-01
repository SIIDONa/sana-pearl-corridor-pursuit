#!/usr/bin/env python3
"""
Compose and synthesize all 5 original music tracks for
SANA PEARL: CORRIDOR PURSUIT (SIIDONA ENTERTAINMENT | MELAX DIGITALS).

Tracks:
1. intro_16s.ogg      (16.000s exact, 120 BPM, 8 bars)
2. explore_loop.ogg   (25.600s exact, 150 BPM, 16 bars, seamless pre-wrapped loop)
3. stealth_loop.ogg   (19.200s exact, 100 BPM, 8 bars, seamless pre-wrapped loop)
4. chase_loop.ogg     (19.200s exact, 150 BPM, 12 bars, seamless pre-wrapped loop)
5. victory_theme.ogg  (15.000s exact, 128 BPM, 8 bars)
"""

import json
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from synth_engine import (
    SR,
    add_voice,
    apply_hall_reverb,
    make_buffer,
    master_and_export_ogg,
    note_to_hz,
    synth_agogo,
    synth_brass_note,
    synth_cymbal_swell,
    synth_djembe,
    synth_dunun,
    synth_pearl_bell,
    synth_pearl_pad,
    synth_pizzicato,
    synth_shekere,
    synth_string_note,
    synth_sub_boom,
    synth_talking_drum,
)

OUT_DIR = "/home/antigravity/sana_pearl_corridor_pursuit/assets/audio/music"


def h_time(rng: np.random.Generator, base_t: float, jitter_ms: float = 5.0) -> float:
    """Micro-timing humanization in seconds."""
    return base_t + float(rng.uniform(-jitter_ms, jitter_ms)) * 0.001


def h_vel(rng: np.random.Generator, base_amp: float, spread: float = 0.08) -> float:
    """Micro-velocity humanization."""
    return base_amp * float(rng.uniform(1.0 - spread, 1.0 + spread))


def add_chord_strings(
    buf: np.ndarray,
    notes: list[str],
    start_sec: float,
    dur_sec: float,
    amp: float = 0.22,
    attack: float = 0.16,
    release: float = 0.35,
    brightness: float = 0.9,
    wrap_loop: bool = False,
    seed_base: int = 100,
) -> None:
    per_note = amp / np.sqrt(max(1, len(notes)))
    for i, n_name in enumerate(notes):
        pan = -0.35 + 0.70 * (i / max(1, len(notes) - 1)) if len(notes) > 1 else 0.0
        sig = synth_string_note(
            note_to_hz(n_name),
            dur_sec,
            amp=per_note,
            attack_sec=attack,
            release_sec=release,
            brightness=brightness,
            voices=4,
            seed=seed_base + i,
        )
        add_voice(buf, sig, start_sec, gain=1.0, pan=pan, wrap_loop=wrap_loop)


def add_chord_brass(
    buf: np.ndarray,
    notes: list[str],
    start_sec: float,
    dur_sec: float,
    amp: float = 0.28,
    attack: float = 0.075,
    release: float = 0.25,
    brightness: float = 1.0,
    is_horn: bool = True,
    wrap_loop: bool = False,
    seed_base: int = 200,
) -> None:
    per_note = amp / np.sqrt(max(1, len(notes)))
    for i, n_name in enumerate(notes):
        pan = -0.28 + 0.56 * (i / max(1, len(notes) - 1)) if len(notes) > 1 else 0.0
        sig = synth_brass_note(
            note_to_hz(n_name),
            dur_sec,
            amp=per_note,
            attack_sec=attack,
            release_sec=release,
            brightness=brightness,
            is_horn=is_horn,
            voices=3,
            seed=seed_base + i,
        )
        add_voice(buf, sig, start_sec, gain=1.0, pan=pan, wrap_loop=wrap_loop)


def add_african_groove_bar(
    buf: np.ndarray,
    bar_start: float,
    beat: float,
    rng: np.random.Generator,
    intensity: float = 1.0,
    fill: bool = False,
    wrap_loop: bool = False,
    agogo_on: bool = True,
    talking_on: bool = True,
) -> None:
    """Add an authentic humanized 4/4 West African percussion bar (dunun, djembe, shekere, agogo, talking drum)."""
    # 1. Dunun deep cowhide bass pulse
    dunun_beats = [(0.0, 1.0, 64.0), (1.5, 0.72, 68.0), (2.5, 0.85, 64.0)]
    if intensity > 1.05:
        dunun_beats.append((3.5, 0.75, 70.0))
    for b, v, f in dunun_beats:
        sig = synth_dunun(freq=f, amp=0.52 * intensity * v, damp=0.25, seed=int(rng.integers(1, 9999)))
        add_voice(buf, sig, h_time(rng, bar_start + b * beat, 4.0), pan=-0.06, wrap_loop=wrap_loop)

    # 2. Djembe syncopated Bass/Tone/Slap pattern
    if not fill:
        djembe_hits = [
            (0.0, "bass", 0.95),
            (0.5, "tone", 0.72),
            (1.0, "slap", 0.88),
            (1.75, "tone", 0.65),
            (2.0, "bass", 0.82),
            (2.5, "tone", 0.78),
            (3.0, "slap", 0.92),
            (3.5, "tone", 0.68),
            (3.75, "slap", 0.55 if intensity >= 0.9 else 0.0),
        ]
    else:
        # Expressive bar-4/8/12/16 turnaround fill
        djembe_hits = [
            (0.0, "bass", 0.95),
            (0.5, "tone", 0.75),
            (1.0, "slap", 0.92),
            (1.5, "tone", 0.78),
            (2.0, "tone", 0.82),
            (2.25, "slap", 0.70),
            (2.5, "tone", 0.85),
            (2.75, "tone", 0.80),
            (3.0, "slap", 0.96),
            (3.25, "tone", 0.75),
            (3.5, "slap", 0.92),
            (3.75, "slap", 1.0),
        ]
    for b, htype, v in djembe_hits:
        if v <= 0.0:
            continue
        p_mult = float(rng.uniform(0.97, 1.03))
        sig = synth_djembe(htype, amp=0.42 * intensity * v, pitch_mult=p_mult, seed=int(rng.integers(1, 9999)))
        pan = -0.18 if htype == "tone" else (0.18 if htype == "slap" else -0.05)
        add_voice(buf, sig, h_time(rng, bar_start + b * beat, 5.0), pan=pan, wrap_loop=wrap_loop)

    # 3. Shekere 16th-note gourd shimmer
    for step in range(16):
        b = step * 0.25
        acc = 0.95 if (step % 4 == 0) else (0.68 if (step % 2 == 0) else 0.42)
        if step % 4 == 2:
            acc = 0.80
        sig = synth_shekere(accent=acc * min(1.15, intensity), dur_sec=0.075, seed=int(rng.integers(1, 9999)))
        add_voice(buf, sig, h_time(rng, bar_start + b * beat, 3.5), pan=0.34, wrap_loop=wrap_loop)

    # 4. Agogo Double Bell syncopated timeline
    if agogo_on:
        agogo_hits = [(0.0, False, 0.82), (0.75, True, 0.75), (1.5, True, 0.85), (2.0, False, 0.75), (2.75, True, 0.88), (3.5, False, 0.72)]
        for b, hi, v in agogo_hits:
            sig = synth_agogo(high=hi, amp=0.22 * intensity * v, base_hz=587.33)
            add_voice(buf, sig, h_time(rng, bar_start + b * beat, 3.0), pan=-0.38, wrap_loop=wrap_loop)

    # 5. Talking Drum call-and-response phrases
    if talking_on:
        if fill:
            t_phrases = [
                (1.5, 175.0, 270.0, 230.0, 0.24),
                (2.5, 220.0, 290.0, 195.0, 0.26),
                (3.25, 185.0, 285.0, 260.0, 0.22),
            ]
        else:
            t_phrases = [(2.75, 170.0, 255.0, 195.0, 0.28)]
        for b, fs, fp, fe, dur in t_phrases:
            sig = synth_talking_drum(fs, fp, fe, dur_sec=dur, amp=0.38 * intensity, seed=int(rng.integers(1, 9999)))
            add_voice(buf, sig, h_time(rng, bar_start + b * beat, 4.5), pan=0.24, wrap_loop=wrap_loop)


# ==============================================================================
#  1. INTRO_16S.OGG (EXACTLY 16.000s, 120 BPM = 8 BARS)
# ==============================================================================

def compose_intro_16s() -> dict:
    rng = np.random.default_rng(1001)
    dur_total = 16.0
    beat = 0.5  # 120 BPM
    bar = 2.0
    buf = make_buffer(dur_total)

    # Bar 1 (0-2s): Deep sub-bass cinematic impact boom + mysterious warm string shimmer + pearl chimes
    add_voice(buf, synth_sub_boom(freq_end=39.0, dur_sec=2.6, amp=0.95, seed=11), 0.02, pan=0.0)
    add_chord_strings(buf, ["D2", "A2", "D3", "E4", "A4", "F5"], 0.05, 3.6, amp=0.22, attack=0.65, release=0.8, brightness=0.72, seed_base=110)
    add_voice(buf, synth_pearl_pad([note_to_hz("D5"), note_to_hz("A5"), note_to_hz("E6")], 3.4, amp=0.14, attack_sec=0.8, release_sec=1.0), 0.1)
    for t_c, n_c in [(0.45, "D5"), (0.95, "A5"), (1.45, "E6")]:
        add_voice(buf, synth_pearl_bell(note_to_hz(n_c), amp=0.20, decay_sec=1.5), t_c, pan=0.25 if n_c == "A5" else -0.22)

    # Bar 2 (2-4s): Bbmaj7 warm mystery + deep heartbeat dunun + soft talking drum + whispered shekere
    add_chord_strings(buf, ["Bb1", "F2", "D3", "A4", "F5"], 2.0, 2.1, amp=0.23, attack=0.35, release=0.45, brightness=0.78, seed_base=120)
    add_voice(buf, synth_dunun(58.0, amp=0.48, damp=0.30, seed=21), 2.0, pan=-0.05)
    add_voice(buf, synth_dunun(58.0, amp=0.40, damp=0.25, seed=22), 3.0, pan=-0.05)
    for s in [2.5, 2.75, 3.0, 3.25, 3.5, 3.75]:
        add_voice(buf, synth_shekere(accent=0.45 if s % 0.5 == 0 else 0.28, seed=int(s * 100)), s, pan=0.30)
    add_voice(buf, synth_talking_drum(165.0, 255.0, 195.0, dur_sec=0.30, amp=0.34, seed=23), 2.75, pan=0.22)
    add_voice(buf, synth_talking_drum(245.0, 265.0, 175.0, dur_sec=0.28, amp=0.30, seed=24), 3.45, pan=0.22)

    # Bar 3 (4-6s): Percussion groove awakens + rhythmic cello/viola ostinato (Dm -> C/E -> F)
    add_african_groove_bar(buf, 4.0, beat, rng, intensity=0.82, fill=False, agogo_on=False, talking_on=True)
    add_chord_strings(buf, ["D2", "A2", "D3", "F4", "A4"], 4.0, 1.0, amp=0.24, attack=0.10, release=0.25, brightness=0.85, seed_base=130)
    add_chord_strings(buf, ["E2", "C3", "G3", "E4", "G4"], 5.0, 1.0, amp=0.25, attack=0.10, release=0.25, brightness=0.90, seed_base=135)
    ost_3 = ["D3", "D3", "A3", "D3", "E3", "C4", "G3", "C4"]
    for idx, n in enumerate(ost_3):
        add_voice(buf, synth_string_note(note_to_hz(n), 0.20, amp=0.16, attack_sec=0.018, release_sec=0.10, voices=3, brightness=0.9, seed=300 + idx), 4.0 + idx * 0.25, pan=-0.22)

    # Bar 4 (6-8s): Groove builds + rising chord swell + cymbal swell into heroic climax
    add_african_groove_bar(buf, 6.0, beat, rng, intensity=0.96, fill=True, agogo_on=True, talking_on=True)
    add_chord_strings(buf, ["G2", "D3", "Bb3", "D4", "G4"], 6.0, 1.0, amp=0.27, attack=0.10, release=0.25, brightness=0.95, seed_base=140)
    add_chord_strings(buf, ["A2", "E3", "C#4", "E4", "A4"], 7.0, 1.0, amp=0.30, attack=0.08, release=0.25, brightness=1.05, seed_base=145)
    add_chord_brass(buf, ["G3", "Bb3", "D4"], 6.0, 1.0, amp=0.22, attack=0.18, brightness=0.9, is_horn=True, seed_base=240)
    add_chord_brass(buf, ["A3", "C#4", "E4"], 7.0, 1.0, amp=0.28, attack=0.14, brightness=1.05, is_horn=True, seed_base=245)
    add_voice(buf, synth_cymbal_swell(swell_sec=1.6, tail_sec=1.4, crash_at_peak=True, amp=0.34, seed=41), 6.40, pan=0.0)

    # Bar 5 (8-10s): HEROIC CLIMAX SWELL! (Bbmaj7 -> C)
    add_voice(buf, synth_sub_boom(freq_end=42.0, dur_sec=1.6, amp=0.72, seed=51), 8.0, pan=0.0)
    add_african_groove_bar(buf, 8.0, beat, rng, intensity=1.10, fill=False, agogo_on=True, talking_on=True)
    add_chord_strings(buf, ["Bb1", "F2", "Bb2", "D4", "F4", "A4"], 8.0, 1.0, amp=0.32, attack=0.08, release=0.28, brightness=1.05, seed_base=150)
    add_chord_strings(buf, ["C2", "G2", "C3", "E4", "G4", "C5"], 9.0, 1.0, amp=0.33, attack=0.08, release=0.28, brightness=1.08, seed_base=155)
    add_chord_brass(buf, ["Bb2", "F3", "Bb3"], 8.0, 1.0, amp=0.26, attack=0.07, brightness=1.05, is_horn=True, seed_base=250)
    add_chord_brass(buf, ["C3", "G3", "C4"], 9.0, 1.0, amp=0.28, attack=0.07, brightness=1.10, is_horn=True, seed_base=255)
    # Heroic French Horn + Violin melody
    mel_5 = [(8.0, "D4", 0.48), (8.5, "A4", 0.48), (9.0, "G4", 0.24), (9.25, "A4", 0.24), (9.5, "C5", 0.48)]
    for t_m, n_m, d_m in mel_5:
        add_voice(buf, synth_brass_note(note_to_hz(n_m), d_m, amp=0.36, attack_sec=0.055, release_sec=0.18, brightness=1.15, is_horn=True, seed=500), t_m, pan=-0.10)
        add_voice(buf, synth_string_note(note_to_hz(n_m) * 2.0, d_m, amp=0.24, attack_sec=0.05, release_sec=0.20, brightness=1.15, seed=510), t_m, pan=0.16)

    # Bar 6 (10-12s): Theme continues (Dm -> C/E -> F)
    add_african_groove_bar(buf, 10.0, beat, rng, intensity=1.12, fill=False, agogo_on=True, talking_on=True)
    add_chord_strings(buf, ["D2", "A2", "D3", "F4", "A4", "D5"], 10.0, 1.0, amp=0.34, attack=0.08, release=0.25, brightness=1.1, seed_base=160)
    add_chord_strings(buf, ["F2", "C3", "F3", "A4", "C5"], 11.0, 1.0, amp=0.34, attack=0.08, release=0.25, brightness=1.1, seed_base=165)
    add_chord_brass(buf, ["D3", "A3", "D4"], 10.0, 1.0, amp=0.28, attack=0.07, brightness=1.1, is_horn=True, seed_base=260)
    add_chord_brass(buf, ["F3", "C4", "F4"], 11.0, 1.0, amp=0.28, attack=0.07, brightness=1.1, is_horn=True, seed_base=265)
    mel_6 = [(10.0, "D5", 0.72), (10.75, "C5", 0.24), (11.0, "A4", 0.24), (11.25, "G4", 0.24), (11.5, "A4", 0.24), (11.75, "F4", 0.24)]
    for idx, (t_m, n_m, d_m) in enumerate(mel_6):
        add_voice(buf, synth_brass_note(note_to_hz(n_m), d_m, amp=0.38, attack_sec=0.045, release_sec=0.16, brightness=1.18, is_horn=False, seed=520 + idx), t_m, pan=-0.08)
        add_voice(buf, synth_string_note(note_to_hz(n_m) * 2.0, d_m, amp=0.25, attack_sec=0.04, release_sec=0.18, brightness=1.18, seed=530 + idx), t_m, pan=0.18)

    # Bar 7 (12-14s): Uplifting heroic lift into Picardie D Major! (Bb -> C -> A7)
    add_african_groove_bar(buf, 12.0, beat, rng, intensity=1.18, fill=True, agogo_on=True, talking_on=True)
    add_chord_strings(buf, ["Bb1", "F2", "D3", "F4", "Bb4"], 12.0, 1.0, amp=0.35, attack=0.07, release=0.22, brightness=1.12, seed_base=170)
    add_chord_strings(buf, ["C2", "G2", "E3", "G4", "C5"], 13.0, 1.0, amp=0.37, attack=0.07, release=0.22, brightness=1.18, seed_base=175)
    add_chord_brass(buf, ["Bb2", "F3", "Bb3", "D4"], 12.0, 1.0, amp=0.30, attack=0.06, brightness=1.15, is_horn=False, seed_base=270)
    add_chord_brass(buf, ["C3", "G3", "C4", "E4"], 13.0, 1.0, amp=0.34, attack=0.06, brightness=1.22, is_horn=False, seed_base=275)
    mel_7 = [(12.0, "Bb4", 0.48), (12.5, "C5", 0.48), (13.0, "D5", 0.48), (13.5, "E5", 0.48)]
    for idx, (t_m, n_m, d_m) in enumerate(mel_7):
        add_voice(buf, synth_brass_note(note_to_hz(n_m), d_m, amp=0.40, attack_sec=0.045, release_sec=0.15, brightness=1.25, is_horn=False, seed=540 + idx), t_m, pan=0.0)
        add_voice(buf, synth_string_note(note_to_hz(n_m) * 2.0, d_m, amp=0.28, attack_sec=0.04, release_sec=0.16, brightness=1.20, seed=550 + idx), t_m, pan=0.15)
    add_voice(buf, synth_cymbal_swell(swell_sec=1.35, tail_sec=1.8, crash_at_peak=True, amp=0.38, seed=71), 12.65, pan=0.0)

    # Bar 8 (14-16s): Dramatic final resonance (Grand D Major chord + sub/dunun hit + pearl harmonic shimmer)
    add_voice(buf, synth_sub_boom(freq_end=36.7, dur_sec=1.85, amp=0.92, seed=81), 14.0, pan=0.0)
    add_voice(buf, synth_dunun(73.4, amp=0.72, damp=0.35, seed=82), 14.0, pan=-0.08)
    add_voice(buf, synth_djembe("slap", amp=0.52, seed=83), 14.0, pan=0.15)
    add_chord_strings(buf, ["D2", "A2", "D3", "F#4", "A4", "D5"], 14.0, 1.35, amp=0.36, attack=0.05, release=0.55, brightness=1.12, seed_base=180)
    add_chord_brass(buf, ["D3", "A3", "D4", "F#4", "A4", "D5"], 14.0, 1.25, amp=0.36, attack=0.05, release=0.60, brightness=1.18, is_horn=False, seed_base=280)
    for idx, (t_c, n_c) in enumerate([(14.02, "F#5"), (14.18, "A5"), (14.34, "D6"), (14.55, "E6")]):
        add_voice(buf, synth_pearl_bell(note_to_hz(n_c), amp=0.22, decay_sec=1.1), t_c, pan=-0.2 + 0.15 * idx)

    wet = apply_hall_reverb(buf, wet_mix=0.30, rt60=2.1, brightness_hz=4200.0, wrap_loop=False, seed=301)
    return master_and_export_ogg(
        wet, os.path.join(OUT_DIR, "intro_16s.ogg"),
        target_peak_dbfs=-1.5, is_loop=False, fade_out_sec=0.45, sat_drive=1.14
    )


# ==============================================================================
#  2. EXPLORE_LOOP.OGG (25.600s, 150 BPM = 16 BARS, SEAMLESS LOOP)
# ==============================================================================

def compose_explore_loop() -> dict:
    rng = np.random.default_rng(2002)
    beat = 0.40  # 150 BPM
    bar = 1.60
    dur_total = 16 * bar  # 25.600s exact
    off = 0.012  # Slight offset so downbeat transient is cleanly inside loop boundary
    buf = make_buffer(dur_total)

    # 16-bar uplifting Dorian/Minor chord progression:
    # A (1-4): Dm9 - Bbmaj7 - C6 - Am7
    # A'(5-8): Dm9 - Bbmaj7 - C - Asus4/A
    # B (9-12): Fmaj7 - C/E - Gm7 - Bbmaj7
    # B'(13-16): Dm7 - C - Bbmaj7 - Asus4
    chords = [
        (["D2", "A2", "F3", "C4", "E4"], "D2"),
        (["Bb1", "F2", "D3", "A3", "D4"], "Bb1"),
        (["C2", "G2", "E3", "A3", "E4"], "C2"),
        (["A1", "E2", "C3", "G3", "C4"], "A1"),

        (["D2", "A2", "F3", "C4", "E4"], "D2"),
        (["Bb1", "F2", "D3", "A3", "D4"], "Bb1"),
        (["C2", "G2", "E3", "G3", "C4"], "C2"),
        (["A1", "E2", "D3", "G3", "C#4"], "A1"),

        (["F2", "C3", "A3", "E4", "A4"], "F2"),
        (["E2", "C3", "G3", "E4", "G4"], "E2"),
        (["G2", "D3", "Bb3", "F4", "A4"], "G2"),
        (["Bb1", "F2", "D3", "A3", "D4"], "Bb1"),

        (["D2", "A2", "F3", "C4", "F4"], "D2"),
        (["C2", "G2", "E3", "C4", "E4"], "C2"),
        (["Bb1", "F2", "D3", "A3", "D4"], "Bb1"),
        (["A1", "E2", "D3", "G3", "E4"], "A1"),
    ]

    for b_idx, (c_notes, bass_note) in enumerate(chords):
        t0 = off + b_idx * bar
        is_fill = (b_idx % 4 == 3)
        intens = 0.88 if b_idx < 4 else (0.98 if b_idx < 8 else (1.05 if b_idx < 12 else 1.0))

        # African percussion groove
        add_african_groove_bar(buf, t0, beat, rng, intensity=intens, fill=is_fill, wrap_loop=True, agogo_on=(b_idx >= 2), talking_on=(b_idx % 2 == 1))

        # Warm rhythmic string pad + adventurous cello bass groove
        add_chord_strings(buf, c_notes, t0, bar * 0.94, amp=0.22, attack=0.14, release=0.30, brightness=0.88 + 0.08 * (b_idx >= 8), wrap_loop=True, seed_base=2100 + b_idx * 10)
        for step_b, v in [(0.0, 1.0), (0.75, 0.72), (1.5, 0.85), (2.0, 0.90), (3.0, 0.80)]:
            sig = synth_string_note(note_to_hz(bass_note), 0.24, amp=0.24 * v, attack_sec=0.025, release_sec=0.14, voices=3, brightness=0.70, seed=2500 + b_idx * 10 + int(step_b * 4))
            add_voice(buf, sig, t0 + step_b * beat, pan=-0.10, wrap_loop=True)

        # Pearl harmonic sparkle on section boundaries
        if b_idx in (0, 4, 8, 12):
            add_voice(buf, synth_pearl_bell(note_to_hz(c_notes[-1]) * 2.0, amp=0.16, decay_sec=1.4), t0 + 0.02, pan=0.32, wrap_loop=True)

    # French Horn + Violin Inspiring Heroic Melody across 16 bars
    # (bar_idx, beat_offset, note, dur_beats, with_violin_octave)
    melody = [
        # Bars 0-3 (Section A - French Horn leads warmly)
        (0, 0.0, "D4", 1.5, False), (0, 1.5, "A4", 1.5, False), (0, 3.0, "G4", 0.5, False), (0, 3.5, "A4", 0.5, False),
        (1, 0.0, "F4", 1.5, False), (1, 1.5, "G4", 1.0, False), (1, 2.5, "A4", 1.5, False),
        (2, 0.0, "G4", 1.0, False), (2, 1.0, "E4", 1.0, False), (2, 2.0, "G4", 1.0, False), (2, 3.0, "A4", 1.0, False),
        (3, 0.0, "E4", 2.5, False), (3, 3.0, "C4", 0.5, False), (3, 3.5, "D4", 0.5, False),

        # Bars 4-7 (Section A' - Horn + Violin harmony soar higher)
        (4, 0.0, "D4", 1.5, True), (4, 1.5, "A4", 1.5, True), (4, 3.0, "C5", 1.0, True),
        (5, 0.0, "D5", 1.5, True), (5, 1.5, "C5", 1.0, True), (5, 2.5, "A4", 1.5, True),
        (6, 0.0, "G4", 1.0, True), (6, 1.0, "A4", 1.0, True), (6, 2.0, "C5", 1.0, True), (6, 3.0, "D5", 1.0, True),
        (7, 0.0, "E5", 2.5, True), (7, 3.0, "D5", 0.5, True), (7, 3.5, "C5", 0.5, True),

        # Bars 8-11 (Section B - Sunlit Corridor Expansion)
        (8, 0.0, "A4", 1.5, True), (8, 1.5, "C5", 1.5, True), (8, 3.0, "F5", 1.0, True),
        (9, 0.0, "E5", 1.5, True), (9, 1.5, "C5", 1.0, True), (9, 2.5, "G4", 1.5, True),
        (10, 0.0, "Bb4", 1.0, True), (10, 1.0, "C5", 1.0, True), (10, 2.0, "D5", 1.0, True), (10, 3.0, "F5", 1.0, True),
        (11, 0.0, "D5", 2.5, True), (11, 3.0, "C5", 1.0, True),

        # Bars 12-15 (Section B' -> Smooth Turnaround back to Bar 1)
        (12, 0.0, "A4", 1.5, True), (12, 1.5, "F4", 1.0, True), (12, 2.5, "A4", 1.5, True),
        (13, 0.0, "G4", 1.5, True), (13, 1.5, "E4", 1.0, True), (13, 2.5, "G4", 1.5, True),
        (14, 0.0, "F4", 1.5, False), (14, 1.5, "G4", 1.0, False), (14, 2.5, "A4", 1.5, False),
        (15, 0.0, "E4", 2.0, False), (15, 2.5, "C4", 0.75, False), (15, 3.25, "D4", 0.75, False),
    ]

    for idx, (b_i, b_off, n_name, d_beats, add_vln) in enumerate(melody):
        t_note = off + b_i * bar + b_off * beat
        d_sec = d_beats * beat * 0.96
        horn = synth_brass_note(
            note_to_hz(n_name), d_sec, amp=0.33, attack_sec=0.065, release_sec=0.22,
            brightness=0.95, is_horn=True, voices=3, seed=3000 + idx
        )
        add_voice(buf, horn, t_note, pan=-0.12, wrap_loop=True)
        if add_vln:
            vln = synth_string_note(
                note_to_hz(n_name) * 2.0, d_sec, amp=0.20, attack_sec=0.075, release_sec=0.24,
                brightness=1.05, voices=4, seed=3500 + idx
            )
            add_voice(buf, vln, t_note, pan=0.18, wrap_loop=True)

    wet = apply_hall_reverb(buf, wet_mix=0.28, rt60=2.0, brightness_hz=4000.0, wrap_loop=True, seed=302)
    return master_and_export_ogg(
        wet, os.path.join(OUT_DIR, "explore_loop.ogg"),
        target_peak_dbfs=-1.5, is_loop=True, sat_drive=1.12
    )


# ==============================================================================
#  3. STEALTH_LOOP.OGG (19.200s, 100 BPM = 8 BARS, SEAMLESS LOOP)
# ==============================================================================

def compose_stealth_loop() -> dict:
    rng = np.random.default_rng(3003)
    beat = 0.60  # 100 BPM
    bar = 2.40
    dur_total = 8 * bar  # 19.200s exact
    off = 0.015
    buf = make_buffer(dur_total)

    # Eerie high pearl harmonic pad spanning 4-bar halves smoothly
    pad_a = synth_pearl_pad([note_to_hz("A4"), note_to_hz("E5"), note_to_hz("F5")], 9.2, amp=0.21, attack_sec=1.2, release_sec=1.4)
    pad_b = synth_pearl_pad([note_to_hz("D5"), note_to_hz("Bb5"), note_to_hz("E6")], 9.2, amp=0.19, attack_sec=1.2, release_sec=1.4)
    add_voice(buf, pad_a, off, wrap_loop=True)
    add_voice(buf, pad_b, off + 4 * bar, wrap_loop=True)

    # Muted deep dark string drone (quiet, subtle foundation)
    add_chord_strings(buf, ["D2", "A2"], off, 4 * bar - 0.2, amp=0.09, attack=0.9, release=0.9, brightness=0.52, wrap_loop=True, seed_base=4000)
    add_chord_strings(buf, ["Bb1", "F2"], off + 4 * bar, 2 * bar - 0.2, amp=0.09, attack=0.8, release=0.8, brightness=0.50, wrap_loop=True, seed_base=4010)
    add_chord_strings(buf, ["A1", "E2"], off + 6 * bar, 2 * bar - 0.2, amp=0.09, attack=0.8, release=0.8, brightness=0.50, wrap_loop=True, seed_base=4020)

    # Pizzicato minor patterns per bar (tense D minor / Phrygian stealth)
    pizz_bars = [
        ["D3", "A3", "F3", "E3", "D3", "F3", "A3", "E3"],
        ["D3", "Bb3", "A3", "F3", "E3", "F3", "A3", "G3"],
        ["D3", "A3", "F3", "Eb3", "D3", "A3", "F3", "E3"],
        ["C3", "G3", "Eb3", "D3", "A2", "E3", "G3", "E3"],
        ["Bb2", "F3", "D4", "A3", "Bb2", "F3", "C4", "A3"],
        ["G2", "D3", "Bb3", "A3", "G2", "D3", "F3", "E3"],
        ["Eb2", "Bb2", "G3", "F3", "D3", "A3", "F3", "E3"],
        ["A2", "E3", "Bb3", "A3", "G3", "F3", "E3", "C#3"],
    ]

    for b_idx, notes in enumerate(pizz_bars):
        t0 = off + b_idx * bar
        # Muted deep heartbeat pulse (lub-dub on beats 0 and 2)
        for hb in (0.0, 2.0):
            lub = synth_dunun(48.0, amp=0.20, damp=0.16, seed=4100 + b_idx * 4 + int(hb))
            dub = synth_dunun(44.0, amp=0.14, damp=0.13, seed=4200 + b_idx * 4 + int(hb))
            add_voice(buf, lub, h_time(rng, t0 + hb * beat, 3.0), pan=-0.03, wrap_loop=True)
            add_voice(buf, dub, h_time(rng, t0 + (hb + 0.36) * beat, 3.0), pan=0.03, wrap_loop=True)

        # Delicate pizzicato minor strings (8th-note steps + subtle octave upper harmonic on main beats)
        for step, n_name in enumerate(notes):
            t_p = h_time(rng, t0 + step * 0.5 * beat, 5.0)
            vel = h_vel(rng, 0.44 if step % 2 == 0 else 0.33, 0.12)
            pizz = synth_pizzicato(note_to_hz(n_name), amp=vel, decay_sec=0.40, seed=4300 + b_idx * 10 + step)
            pan = -0.24 if step % 2 == 0 else 0.24
            add_voice(buf, pizz, t_p, pan=pan, wrap_loop=True)
            if step in (0, 4):
                pizz_hi = synth_pizzicato(note_to_hz(n_name) * 2.0, amp=vel * 0.52, decay_sec=0.35, seed=4350 + b_idx * 10 + step)
                add_voice(buf, pizz_hi, t_p, pan=-pan, wrap_loop=True)

        # Sparse whispered shaker on offbeats
        for sb, pan_s in [(1.5, -0.35), (3.5, 0.35)]:
            shk = synth_shekere(accent=0.44, dur_sec=0.10, seed=4400 + b_idx * 10 + int(sb * 2))
            add_voice(buf, shk, h_time(rng, t0 + sb * beat, 6.0), pan=pan_s, wrap_loop=True)

        # Rare muted talking drum / pearl ping for corridor suspense
        if b_idx in (3, 7):
            td = synth_talking_drum(150.0, 190.0, 145.0, dur_sec=0.26, amp=0.22, seed=4500 + b_idx)
            add_voice(buf, td, t0 + 3.25 * beat, pan=0.25, wrap_loop=True)
        if b_idx in (1, 5):
            pb = synth_pearl_bell(note_to_hz("E6" if b_idx == 1 else "A5"), amp=0.14, decay_sec=1.9, shimmer=0.85)
            add_voice(buf, pb, t0 + 2.5 * beat, pan=-0.28, wrap_loop=True)

    wet = apply_hall_reverb(buf, wet_mix=0.36, rt60=2.4, brightness_hz=3600.0, wrap_loop=True, seed=303)
    return master_and_export_ogg(
        wet, os.path.join(OUT_DIR, "stealth_loop.ogg"),
        target_peak_dbfs=-3.2, is_loop=True, sat_drive=1.06, warm_lp_hz=12000.0
    )


# ==============================================================================
#  4. CHASE_LOOP.OGG (19.200s, 150 BPM = 12 BARS, SEAMLESS LOOP)
# ==============================================================================

def compose_chase_loop() -> dict:
    rng = np.random.default_rng(4004)
    beat = 0.40  # 150 BPM
    bar = 1.60
    dur_total = 12 * bar  # 19.200s exact
    off = 0.012
    buf = make_buffer(dur_total)

    # Harmonic centers over 12 bars (4+4+4 escalating pursuit):
    # Bars 0-3: Dm intense pedal
    # Bars 4-7: Bb -> C -> Dm -> A7/C#
    # Bars 8-11: Gm -> Bb -> C -> A7 urgent turnaround
    roots = ["D2", "D2", "D2", "D2", "Bb1", "C2", "D2", "A1", "G1", "Bb1", "C2", "A1"]
    ostinato_patterns = {
        "D2": ["D2", "D2", "F2", "D2", "G2", "D2", "Ab2", "G2"],
        "Bb1": ["Bb1", "Bb1", "D2", "Bb1", "F2", "Bb1", "G2", "F2"],
        "C2": ["C2", "C2", "E2", "C2", "G2", "C2", "A2", "G2"],
        "A1": ["A1", "A1", "C#2", "A1", "E2", "A1", "G2", "E2"],
        "G1": ["G1", "G1", "Bb1", "G1", "D2", "G1", "F2", "D2"],
    }

    for b_idx, root in enumerate(roots):
        t0 = off + b_idx * bar
        is_fill = (b_idx % 4 == 3)
        intens = 1.12 + 0.06 * (b_idx // 4)

        # Driving Polyrhythmic Drums (tight punchy African percussion + urgent crisp dunun/slap drive)
        add_african_groove_bar(buf, t0, beat, rng, intensity=intens * 0.92, fill=is_fill, wrap_loop=True, agogo_on=True, talking_on=(b_idx % 2 == 1 or is_fill))
        # Tight punchy kick propulsion & crisp slap cracks on beats 1 and 3 (keep sub-bass controlled)
        for kb in (0.0, 1.0, 2.0, 3.0):
            add_voice(buf, synth_dunun(72.0, amp=0.28, damp=0.13, seed=5100 + b_idx * 4 + int(kb)), t0 + kb * beat, pan=0.0, wrap_loop=True)
        for sb in (1.0, 3.0):
            add_voice(buf, synth_djembe("slap", amp=0.58, pitch_mult=1.10, seed=5200 + b_idx * 4 + int(sb)), h_time(rng, t0 + sb * beat, 3.0), pan=0.16, wrap_loop=True)

        # Urgent staccato strings ostinato (layered cellos + punchy upper violas/violins!)
        pat = ostinato_patterns[root]
        for step, n_name in enumerate(pat):
            t_s = h_time(rng, t0 + step * 0.5 * beat, 2.5)
            f_hz = note_to_hz(n_name)
            stac_lo = synth_string_note(f_hz * 2.0, 0.14, amp=0.32, attack_sec=0.011, release_sec=0.06, voices=3, brightness=1.25, seed=5300 + b_idx * 10 + step)
            stac_hi = synth_string_note(f_hz * 4.0, 0.13, amp=0.26, attack_sec=0.010, release_sec=0.055, voices=3, brightness=1.32, seed=5400 + b_idx * 10 + step)
            add_voice(buf, stac_lo, t_s, pan=-0.22, wrap_loop=True)
            add_voice(buf, stac_hi, t_s, pan=0.22, wrap_loop=True)

        # High violin urgent 16th-note tremolo/spiccato shimmer in Bars 8-11
        if b_idx >= 8:
            hi_n = note_to_hz(root) * 8.0
            for k in range(8):
                t_hi = t0 + k * 0.5 * beat
                v_hi = synth_string_note(hi_n * (1.0 if k % 2 == 0 else 1.122), 0.11, amp=0.16, attack_sec=0.009, release_sec=0.05, voices=2, brightness=1.25, seed=5500 + b_idx * 10 + k)
                add_voice(buf, v_hi, t_hi, pan=0.28 if k % 2 == 0 else -0.28, wrap_loop=True)

    # Punchy Heroic Brass Stabs & Chase Lead
    brass_events = [
        # Bars 0-3: Syncopated staccato brass stabs (elevated into energetic mid-high brass register)
        (0, 0.0, ["D4", "A4", "F5"], 0.45), (0, 1.5, ["D4", "A4", "F5"], 0.35), (0, 3.0, ["C4", "G4", "E5"], 0.40),
        (1, 0.0, ["D4", "A4", "F5"], 0.45), (1, 2.5, ["Bb3", "F4", "D5"], 0.40), (1, 3.5, ["C4", "G4", "E5"], 0.35),
        (2, 0.0, ["D4", "A4", "F5"], 0.45), (2, 1.5, ["D4", "A4", "F5"], 0.35), (2, 3.0, ["E4", "B4", "G5"], 0.40),
        (3, 0.0, ["A3", "E4", "C#5"], 0.65), (3, 2.0, ["A3", "E4", "C#5", "G5"], 0.60),

        # Bars 4-7: Heroic intense brass theme
        (4, 0.0, ["Bb3", "F4", "D5"], 1.4), (4, 1.5, ["Bb3", "F4", "D5"], 0.6), (4, 3.0, ["D4", "A4", "F5"], 0.7),
        (5, 0.0, ["C4", "G4", "E5"], 1.3), (5, 2.0, ["E4", "G4", "C5"], 0.7), (5, 3.0, ["G4", "C5", "E5"], 0.7),
        (6, 0.0, ["D4", "A4", "F5"], 1.4), (6, 2.0, ["D4", "A4", "F5"], 0.7), (6, 3.0, ["C4", "G4", "E5"], 0.7),
        (7, 0.0, ["A3", "E4", "C#5"], 1.2), (7, 2.5, ["E4", "A4", "C#5"], 0.5), (7, 3.25, ["G4", "C#5", "E5"], 0.5),

        # Bars 8-11: Peak Climax Brass Stabs + Turnaround
        (8, 0.0, ["G3", "D4", "Bb4"], 1.1), (8, 1.5, ["Bb3", "G4", "D5"], 0.45), (8, 2.5, ["D4", "Bb4", "G5"], 0.55),
        (9, 0.0, ["Bb3", "F4", "D5"], 1.1), (9, 1.5, ["D4", "Bb4", "F5"], 0.45), (9, 2.5, ["F4", "D5", "A5"], 0.55),
        (10, 0.0, ["C4", "G4", "E5"], 1.2), (10, 2.0, ["E4", "C5", "G5"], 0.6), (10, 3.0, ["G4", "E5", "C6"], 0.6),
        (11, 0.0, ["A3", "E4", "C#5"], 0.8), (11, 1.5, ["A3", "E4", "C#5"], 0.45), (11, 2.5, ["A3", "E4", "G5", "C#5"], 0.7),
    ]
    for idx, (b_i, b_off, chord, d_beats) in enumerate(brass_events):
        t_b = off + b_i * bar + b_off * beat
        d_s = d_beats * beat * 0.90
        is_stab = d_beats <= 0.8
        add_chord_brass(
            buf, chord, t_b, d_s,
            amp=0.46 if is_stab else 0.40,
            attack=0.022 if is_stab else 0.050,
            release=0.11 if is_stab else 0.17,
            brightness=1.32 if is_stab else 1.24,
            is_horn=False,
            wrap_loop=True,
            seed_base=6000 + idx * 10,
        )

    wet = apply_hall_reverb(buf, wet_mix=0.22, rt60=1.65, brightness_hz=4800.0, wrap_loop=True, seed=304)
    return master_and_export_ogg(
        wet, os.path.join(OUT_DIR, "chase_loop.ogg"),
        target_peak_dbfs=-1.5, is_loop=True, sat_drive=1.18
    )


# ==============================================================================
#  5. VICTORY_THEME.OGG (15.000s, 128 BPM = 8 BARS)
# ==============================================================================

def compose_victory_theme() -> dict:
    rng = np.random.default_rng(5005)
    beat = 60.0 / 128.0  # 0.46875s
    bar = 4.0 * beat     # 1.875s
    dur_total = 8 * bar  # 15.000s exact
    buf = make_buffer(dur_total)

    # Bar 0 (0.0 - 1.875s): Triumphant Fanfare Opening (A -> D Major!)
    add_voice(buf, synth_sub_boom(freq_end=41.2, dur_sec=1.5, amp=0.80, seed=7001), 0.02)
    add_voice(buf, synth_cymbal_swell(swell_sec=0.35, tail_sec=1.5, crash_at_peak=True, amp=0.36, seed=7002), 0.0)
    add_african_groove_bar(buf, 0.02, beat, rng, intensity=1.08, fill=False, agogo_on=True, talking_on=True)
    add_chord_strings(buf, ["D2", "A2", "D3", "F#4", "A4", "D5"], 0.02, bar * 0.96, amp=0.32, attack=0.06, release=0.3, brightness=1.15, seed_base=7100)
    add_chord_brass(buf, ["D3", "A3", "D4", "F#4"], 0.02, bar * 0.92, amp=0.34, attack=0.045, release=0.25, brightness=1.20, is_horn=False, seed_base=7200)

    # Harmonic chord beds for Bars 1-6: D -> A/C# -> Bm7 -> G -> A -> F#m7 -> Bm -> G -> A
    prog = [
        (1, ["A1", "E2", "C#3", "E4", "A4"]),
        (2, ["B1", "F#2", "D3", "F#4", "A4"]),
        (3, ["G1", "D2", "B2", "G4", "B4"]),
        (4, ["A1", "E2", "C#3", "E4", "A4"]),
        (5, ["F#1", "C#2", "A2", "F#4", "A4"]),
        (6, ["G1", "D2", "B2", "D4", "G4"]),
    ]
    for b_i, c_notes in prog:
        t0 = b_i * bar
        add_african_groove_bar(buf, t0, beat, rng, intensity=1.05 + 0.03 * b_i, fill=(b_i in (3, 6)), agogo_on=True, talking_on=True)
        add_chord_strings(buf, c_notes, t0, bar * 0.96, amp=0.30, attack=0.09, release=0.28, brightness=1.12, seed_base=7100 + b_i * 10)
        add_chord_brass(buf, c_notes[1:4], t0, bar * 0.90, amp=0.26, attack=0.07, release=0.22, brightness=1.10, is_horn=True, seed_base=7200 + b_i * 10)

    # Soaring Emotional Victory Melody (Horns + Trumpets + Octave Violins)
    v_mel = [
        (0, 0.0, "A4", 0.5), (0, 0.5, "D5", 2.5), (0, 3.0, "E5", 0.5), (0, 3.5, "F#5", 0.5),
        (1, 0.0, "A5", 1.5), (1, 1.5, "G5", 0.75), (1, 2.25, "F#5", 0.75), (1, 3.0, "E5", 1.0),
        (2, 0.0, "F#5", 1.5), (2, 1.5, "D5", 1.0), (2, 2.5, "B4", 0.75), (2, 3.25, "D5", 0.75),
        (3, 0.0, "E5", 1.5), (3, 1.5, "D5", 1.0), (3, 2.5, "B4", 1.5),
        (4, 0.0, "A4", 1.0), (4, 1.0, "D5", 1.0), (4, 2.0, "E5", 1.0), (4, 3.0, "F#5", 1.0),
        (5, 0.0, "A5", 1.5), (5, 1.5, "B5", 1.0), (5, 2.5, "A5", 1.5),
        (6, 0.0, "G5", 1.5), (6, 1.5, "F#5", 1.0), (6, 2.5, "E5", 1.5),
    ]
    for idx, (b_i, b_off, n_name, d_beats) in enumerate(v_mel):
        t_n = b_i * bar + b_off * beat
        d_s = d_beats * beat * 0.96
        br = synth_brass_note(note_to_hz(n_name), d_s, amp=0.34, attack_sec=0.05, release_sec=0.18, brightness=1.18, is_horn=False, voices=3, seed=7300 + idx)
        st = synth_string_note(note_to_hz(n_name), d_s, amp=0.28, attack_sec=0.05, release_sec=0.20, brightness=1.18, voices=4, seed=7400 + idx)
        add_voice(buf, br, t_n, pan=-0.10)
        add_voice(buf, st, t_n, pan=0.14)

    # Bar 7 (13.125s - 15.000s): Grand Final Resolved D Major Add9 + Golden Pearl Shimmer
    t_end = 7 * bar
    add_voice(buf, synth_sub_boom(freq_end=36.7, dur_sec=1.6, amp=0.88, seed=7501), t_end)
    add_voice(buf, synth_dunun(73.4, amp=0.70, damp=0.35, seed=7502), t_end, pan=-0.05)
    add_voice(buf, synth_djembe("slap", amp=0.55, seed=7503), t_end, pan=0.15)
    add_voice(buf, synth_cymbal_swell(swell_sec=0.4, tail_sec=1.6, crash_at_peak=True, amp=0.35, seed=7504), t_end - 0.35)
    add_chord_strings(buf, ["D2", "A2", "D3", "F#4", "A4", "D5", "E5"], t_end, 1.15, amp=0.36, attack=0.04, release=0.55, brightness=1.18, seed_base=7600)
    add_chord_brass(buf, ["D3", "A3", "D4", "F#4", "A4", "D5"], t_end, 1.05, amp=0.36, attack=0.04, release=0.55, brightness=1.22, is_horn=False, seed_base=7700)
    for idx, (dt, n_c) in enumerate([(0.02, "D5"), (0.14, "F#5"), (0.26, "A5"), (0.38, "E6"), (0.52, "A6")]):
        add_voice(buf, synth_pearl_bell(note_to_hz(n_c), amp=0.22, decay_sec=1.0), t_end + dt, pan=-0.25 + 0.14 * idx)

    wet = apply_hall_reverb(buf, wet_mix=0.30, rt60=2.1, brightness_hz=4400.0, wrap_loop=False, seed=305)
    return master_and_export_ogg(
        wet, os.path.join(OUT_DIR, "victory_theme.ogg"),
        target_peak_dbfs=-1.5, is_loop=False, fade_out_sec=0.45, sat_drive=1.14
    )


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    results = []
    print("Composing & synthesizing SANA PEARL music tracks...")
    for fn in [
        compose_intro_16s,
        compose_explore_loop,
        compose_stealth_loop,
        compose_chase_loop,
        compose_victory_theme,
    ]:
        res = fn()
        print(f"  -> {os.path.basename(res['file'])}: {res['duration_sec']}s | peak={res['peak_dbfs']} dBFS | rms={res['rms_dbfs']} dBFS | seam_diff={res['seam_diff']} (p95_step={res['p95_step']})")
        results.append(res)

    with open("/tmp/music_stats.json", "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
