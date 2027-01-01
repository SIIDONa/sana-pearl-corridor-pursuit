#!/usr/bin/env python3
"""
Studio-grade procedural acoustic synthesis & mastering engine for
SANA PEARL: CORRIDOR PURSUIT (SIIDONA ENTERTAINMENT | MELAX DIGITALS).

Provides:
- Bandlimited multi-voice orchestral strings (violin, viola, cello, bass, pizzicato)
- Formant-shaped expressive brass (French horn, trumpet, trombone choir)
- Ethereal golden pearl harmonic shimmer & celesta/chime bells
- Expressive West African percussion (djembe bass/tone/slap, dunun, talking drum, shekere, agogo)
- Cinematic sub-impact & bronze swell cymbals
- Stereo concert-hall impulse response convolution with exact cyclic loop pre-wrapping
- Analog warmth saturation, subsonic cleanup, safe peak normalization & OGG Vorbis encoding
"""

import os
import subprocess
import wave
import numpy as np
from scipy import signal

SR = 44100


def note_to_hz(note: str) -> float:
    """Convert pitch string like 'D4', 'Bb3', 'F#5' to frequency in Hz."""
    names = {
        "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3,
        "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8,
        "A": 9, "A#": 10, "Bb": 10, "B": 11,
    }
    if len(note) >= 3 and note[1] in ("#", "b"):
        pc, octv = note[:2], int(note[2:])
    else:
        pc, octv = note[0], int(note[1:])
    midi = 12 * (octv + 1) + names[pc]
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def make_buffer(duration_sec: float) -> np.ndarray:
    """Create stereo float64 buffer of exact length round(duration_sec * SR)."""
    n = int(round(duration_sec * SR))
    return np.zeros((n, 2), dtype=np.float64)


def pan_gains(pan: float) -> tuple[float, float]:
    """Constant-power stereo panning (-1.0 left .. +1.0 right)."""
    p = np.clip(pan, -1.0, 1.0)
    angle = (p + 1.0) * (np.pi / 4.0)
    return float(np.cos(angle)), float(np.sin(angle))


def add_voice(
    buf: np.ndarray,
    mono_or_stereo: np.ndarray,
    start_sec: float,
    gain: float = 1.0,
    pan: float = 0.0,
    wrap_loop: bool = False,
) -> None:
    """Mix a generated signal into stereo buffer at start_sec, optionally wrapping loop boundaries."""
    start_idx = int(round(start_sec * SR))
    n_buf = buf.shape[0]
    n_sig = mono_or_stereo.shape[0]
    if n_sig == 0:
        return

    if mono_or_stereo.ndim == 1:
        gl, gr = pan_gains(pan)
        sig = np.column_stack((mono_or_stereo * (gain * gl), mono_or_stereo * (gain * gr)))
    else:
        sig = mono_or_stereo * gain

    if wrap_loop:
        idx = (np.arange(n_sig) + start_idx) % n_buf
        # Handle case where n_sig > n_buf safely via np.add.at
        if n_sig <= n_buf and (start_idx % n_buf) + n_sig <= n_buf:
            s = start_idx % n_buf
            buf[s : s + n_sig] += sig
        else:
            np.add.at(buf, idx, sig)
    else:
        if start_idx >= n_buf:
            return
        if start_idx < 0:
            skip = -start_idx
            if skip >= n_sig:
                return
            sig = sig[skip:]
            start_idx = 0
            n_sig = sig.shape[0]
        end_idx = min(n_buf, start_idx + n_sig)
        copy_len = end_idx - start_idx
        if copy_len > 0:
            buf[start_idx:end_idx] += sig[:copy_len]


def butter_filter(sig: np.ndarray, cutoff, btype: str = "low", order: int = 2) -> np.ndarray:
    """Zero-artifact Butterworth filter supporting 1D or 2D (N, 2) signals."""
    nyq = 0.5 * SR
    if isinstance(cutoff, (tuple, list)):
        wn = [np.clip(c / nyq, 1e-4, 0.99) for c in cutoff]
    else:
        wn = float(np.clip(cutoff / nyq, 1e-4, 0.99))
    sos = signal.butter(order, wn, btype=btype, output="sos")
    return signal.sosfilt(sos, sig, axis=0)


def resonant_peak(sig: np.ndarray, freq: float, q: float = 2.0, gain_db: float = 4.0) -> np.ndarray:
    """Apply subtle warm peaking EQ boost/cut using biquad bandpass blend."""
    nyq = 0.5 * SR
    w0 = 2.0 * np.pi * np.clip(freq, 30.0, nyq * 0.9) / SR
    alpha = np.sin(w0) / (2.0 * q)
    A = 10.0 ** (gain_db / 40.0)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * np.cos(w0)
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * np.cos(w0)
    a2 = 1.0 - alpha / A
    b = np.array([b0, b1, b2]) / a0
    a = np.array([1.0, a1 / a0, a2 / a0])
    return signal.lfilter(b, a, sig, axis=0)


# ==============================================================================
#  STEREO CONCERT HALL IMPULSE RESPONSE & LOOP-SAFE CONVOLUTION REVERB
# ==============================================================================

_IR_CACHE: dict[tuple, np.ndarray] = {}


def make_hall_ir(
    rt60: float = 2.0,
    pre_delay_ms: float = 18.0,
    brightness_hz: float = 4200.0,
    seed: int = 101,
) -> np.ndarray:
    """Synthesize lush stereo concert hall impulse response with early reflections + warm tail."""
    key = (round(rt60, 2), round(pre_delay_ms, 1), round(brightness_hz, 0), seed)
    if key in _IR_CACHE:
        return _IR_CACHE[key]

    rng = np.random.default_rng(seed)
    n_ir = int(round((rt60 * 1.15 + pre_delay_ms * 0.001) * SR))
    t = np.arange(n_ir) / SR
    ir = np.zeros((n_ir, 2), dtype=np.float64)

    # Early reflections (distinct acoustic stage walls & ceiling)
    early_taps = [
        (0.011, 0.42, 0.18), (0.016, 0.16, 0.40),
        (0.023, 0.34, 0.25), (0.031, 0.21, 0.33),
        (0.042, 0.26, 0.19), (0.053, 0.15, 0.27),
        (0.067, 0.19, 0.14), (0.081, 0.12, 0.18),
    ]
    for td, gl, gr in early_taps:
        idx = int(round((td + pre_delay_ms * 0.001) * SR))
        if idx < n_ir:
            ir[idx, 0] += gl * (0.9 + 0.2 * rng.random())
            ir[idx, 1] += gr * (0.9 + 0.2 * rng.random())

    # Diffuse late tail: split into warm low-mid band + air-damped high band
    pre_n = int(round(pre_delay_ms * 0.001 * SR))
    noise_l = rng.standard_normal(n_ir)
    noise_r = rng.standard_normal(n_ir)
    # Cross-blend slightly for natural stereo correlation in low frequencies
    l_corr = 0.88 * noise_l + 0.12 * noise_r
    r_corr = 0.88 * noise_r + 0.12 * noise_l

    tau_low = rt60 / 6.91
    tau_high = (rt60 * 0.45) / 6.91
    env_low = np.exp(-np.maximum(0.0, t - pre_delay_ms * 0.001) / tau_low)
    env_high = np.exp(-np.maximum(0.0, t - pre_delay_ms * 0.001) / tau_high)
    fade_in = np.clip((t - pre_delay_ms * 0.001) / 0.045, 0.0, 1.0)
    env_low *= fade_in
    env_high *= fade_in
    env_low[:pre_n] = 0.0
    env_high[:pre_n] = 0.0

    low_tail = butter_filter(np.column_stack((l_corr, r_corr)), 900.0, "low", 2)
    high_tail = butter_filter(np.column_stack((noise_l, noise_r)), [900.0, brightness_hz], "band", 2)

    ir += 0.022 * low_tail * env_low[:, None]
    ir += 0.015 * high_tail * env_high[:, None]
    # High-pass IR slightly to prevent low sub rumble buildup in reverb
    ir = butter_filter(ir, 85.0, "high", 2)
    # Normalize IR energy cleanly
    energy = np.sqrt(np.sum(ir ** 2) / 2.0)
    if energy > 1e-9:
        ir /= (energy * 2.2)
    _IR_CACHE[key] = ir
    return ir


def apply_hall_reverb(
    dry: np.ndarray,
    wet_mix: float = 0.28,
    rt60: float = 2.0,
    brightness_hz: float = 4000.0,
    wrap_loop: bool = False,
    seed: int = 101,
) -> np.ndarray:
    """Apply lush stereo FFT convolution hall reverb; wraps tail cyclically when wrap_loop=True."""
    ir = make_hall_ir(rt60=rt60, brightness_hz=brightness_hz, seed=seed)
    n_dry = dry.shape[0]
    wet_l = signal.fftconvolve(dry[:, 0], ir[:, 0], mode="full")
    wet_r = signal.fftconvolve(dry[:, 1], ir[:, 1], mode="full")
    wet_full = np.column_stack((wet_l, wet_r))

    if wrap_loop:
        wet = np.zeros((n_dry, 2), dtype=np.float64)
        n_full = wet_full.shape[0]
        # Fold tail cleanly around modulo n_dry
        pos = 0
        while pos < n_full:
            chunk = min(n_dry, n_full - pos)
            wet[:chunk] += wet_full[pos : pos + chunk]
            pos += n_dry
    else:
        wet = wet_full[:n_dry]

    return dry * (1.0 - wet_mix * 0.35) + wet * wet_mix


# ==============================================================================
#  ORCHESTRAL INSTRUMENTS (WARM STRINGS, PIZZICATO, FRENCH HORNS, BRASS, PEARL)
# ==============================================================================

def synth_string_note(
    freq: float,
    dur_sec: float,
    amp: float = 0.35,
    attack_sec: float = 0.14,
    release_sec: float = 0.28,
    vibrato_hz: float = 5.1,
    vibrato_cents: float = 13.0,
    voices: int = 5,
    brightness: float = 1.0,
    seed: int = 1,
) -> np.ndarray:
    """Multi-voice bowed orchestral string section with warm body formants and vibrato."""
    rng = np.random.default_rng(seed)
    total_sec = dur_sec + release_sec
    n = int(round(total_sec * SR))
    t = np.arange(n) / SR

    # Smooth ADSR envelope
    att_n = max(1, int(round(attack_sec * SR)))
    rel_n = max(1, int(round(release_sec * SR)))
    sustain_end = max(att_n, n - rel_n)
    env = np.ones(n, dtype=np.float64)
    env[:att_n] = np.sin(0.5 * np.pi * (np.arange(att_n) / att_n)) ** 1.3
    if sustain_end < n:
        r_len = n - sustain_end
        env[sustain_end:] = np.cos(0.5 * np.pi * (np.arange(r_len) / r_len)) ** 1.4

    # Delayed smooth vibrato onset
    vib_ramp = np.clip((t - min(0.18, attack_sec * 1.2)) / 0.28, 0.0, 1.0)
    out = np.zeros((n, 2), dtype=np.float64)

    max_h = max(3, min(14, int((4800.0 * brightness) / max(freq, 55.0))))
    detunes = np.linspace(-7.5, 7.5, voices) + rng.uniform(-1.5, 1.5, voices)
    pans = np.linspace(-0.48, 0.48, voices)

    for v in range(voices):
        det_ratio = 2.0 ** (detunes[v] / 1200.0)
        vib_phase = rng.uniform(0, 2 * np.pi)
        v_hz = vibrato_hz + rng.uniform(-0.35, 0.35)
        vib_mod = 2.0 ** ((vibrato_cents * vib_ramp * np.sin(2 * np.pi * v_hz * t + vib_phase)) / 1200.0)
        inst_f = freq * det_ratio * vib_mod
        base_phase = np.cumsum(2 * np.pi * inst_f / SR) + rng.uniform(0, 2 * np.pi)

        voice_sig = np.zeros(n, dtype=np.float64)
        for k in range(1, max_h + 1):
            # Warm bowed string spectral slope with softer upper partials
            hk_amp = (1.0 / (k ** 1.22)) * (0.65 + 0.35 * np.cos(k * 0.4))
            if k > 6:
                hk_amp *= np.exp(-0.22 * (k - 6))
            voice_sig += hk_amp * np.sin(k * base_phase)

        # Subtle rosin bow whisper during attack
        bow_noise = butter_filter(rng.standard_normal(n), [900.0, 2800.0], "band", 2)
        bow_env = np.exp(-t / max(0.03, attack_sec * 0.8)) * 0.045
        voice_sig += bow_noise * bow_env

        gl, gr = pan_gains(pans[v])
        out[:, 0] += voice_sig * gl
        out[:, 1] += voice_sig * gr

    out /= np.sqrt(voices)
    # Apply warm cello/violin body resonance & smooth top presence
    cutoff = min(7800.0, max(2400.0, freq * 9.5 * brightness))
    out = butter_filter(out, cutoff, "low", 2)
    out = resonant_peak(out, 270.0, q=1.3, gain_db=2.0)
    out = resonant_peak(out, 2400.0, q=1.2, gain_db=1.8 * brightness)
    out *= (env[:, None] * amp * 0.46)
    return out


def synth_pizzicato(
    freq: float,
    amp: float = 0.35,
    decay_sec: float = 0.42,
    seed: int = 1,
) -> np.ndarray:
    """Warm wooden orchestral pizzicato string pluck (cello/viola)."""
    rng = np.random.default_rng(seed)
    n = int(round((decay_sec * 2.4 + 0.08) * SR))
    t = np.arange(n) / SR

    # Slight initial pitch drop from finger pluck tension
    f_curve = freq * (1.0 + 0.015 * np.exp(-t / 0.018))
    phase = np.cumsum(2 * np.pi * f_curve / SR)

    sig = np.zeros(n, dtype=np.float64)
    for k in range(1, 9):
        tau_k = decay_sec / (1.0 + 0.42 * (k ** 1.45))
        hk_amp = 1.0 / (k ** 1.35)
        sig += hk_amp * np.sin(k * phase + rng.uniform(0, 0.3)) * np.exp(-t / tau_k)

    # Finger-on-wood pluck thump
    pluck_noise = butter_filter(rng.standard_normal(n), [160.0, 950.0], "band", 2)
    sig += pluck_noise * np.exp(-t / 0.012) * 0.25

    att = np.clip(t / 0.004, 0.0, 1.0)
    fade_out = np.clip((n / SR - t) / 0.04, 0.0, 1.0)
    sig *= att * fade_out
    sig = resonant_peak(sig, min(420.0, max(160.0, freq * 1.8)), q=1.5, gain_db=3.0)
    return sig * (amp * 0.65)


def synth_brass_note(
    freq: float,
    dur_sec: float,
    amp: float = 0.42,
    attack_sec: float = 0.085,
    release_sec: float = 0.22,
    brightness: float = 1.0,
    is_horn: bool = True,
    voices: int = 3,
    seed: int = 1,
) -> np.ndarray:
    """
    Expressive French horn or heroic brass choir note with lip-scoop attack,
    dynamic brass-bell harmonic bloom, and warm unison ensemble chorus.
    """
    rng = np.random.default_rng(seed)
    total_sec = dur_sec + release_sec
    n = int(round(total_sec * SR))
    t = np.arange(n) / SR

    att_n = max(1, int(round(attack_sec * SR)))
    rel_n = max(1, int(round(release_sec * SR)))
    sustain_end = max(att_n, n - rel_n)

    env = np.ones(n, dtype=np.float64)
    env[:att_n] = np.sin(0.5 * np.pi * (np.arange(att_n) / att_n)) ** 1.15
    if sustain_end < n:
        r_len = n - sustain_end
        env[sustain_end:] = np.cos(0.5 * np.pi * (np.arange(r_len) / r_len)) ** 1.3

    # Dynamic brassiness bloom envelope (upper harmonics swell slightly after fundamental)
    bloom = np.clip((t - attack_sec * 0.25) / max(0.06, attack_sec * 1.3), 0.0, 1.0)
    bloom = bloom ** 1.2 * env

    # Characteristic brass lip-scoop into pitch + warm vibrato
    scoop = 2.0 ** ((-28.0 * np.exp(-t / 0.032)) / 1200.0)
    vib_ramp = np.clip((t - 0.22) / 0.30, 0.0, 1.0)

    out = np.zeros((n, 2), dtype=np.float64)
    detunes = np.linspace(-5.0, 5.0, voices) + rng.uniform(-1.0, 1.0, voices)
    pans = np.linspace(-0.32, 0.32, voices) if voices > 1 else [0.0]

    max_h = 11 if is_horn else 14
    horn_roll = 1.35 if is_horn else 1.05

    for v in range(voices):
        det_r = 2.0 ** (detunes[v] / 1200.0)
        v_hz = 4.7 + rng.uniform(-0.3, 0.3)
        vib = 2.0 ** ((9.0 * vib_ramp * np.sin(2 * np.pi * v_hz * t + rng.uniform(0, 6.28))) / 1200.0)
        inst_f = freq * det_r * scoop * vib
        phase = np.cumsum(2 * np.pi * inst_f / SR) + rng.uniform(0, 6.28)

        # Fundamental & 2nd harmonic follow main env; upper brass partials follow bloom!
        vsig = 1.0 * np.sin(phase) * env + 0.72 * np.sin(2 * phase) * (0.45 * env + 0.55 * bloom)
        for k in range(3, max_h + 1):
            w = (1.0 / (k ** horn_roll)) * (0.55 + 0.45 * brightness)
            # Formant peak around 550-950 Hz for horn, 900-1700 Hz for trumpet/ensemble
            hk_hz = freq * k
            center_formant = 680.0 if is_horn else 1250.0
            formant = np.exp(-0.5 * ((np.log2(max(hk_hz, 40.0) / center_formant)) / 1.15) ** 2)
            vsig += (w * (0.45 + 0.85 * formant)) * np.sin(k * phase) * bloom

        # Breath chuff transient on attack
        breath = butter_filter(rng.standard_normal(n), [350.0, 1800.0], "band", 2)
        vsig += breath * np.exp(-t / 0.035) * 0.065

        gl, gr = pan_gains(pans[v])
        out[:, 0] += vsig * gl
        out[:, 1] += vsig * gr

    out /= np.sqrt(voices)
    lp_hz = (3400.0 if is_horn else 5800.0) * (0.80 + 0.35 * brightness)
    out = butter_filter(out, min(8200.0, lp_hz), "low", 2)
    out = resonant_peak(out, 540.0 if is_horn else 1150.0, q=1.2, gain_db=2.4)
    return out * (amp * 0.44)


def synth_pearl_bell(
    freq: float,
    amp: float = 0.30,
    decay_sec: float = 1.6,
    shimmer: float = 1.0,
) -> np.ndarray:
    """Warm crystalline golden pearl chime / celesta bell harmonic voice."""
    n = int(round((decay_sec * 2.5 + 0.1) * SR))
    t = np.arange(n) / SR
    sig = np.zeros(n, dtype=np.float64)

    # Pure harmonic celesta + slight bell-like 4th partial shimmer
    partials = [
        (1.0, 1.0, 1.0),
        (2.0, 0.48, 0.72),
        (3.0, 0.22, 0.50),
        (4.006, 0.14 * shimmer, 0.38),
        (5.98, 0.06 * shimmer, 0.25),
    ]
    for ratio, p_amp, d_mult in partials:
        tau = decay_sec * d_mult
        # Subtle warm beating on upper partials
        beat = 1.0 + 0.08 * shimmer * np.sin(2 * np.pi * 3.2 * t)
        sig += p_amp * np.sin(2 * np.pi * freq * ratio * t) * np.exp(-t / tau) * beat

    # Soft felt mallet attack transient
    att = np.clip(t / 0.004, 0.0, 1.0)
    fade = np.clip((n / SR - t) / 0.08, 0.0, 1.0)
    return sig * att * fade * (amp * 0.52)


def synth_pearl_pad(
    freqs: list[float],
    dur_sec: float,
    amp: float = 0.18,
    attack_sec: float = 0.65,
    release_sec: float = 0.90,
) -> np.ndarray:
    """Lush ethereal harmonic pad for mysterious shimmer & golden pearl swells."""
    total_sec = dur_sec + release_sec
    n = int(round(total_sec * SR))
    t = np.arange(n) / SR

    att_n = max(1, int(round(attack_sec * SR)))
    rel_n = max(1, int(round(release_sec * SR)))
    sustain_end = max(att_n, n - rel_n)
    env = np.ones(n, dtype=np.float64)
    env[:att_n] = np.sin(0.5 * np.pi * (np.arange(att_n) / att_n)) ** 1.5
    if sustain_end < n:
        r_len = n - sustain_end
        env[sustain_end:] = np.cos(0.5 * np.pi * (np.arange(r_len) / r_len)) ** 1.5

    out = np.zeros((n, 2), dtype=np.float64)
    for i, f in enumerate(freqs):
        pan = -0.35 + 0.70 * (i / max(1, len(freqs) - 1))
        gl, gr = pan_gains(pan)
        # Dual detuned glass-warmth voices
        lfo = 1.0 + 0.002 * np.sin(2 * np.pi * (0.35 + 0.1 * i) * t)
        p1 = np.cumsum(2 * np.pi * f * 0.998 * lfo / SR)
        p2 = np.cumsum(2 * np.pi * f * 1.002 / SR)
        v = (0.55 * np.sin(p1) + 0.55 * np.sin(p2) + 0.18 * np.sin(2 * p1) + 0.06 * np.sin(3 * p2))
        # Slow harmonic shimmer breathing
        breath = 0.85 + 0.15 * np.sin(2 * np.pi * (0.28 + 0.07 * i) * t)
        out[:, 0] += v * breath * gl
        out[:, 1] += v * breath * gr

    out /= np.sqrt(max(1, len(freqs)))
    return out * (env[:, None] * amp * 0.45)


# ==============================================================================
#  WEST AFRICAN PERCUSSION & CINEMATIC DRUMS
# ==============================================================================

def synth_djembe(hit_type: str = "tone", amp: float = 0.55, pitch_mult: float = 1.0, seed: int = 1) -> np.ndarray:
    """
    Physical modal synthesis of West African Djembe:
    - 'bass': deep warm goblet resonance (~76 Hz) + soft palm thump
    - 'tone': open melodic membrane (~205 Hz) + clean skin tap
    - 'slap': crisp high rim snap (~380 Hz + 1.5-4.5kHz goat-skin crack)
    """
    rng = np.random.default_rng(seed)
    if hit_type == "bass":
        dur = 0.46
        n = int(round(dur * SR))
        t = np.arange(n) / SR
        f = (76.0 * pitch_mult) * (1.0 + 0.72 * np.exp(-t / 0.022))
        ph = np.cumsum(2 * np.pi * f / SR)
        body = (
            1.0 * np.sin(ph) * np.exp(-t / 0.14)
            + 0.35 * np.sin(1.58 * ph) * np.exp(-t / 0.065)
            + 0.14 * np.sin(2.14 * ph) * np.exp(-t / 0.035)
        )
        palm = butter_filter(rng.standard_normal(n), [90.0, 420.0], "band", 2) * np.exp(-t / 0.014) * 0.55
        sig = (body + palm) * np.clip(t / 0.0025, 0.0, 1.0)
    elif hit_type == "slap":
        dur = 0.24
        n = int(round(dur * SR))
        t = np.arange(n) / SR
        f = (365.0 * pitch_mult) * (1.0 + 0.42 * np.exp(-t / 0.010))
        ph = np.cumsum(2 * np.pi * f / SR)
        ring = (
            0.65 * np.sin(ph) * np.exp(-t / 0.042)
            + 0.45 * np.sin(1.59 * ph) * np.exp(-t / 0.028)
            + 0.30 * np.sin(2.38 * ph) * np.exp(-t / 0.018)
        )
        crack = butter_filter(rng.standard_normal(n), [1200.0, 6200.0], "band", 2) * np.exp(-t / 0.013) * 1.28
        sig = (ring + crack) * np.clip(t / 0.0012, 0.0, 1.0)
    else:  # "tone"
        dur = 0.34
        n = int(round(dur * SR))
        t = np.arange(n) / SR
        f = (205.0 * pitch_mult) * (1.0 + 0.38 * np.exp(-t / 0.015))
        ph = np.cumsum(2 * np.pi * f / SR)
        ring = (
            0.95 * np.sin(ph) * np.exp(-t / 0.095)
            + 0.42 * np.sin(1.59 * ph) * np.exp(-t / 0.055)
            + 0.22 * np.sin(2.13 * ph) * np.exp(-t / 0.032)
            + 0.12 * np.sin(2.65 * ph) * np.exp(-t / 0.020)
        )
        tap = butter_filter(rng.standard_normal(n), [550.0, 2200.0], "band", 2) * np.exp(-t / 0.011) * 0.48
        sig = (ring + tap) * np.clip(t / 0.0015, 0.0, 1.0)

    fade = np.clip((n / SR - t) / 0.02, 0.0, 1.0)
    return sig * fade * (amp * 0.72)


def synth_dunun(freq: float = 64.0, amp: float = 0.70, damp: float = 0.26, seed: int = 1) -> np.ndarray:
    """Deep cylindrical West African Dunun bass drum with cowhide resonance & stick thump."""
    rng = np.random.default_rng(seed)
    dur = damp * 2.8 + 0.15
    n = int(round(dur * SR))
    t = np.arange(n) / SR

    f = freq * (1.0 + 0.55 * np.exp(-t / 0.028))
    ph = np.cumsum(2 * np.pi * f / SR)
    body = (
        1.0 * np.sin(ph) * np.exp(-t / damp)
        + 0.32 * np.sin(1.55 * ph) * np.exp(-t / (damp * 0.48))
        + 0.16 * np.sin(2.12 * ph) * np.exp(-t / (damp * 0.25))
    )
    stick = butter_filter(rng.standard_normal(n), [180.0, 900.0], "band", 2) * np.exp(-t / 0.014) * 0.42
    sig = (body + stick) * np.clip(t / 0.0025, 0.0, 1.0)
    fade = np.clip((dur - t) / 0.04, 0.0, 1.0)
    return sig * fade * (amp * 0.78)


def synth_talking_drum(
    f_start: float = 175.0,
    f_peak: float = 275.0,
    f_end: float = 210.0,
    dur_sec: float = 0.32,
    amp: float = 0.48,
    seed: int = 1,
) -> np.ndarray:
    """Expressive West African Tama / Talking Drum with authentic pitch-bend glide."""
    rng = np.random.default_rng(seed)
    n = int(round((dur_sec + 0.06) * SR))
    t = np.arange(n) / SR

    # Smooth S-curve pitch inflection simulating arm pressure on tension cords
    u = np.clip(t / max(0.08, dur_sec * 0.65), 0.0, 1.0)
    rise = 0.5 - 0.5 * np.cos(np.pi * np.clip(u * 1.4, 0.0, 1.0))
    fall = 0.5 - 0.5 * np.cos(np.pi * np.clip((t - dur_sec * 0.45) / max(0.06, dur_sec * 0.55), 0.0, 1.0))
    f = f_start + (f_peak - f_start) * rise + (f_end - f_peak) * fall
    # Slight initial membrane stretch transient
    f *= (1.0 + 0.16 * np.exp(-t / 0.012))

    ph = np.cumsum(2 * np.pi * f / SR)
    body = (
        1.0 * np.sin(ph) * np.exp(-t / (dur_sec * 0.62))
        + 0.38 * np.sin(1.62 * ph) * np.exp(-t / (dur_sec * 0.32))
        + 0.16 * np.sin(2.31 * ph) * np.exp(-t / (dur_sec * 0.18))
    )
    tap = butter_filter(rng.standard_normal(n), [450.0, 1850.0], "band", 2) * np.exp(-t / 0.010) * 0.45
    sig = (body + tap) * np.clip(t / 0.002, 0.0, 1.0)
    fade = np.clip((n / SR - t) / 0.03, 0.0, 1.0)
    return sig * fade * (amp * 0.65)


def synth_shekere(accent: float = 1.0, dur_sec: float = 0.085, seed: int = 1) -> np.ndarray:
    """Organic gourd-and-bead Shekere shaker stroke with crisp natural grain bursts."""
    rng = np.random.default_rng(seed)
    n = int(round((dur_sec + 0.03) * SR))
    t = np.arange(n) / SR

    # Micro-bead rattle modulation (simulates dozens of seeds hitting calabash gourd)
    raw = rng.standard_normal(n)
    grain_mod = 0.55 + 0.45 * np.abs(butter_filter(rng.standard_normal(n), 180.0, "low", 2))
    gourd = butter_filter(raw * grain_mod, [1600.0, 7600.0], "band", 2)
    gourd = resonant_peak(gourd, 2800.0, q=1.5, gain_db=3.8)

    # Push-pull stroke envelope
    att = 0.007 if accent > 0.7 else 0.015
    env = np.clip(t / att, 0.0, 1.0) * np.exp(-np.maximum(0.0, t - att) / (dur_sec * 0.44))
    fade = np.clip((n / SR - t) / 0.015, 0.0, 1.0)
    return gourd * env * fade * (0.29 * accent)


def synth_agogo(high: bool = True, amp: float = 0.30, base_hz: float = 587.33) -> np.ndarray:
    """Hand-forged Agogo double bell tuned harmonically to the soundtrack key."""
    freq = base_hz * (1.3348 if high else 1.0)  # ~G5 / D5 fourth interval
    dur = 0.34 if high else 0.42
    n = int(round(dur * SR))
    t = np.arange(n) / SR

    partials = [
        (1.0, 1.0, 0.14),
        (2.01, 0.45, 0.09),
        (2.96, 0.22, 0.055),
        (4.15, 0.10, 0.032),
    ]
    sig = np.zeros(n, dtype=np.float64)
    for r, a, tau in partials:
        sig += a * np.sin(2 * np.pi * freq * r * t) * np.exp(-t / tau)
    att = np.clip(t / 0.0015, 0.0, 1.0)
    fade = np.clip((dur - t) / 0.025, 0.0, 1.0)
    return sig * att * fade * (amp * 0.36)


def synth_sub_boom(freq_end: float = 42.0, dur_sec: float = 2.2, amp: float = 0.85, seed: int = 1) -> np.ndarray:
    """Deep cinematic sub-bass impact boom with taiko drum transient & low-mid air bloom."""
    rng = np.random.default_rng(seed)
    n = int(round(dur_sec * SR))
    t = np.arange(n) / SR

    f = freq_end + (115.0 - freq_end) * np.exp(-t / 0.045) + 45.0 * np.exp(-t / 0.14)
    ph = np.cumsum(2 * np.pi * f / SR)
    sub = np.sin(ph) * np.exp(-t / 0.72) + 0.32 * np.sin(2 * ph) * np.exp(-t / 0.25)

    # Punchy cinematic drum skin crack + low thunder bloom
    impact = butter_filter(rng.standard_normal(n), [70.0, 620.0], "band", 2) * np.exp(-t / 0.055) * 0.75
    bloom = butter_filter(rng.standard_normal(n), [45.0, 240.0], "band", 2) * np.exp(-t / 0.35) * 0.45
    sig = (sub + impact + bloom) * np.clip(t / 0.003, 0.0, 1.0)
    fade = np.clip((dur_sec - t) / 0.15, 0.0, 1.0)
    return sig * fade * (amp * 0.75)


def synth_cymbal_swell(swell_sec: float = 1.6, tail_sec: float = 1.4, crash_at_peak: bool = True, amp: float = 0.28, seed: int = 1) -> np.ndarray:
    """Warm orchestral bronze cymbal swell & optional gentle crash wash."""
    rng = np.random.default_rng(seed)
    total = swell_sec + tail_sec
    n = int(round(total * SR))
    t = np.arange(n) / SR

    # Dense inharmonic bronze shimmer + filtered pink/white noise
    noise_l = butter_filter(rng.standard_normal(n), [1800.0, 8200.0], "band", 2)
    noise_r = butter_filter(rng.standard_normal(n), [1800.0, 8200.0], "band", 2)
    metal = np.zeros((n, 2), dtype=np.float64)
    for k, mf in enumerate([1640, 2190, 2870, 3540, 4410, 5620]):
        ph = 2 * np.pi * mf * t + rng.uniform(0, 6.28)
        pan = -0.4 + 0.8 * (k / 5.0)
        gl, gr = pan_gains(pan)
        s = np.sin(ph) * 0.16
        metal[:, 0] += s * gl
        metal[:, 1] += s * gr

    raw = np.column_stack((noise_l, noise_r)) * 0.8 + metal * 0.35

    env = np.zeros(n, dtype=np.float64)
    pk_idx = int(round(swell_sec * SR))
    if pk_idx > 0:
        u = np.arange(pk_idx) / pk_idx
        env[:pk_idx] = u ** 2.4
    if pk_idx < n:
        dt = np.arange(n - pk_idx) / SR
        tau = 0.65 if crash_at_peak else 0.22
        peak_val = 1.0 if crash_at_peak else 0.65
        env[pk_idx:] = peak_val * np.exp(-dt / tau)

    fade = np.clip((total - t) / 0.12, 0.0, 1.0)
    return raw * (env * fade * amp * 0.36)[:, None]


# ==============================================================================
#  MASTERING, NORMALIZATION, LOOP SEAM SMOOTHING & OGG EXPORT
# ==============================================================================

def master_and_export_ogg(
    stereo_buf: np.ndarray,
    out_ogg_path: str,
    target_peak_dbfs: float = -1.5,
    is_loop: bool = False,
    fade_out_sec: float = 0.0,
    sat_drive: float = 1.12,
    warm_lp_hz: float = 14500.0,
    ogg_quality: float = 7.5,
) -> dict:
    """
    Master stereo float64 audio safely (subsonic HPF, warm LPF, gentle tape saturation,
    exact peak normalization, seamless boundary validation) and encode 44.1kHz OGG Vorbis.
    """
    os.makedirs(os.path.dirname(out_ogg_path), exist_ok=True)
    x = stereo_buf.astype(np.float64).copy()

    # Subsonic cleanup (avoid cyclic filter transient on loops by circular padding)
    if is_loop:
        pad = min(len(x) // 2, SR)
        x_ext = np.concatenate((x[-pad:], x, x[:pad]), axis=0)
        x_ext = butter_filter(x_ext, 26.0, "high", 2)
        if warm_lp_hz < 20000.0:
            x_ext = butter_filter(x_ext, warm_lp_hz, "low", 2)
        x = x_ext[pad : pad + len(x)]
    else:
        x = butter_filter(x, 26.0, "high", 2)
        if warm_lp_hz < 20000.0:
            x = butter_filter(x, warm_lp_hz, "low", 2)

    # Soft analog-style saturation (glues peaks warmly without harsh clipping)
    if sat_drive > 1.0:
        peak_pre = np.max(np.abs(x))
        if peak_pre > 1e-9:
            norm_x = x / max(peak_pre, 1.0)
            x = np.tanh(norm_x * sat_drive) / np.tanh(sat_drive) * max(peak_pre, 1.0)

    # Optional clean end fade-out for one-shot tracks
    if fade_out_sec > 0.0 and not is_loop:
        fn = min(len(x), int(round(fade_out_sec * SR)))
        if fn > 1:
            ramp = np.cos(0.5 * np.pi * (np.arange(fn) / (fn - 1))) ** 1.2
            x[-fn:] *= ramp[:, None]
            x[-1] = 0.0

    # Peak normalize safely to target_peak_dbfs
    peak = float(np.max(np.abs(x)))
    target_amp = 10.0 ** (target_peak_dbfs / 20.0)
    if peak > 1e-9:
        x *= (target_amp / peak)

    # For loops: tiny 1.5ms micro-blend across seam to guarantee absolute continuity after encoding
    if is_loop and len(x) > 512:
        seam_n = int(round(0.0015 * SR))
        avg_edge = 0.5 * (x[0] + x[-1])
        w = np.linspace(1.0, 0.0, seam_n)[:, None]
        x[:seam_n] = x[:seam_n] * (1.0 - w) + avg_edge * w
        x[-seam_n:] = x[-seam_n:] * (1.0 - w[::-1]) + avg_edge * w[::-1]

    # Quantize to 16-bit PCM WAV temporarily, encode to OGG Vorbis with ffmpeg
    x_clipped = np.clip(x, -0.9999, 0.9999)
    pcm16 = np.round(x_clipped * 32767.0).astype(np.int16)

    wav_tmp = out_ogg_path + ".tmp.wav"
    with wave.open(wav_tmp, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm16.tobytes())

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", wav_tmp,
            "-ar", str(SR), "-ac", "2",
            "-c:a", "libvorbis", "-q:a", str(ogg_quality),
            out_ogg_path,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    os.remove(wav_tmp)

    # Verify decoded OGG back in Python for true decoded peak, RMS, duration, and loop seam
    dec_wav = out_ogg_path + ".dec.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-i", out_ogg_path, dec_wav],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    with wave.open(dec_wav, "rb") as wf:
        n_frames = wf.getnframes()
        dec = np.frombuffer(wf.readframes(n_frames), dtype=np.int16).reshape(-1, 2).astype(np.float64) / 32767.0
    os.remove(dec_wav)

    dec_peak = float(np.max(np.abs(dec)))
    dec_peak_db = 20.0 * np.log10(max(dec_peak, 1e-9))
    dec_rms = float(np.sqrt(np.mean(dec ** 2)))
    dec_rms_db = 20.0 * np.log10(max(dec_rms, 1e-9))
    seam_diff = float(np.max(np.abs(dec[-1] - dec[0])))
    normal_step = float(np.percentile(np.abs(np.diff(dec, axis=0)), 95))

    return {
        "file": out_ogg_path,
        "samples": n_frames,
        "duration_sec": round(n_frames / SR, 4),
        "peak_dbfs": round(dec_peak_db, 2),
        "rms_dbfs": round(dec_rms_db, 2),
        "clipped": dec_peak >= 0.9999,
        "seam_diff": round(seam_diff, 5),
        "p95_step": round(normal_step, 5),
    }
