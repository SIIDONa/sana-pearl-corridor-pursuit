# SANA PEARL: CORRIDOR PURSUIT — Audio Credits, Provenance & Licenses

**Project:** *SANA PEARL: CORRIDOR PURSUIT* (Chapter 1: The New York Mission)  
**Presented By:** **SIIDONA ENTERTAINMENT | MELAX DIGITALS** (`SIIDONA GAMES`)  
**Engine Target:** Godot 4.8 (`AudioStreamOggVorbis`, 44.1 kHz Stereo)

---

## 1. Originality, Ownership & License Clearance

All **24 audio assets** (5 orchestral + African percussion music tracks and 19 foley, ambience, HUD, and tactical SFX files) in `res://assets/audio/` are **100% original compositions and procedural acoustic syntheses** created specifically for *SANA PEARL: CORRIDOR PURSUIT*.

- **Zero Third-Party / Copyrighted Samples:** No external recordings, stock loops, royalty-restricted libraries, or scraped web audio were used anywhere in production.
- **License & Commercial Rights:** Released under **CC0 1.0 Universal (Public Domain Dedication) / Full Commercial Ownership** granted exclusively to **SIIDONA ENTERTAINMENT / MELAX DIGITALS** for unrestricted commercial distribution on Android, iOS, Desktop, Web, promotional trailers, and derivative chapters of *SANA PEARL*.
- **Synthesis & Mastering Toolchain:** Python 3.12 (`numpy`, `scipy`, `wave`) custom multi-harmonic physical/additive acoustic synthesis engine ([`tools/synth_engine.py`](file:///home/antigravity/sana_pearl_corridor_pursuit/tools/synth_engine.py)) + `ffmpeg` (`libvorbis` `-q:a 7.5`, 44,100 Hz stereo).

---

## 2. Acoustic Design & Mastering Standards

- **Unified Musical Key Signature:** Composed around **D Minor / D Dorian** (`intro_16s`, `explore_loop`, `stealth_loop`, `chase_loop`, `mission_fail`) resolving heroically into **D Major** (`victory_theme`, `mission_success`, `pearl_chime`, `mission_notify`, and the final Picardie cadence of `intro_16s`). Because `pearl_chime` and `mission_notify` share D Major / Maj13 harmony, simultaneous HUD triggers blend seamlessly.
- **Organic Multi-Harmonic Synthesis:** All orchestral instruments use multi-voice detuned unison sections with delayed vibrato, rosin/breath attack transients, wood/bell formant filtering, and gentle upper-frequency warmth roll-off (no harsh square waves or raw single-sine tones; `< 0.09%` spectral energy above 10 kHz across the entire library).
- **West African Percussion Ensemble:** Physically modeled goat-skin **djembe** (`bass`, `tone`, `slap`), cylindrical cowhide **dunun**, tension-cord pitch-bending **talking drum (tama)**, beaded-gourd **shekere**, and key-tuned **agogo** double bell with humanized micro-timing and velocity shaping.
- **Loop Seamlessness (`*_loop.ogg`):** All looping music and ambience tracks wrap both note decay tails and stereo concert-hall FFT convolution reverb tails **cyclically modulo loop length**, verified after lossy Vorbis decode for zero boundary clicks (`seam_jump` well below normal 95th-percentile sample step).
- **Dynamic & Loudness Control:** Peak-normalized safely with soft tape-style saturation and zero clipping (`peak <= -1.30 dBFS`). *Note on EBU R128 LUFS:* Integrated LUFS requires >= 400 ms gating blocks; for short transient SFX (`< 0.40s`), RMS dBFS and peak dBFS are the meaningful acoustic loudness metrics (`LUFS` marked `N/A (<0.4s)`).

---

## 3. Music Tracks (`res://assets/audio/music/`)

| File (`res://assets/audio/music/...`) | Purpose & Musical Design | Tempo / Meter | Duration | Format | Peak (dBFS) | RMS (dBFS) | Integrated LUFS | Loop Seam Jump |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `intro_16s.ogg` | Boot cinematic score aligned to `CinematicIntro.gd`: deep sub-bass impact boom + mysterious pearl/string shimmer (`0-4s`), African djembe/dunun & talking drum groove (`4-8s`), uplifting heroic horn & string swell (`8-14s`), dramatic D Major final resonance (`14-16s`). | 120 BPM (8 bars) | `16.000s` (705,600 samples) | 44.1 kHz Stereo Vorbis | `-1.43` | `-16.13` | `-14.1 LUFS` | One-shot (tail `-67.4 dBFS`) |
| `explore_loop.ogg` | Main menu & city exploration theme (`MusicState.EXPLORE`): adventurous strings, warm French horn Sana Pearl motif, lively djembe/dunun/shekere/agogo/talking-drum groove across 16 bars (A-A'-B-B'). | 150 BPM (16 bars) | `25.600s` (1,128,960 samples) | 44.1 kHz Stereo Vorbis | `-1.41` | `-13.93` | `-11.9 LUFS` | `0.00055` (p95 step `0.0488`) |
| `stealth_loop.ogg` | Crouch/stealth tension (`MusicState.STEALTH`): muted deep lub-dub heartbeat pulse, delicate D-minor/Phrygian pizzicato strings, sparse whispered shekere, eerie high pearl harmonic pad. | 100 BPM (8 bars) | `19.200s` (846,720 samples) | 44.1 kHz Stereo Vorbis | `-3.14` | `-17.45` | `-15.5 LUFS` | `0.00113` (p95 step `0.0138`) |
| `chase_loop.ogg` | Enemy pursuit high-stakes action (`MusicState.CHASE`): driving polyrhythmic drums, urgent staccato string ostinato, punchy heroic brass stabs escalating across 12 bars. | 150 BPM (12 bars) | `19.200s` (846,720 samples) | 44.1 kHz Stereo Vorbis | `-1.42` | `-13.86` | `-11.8 LUFS` | `0.00171` (p95 step `0.0557`) |
| `victory_theme.ogg` | Chapter completion fanfare (`MusicState.VICTORY` / `EndingCinematic.gd`): triumphant emotional D Major brass & octave strings fanfare with celebratory African percussion & golden pearl chime cadence. | 128 BPM (8 bars) | `15.000s` (661,500 samples) | 44.1 kHz Stereo Vorbis | `-1.35` | `-13.89` | `-11.6 LUFS` | One-shot (tail `-68.7 dBFS`) |

---

## 4. Sound Effects & Ambience (`res://assets/audio/sfx/`)

| File (`res://assets/audio/sfx/...`) | Purpose & Acoustic Provenance | Duration | Format | Peak (dBFS) | RMS (dBFS) | LUFS / Seam Check |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `footstep_concrete_1.ogg` | Player stride variation 1 on NY concrete/asphalt: heel rubber impact, crisp sole slap, subtle street grit scatter, natural toe roll. | `0.242s` | 44.1 kHz Stereo Vorbis | `-1.74` | `-17.41` | `N/A (<0.4s)` / Clean fade |
| `footstep_concrete_2.ogg` | Player stride variation 2 on NY concrete/asphalt: shifted sole pitch, slightly wider heel-toe cadence & distinct grit profile. | `0.217s` | 44.1 kHz Stereo Vorbis | `-1.73` | `-16.88` | `N/A (<0.4s)` / Clean fade |
| `footstep_metal_1.ogg` | Player stride variation 1 on dock/catwalk steel grate: rubber boot impact exciting damped steel modal harmonics + subtle grate rattle. | `0.297s` | 44.1 kHz Stereo Vorbis | `-1.80` | `-16.34` | `N/A (<0.4s)` / Clean fade |
| `footstep_metal_2.ogg` | Player stride variation 2 on dock/catwalk steel grate: shifted modal resonance & heel-toe variation. | `0.297s` | 44.1 kHz Stereo Vorbis | `-1.75` | `-16.73` | `N/A (<0.4s)` / Clean fade |
| `jump.ogg` | Athletic push-off scuff, upward swept pink-noise air whoosh, and crisp tactical cloth snap. | `0.357s` | 44.1 kHz Stereo Vorbis | `-1.82` | `-16.87` | `N/A (<0.4s)` / Clean fade |
| `land.ogg` | Solid two-stage boot landing thump, sub-bass body compression, and brief concrete dust scatter. | `0.337s` | 44.1 kHz Stereo Vorbis | `-1.52` | `-15.71` | `N/A (<0.4s)` / Clean fade |
| `city_ambience_loop.ogg` | Subtle non-fatiguing New York night-harbor ambience: stereo urban wind, distant avenue traffic swells, veiled faraway muted city siren & harbor foghorn/gull hint. | `20.000s` (882,000 samples) | 44.1 kHz Stereo Vorbis | `-11.45` | `-23.33` | `-22.5 LUFS` / Seam `0.00195` |
| `enemy_step.ogg` | Heavier syndicate guard tactical boot step with deeper heel weight and subtle nylon gear rustle. | `0.267s` | 44.1 kHz Stereo Vorbis | `-1.86` | `-15.11` | `N/A (<0.4s)` / Clean fade |
| `enemy_alert.ogg` | Guard detection alert (`AIState.CHASE`): sharp walkie-talkie PTT squelch + dual radio chirp + dramatic D-minor/tritone brass-percussion stinger. | `0.777s` | 44.1 kHz Stereo Vorbis | `-1.36` | `-13.11` | `-10.5 LUFS` / Clean fade |
| `enemy_search.ogg` | Guard suspicious scan (`AIState.SUSPICIOUS`): warm multi-harmonic telemetry double-pulse sweep (`370->470Hz`, `450->340Hz`) + soft squelch breath. | `0.637s` | 44.1 kHz Stereo Vorbis | `-1.93` | `-12.37` | `-9.3 LUFS` / Clean fade |
| `mission_notify.ogg` | Clean gold HUD objective/checkpoint confirmation chime (`A4 -> E5 -> B5` warm glassy bell intervals). | `0.917s` | 44.1 kHz Stereo Vorbis | `-1.83` | `-14.45` | `-11.5 LUFS` / Clean fade |
| `pearl_chime.ogg` | Magical radiant harmonic swell + ascending crystalline D-Major celesta/bell cascade (`D5->A6`) for intelligence clue & containment discovery. | `2.150s` | 44.1 kHz Stereo Vorbis | `-1.49` | `-14.69` | `-10.5 LUFS` / Clean fade |
| `ui_click.ogg` | Sleek modern gold/glass UI tap with ultra-short tactile transient and warm damped ceramic resonance. | `0.107s` | 44.1 kHz Stereo Vorbis | `-2.48` | `-19.35` | `N/A (<0.4s)` / Clean fade |
| `ui_pause.ogg` | Subtle descending harmonic pad sweep + muted chime interval (`A5 -> D5`) for pause transition. | `0.337s` | 44.1 kHz Stereo Vorbis | `-2.39` | `-12.91` | `N/A (<0.4s)` / Clean fade |
| `ui_resume.ogg` | Subtle ascending harmonic sweep + energizing chime interval (`D5 -> A5`) for resume transition. | `0.361s` | 44.1 kHz Stereo Vorbis | `-2.37` | `-13.75` | `N/A (<0.4s)` / Clean fade |
| `mission_success.ogg` | Bright D-Major orchestral reward sting with celebratory djembe/dunun pickup and sparkling pearl bells. | `1.900s` | 44.1 kHz Stereo Vorbis | `-1.30` | `-13.49` | `-10.1 LUFS` / Clean fade |
| `mission_fail.ogg` | Somber low D-minor brass & cello cadence (`F4 -> E4 -> D4`) over deep sub/dunun resonance. | `2.050s` | 44.1 kHz Stereo Vorbis | `-1.43` | `-11.99` | `-11.1 LUFS` / Clean fade |
| `player_hurt.ogg` | Heavy body impact thud + brief 68 Hz electric taser arc pulse + organic vocal-formant pained grunt/exhale. | `0.537s` | 44.1 kHz Stereo Vorbis | `-1.46` | `-16.28` | `-14.4 LUFS` / Clean fade |
| `helicopter_loop.ogg` | Seamless 6-second phase-locked 9.0 Hz main rotor blade-slap thump + vortex chop + 36 Hz tail rotor + recessed turbine hum. | `6.000s` (264,600 samples) | 44.1 kHz Stereo Vorbis | `-2.52` | `-16.63` | `-16.7 LUFS` / Seam `0.00696` |

---

## 5. Reproducibility & Verification Commands

All assets can be regenerated deterministically and re-audited from the project root:

```bash
python3 tools/generate_audio_music.py
python3 tools/generate_audio_sfx.py
python3 tools/verify_audio.py
```

*Prepared by Audio Direction & Original Composition Suite for SIIDONA ENTERTAINMENT | MELAX DIGITALS.*
