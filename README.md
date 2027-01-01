# SANA PEARL: CORRIDOR PURSUIT — Chapter 1: The New York Mission

**SIIDONA GAMES** | *Presented by SIIDONA ENTERTAINMENT — An entertainment initiative by MELAX DIGITALS*

> *One Pearl. Six Cities. One Mission.*

## Download for Android (ARM64 + ARM32 Universal APK)
- **[Download `sana_pearl_ch1.apk` (63 MB)](https://github.com/SIIDONa/sana-pearl-corridor-pursuit/raw/refs/heads/main/build/sana_pearl_ch1.apk)** — Supports both `arm64-v8a` (64-bit) and `armeabi-v7a` (32-bit) Android devices (`Android 7.0+`).

## Overview
A playable 3D Action Adventure / Stealth prototype built with **Godot 4.8** (GL Compatibility renderer optimized for Android 30 FPS).

### Chapter 1 Story — *THE PEARL TRACE*
1. **Explore New York Plaza**: Arrive at Liberty Overlook with views of the Statue of Liberty, Brooklyn Bridge, and Manhattan skyline, alongside moving NY traffic and pedestrians.
2. **Collect the Intelligence Clue**: Locate the encrypted Sana Pearl trace beacon in the Plaza Surveillance Alcove (auto-saves checkpoint).
3. **Follow the Marked Gold Corridor**: Navigate the Security Corridor using cover crates and crouch/stealth to evade Enemy Patrols with visible detection cones and line-of-sight raycasting.
4. **Reach the Harbor Extraction Vault**: Inspect the Pearl Containment Terminal on the metal waterfront pier.
5. **Chapter 1 Ending Cinematic**: Discover residual Sana Pearl energy and watch the syndicate chopper escape across the skyline, confirming the Sana Pearl has been moved to the next city.

## Controls
- **Android Touch Controls**:
  - Left Virtual Joystick: Move Hero
  - Right-side Screen Drag: Rotate Third-Person Camera
  - `JUMP`, `RUN`, `STEALTH` (Crouch toggle), `USE` (Interact), and `PAUSE` buttons
- **Desktop / Testing Controls**:
  - `W/A/S/D` or Arrow Keys: Move
  - Right-Click Drag (or Mouse look): Rotate Camera
  - `Space`: Jump | `Shift`: Run | `C`: Crouch/Stealth | `E`: Interact | `Esc`: Pause

## Project Structure
- `scripts/autoload/GameManager.gd` — Mission stages, health, stealth/chase state, settings (`user://settings.cfg`), and checkpoints (`user://save_ch1.cfg`).
- `scripts/autoload/AudioDirector.gd` — Smooth adaptive music state machine (`Intro`, `Explore`, `Stealth`, `Chase`, `Victory`), city ambience, and pooled SFX.
- `scripts/characters/` — `HeroCharacter.gd`, `EnemyPatrol.gd`, `Pedestrian.gd`.
- `scripts/world/` — `NewYorkChapter1.gd`, `IntelClue.gd`, `MissionTarget.gd`, `TrafficVehicle.gd`, `Chopper.gd`.
- `scripts/ui/` — `GameHUD.gd`, `MiniMap.gd`, `TouchControls.gd`, `PauseMenu.gd`, `SettingsPanel.gd`, `MainMenu.gd`, `EndingCinematic.gd`.
- `assets/audio/AUDIO_CREDITS_AND_LICENSES.md` — Complete original audio inventory & CC0/commercial ownership record.

## Android APK Build
Exported via Godot 4.8 Android preset (`com.siidonagames.sanapearl`, `arm64-v8a`) to `build/sana_pearl_ch1.apk`.
