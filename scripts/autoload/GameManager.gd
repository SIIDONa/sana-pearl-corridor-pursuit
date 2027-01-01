extends Node

enum MissionStage {
	EXPLORE_CITY = 0,
	FOLLOW_ROUTE = 1,
	DISCOVER_EVIDENCE = 2,
	CHAPTER_COMPLETE = 3,
}

signal health_changed(new_hp: int, max_hp: int)
signal objective_updated(title_text: String, detail_text: String, stage: int)
signal clue_collected(clues_count: int, total_clues: int)
signal interaction_prompt_changed(visible_flag: bool, prompt_text: String)
signal toast_message(text: String)
signal alert_state_changed(is_chased: bool)
signal mission_failed(reason: String)
signal mission_completed(stats: Dictionary)
signal pause_toggled(paused: bool)
signal settings_changed()

const SAVE_PATH := "user://save_ch1.cfg"
const SETTINGS_PATH := "user://settings.cfg"

var max_health: int = 100
var health: int = 100
var clues_collected: int = 0
var total_clues: int = 1
var times_detected: int = 0
var elapsed_mission_time: float = 0.0
var mission_active: bool = false
var mission_ended: bool = false

var current_stage: int = MissionStage.EXPLORE_CITY
var checkpoint_reached: bool = false
var checkpoint_position: Vector3 = Vector3(0.0, 0.2, 42.0)
var checkpoint_stage: int = MissionStage.EXPLORE_CITY
var checkpoint_clues: int = 0

var is_paused: bool = false
var is_player_crouching: bool = false
var is_player_running: bool = false
var alert_enemy_count: int = 0
var active_interactable: Node = null

# User settings
var master_volume: float = 0.90
var music_volume: float = 0.78
var sfx_volume: float = 0.88
var music_muted: bool = false
var camera_sensitivity: float = 1.0
var target_fps: int = 30
var show_touch_controls: bool = true

# Runtime flag to load checkpoint on entering NewYorkChapter1
var pending_load_checkpoint: bool = false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	load_settings()
	apply_settings()


func _process(delta: float) -> void:
	if mission_active and not is_paused and not mission_ended:
		elapsed_mission_time += delta


func start_new_mission() -> void:
	pending_load_checkpoint = false
	clear_checkpoint()
	reset_runtime_state()


func continue_from_checkpoint() -> void:
	pending_load_checkpoint = true
	reset_runtime_state()
	var data := load_checkpoint()
	if not data.is_empty():
		checkpoint_reached = true
		checkpoint_position = data.get("position", Vector3(0.0, 0.2, 42.0))
		checkpoint_stage = data.get("stage", MissionStage.EXPLORE_CITY)
		checkpoint_clues = data.get("clues", 0)
		health = clampi(int(data.get("health", max_health)), 25, max_health)
		clues_collected = checkpoint_clues
		current_stage = checkpoint_stage


func reset_runtime_state() -> void:
	health = max_health
	clues_collected = 0
	times_detected = 0
	elapsed_mission_time = 0.0
	mission_active = false
	mission_ended = false
	current_stage = MissionStage.EXPLORE_CITY
	is_paused = false
	is_player_crouching = false
	is_player_running = false
	alert_enemy_count = 0
	active_interactable = null
	get_tree().paused = false


func begin_gameplay_tracking() -> void:
	mission_active = true
	mission_ended = false
	emit_signal("health_changed", health, max_health)
	emit_signal("clue_collected", clues_collected, total_clues)
	_emit_stage_objective()


func set_stage(new_stage: int) -> void:
	current_stage = new_stage
	_emit_stage_objective()


func _emit_stage_objective() -> void:
	var title := "CHAPTER 1: THE PEARL TRACE"
	var detail := ""
	match current_stage:
		MissionStage.EXPLORE_CITY:
			detail = "Explore the New York plaza & locate the first intelligence clue."
		MissionStage.FOLLOW_ROUTE:
			detail = "Follow the marked gold corridor & evade the syndicate patrol."
		MissionStage.DISCOVER_EVIDENCE:
			detail = "Reach the Harbor Extraction Vault & inspect the containment case."
		MissionStage.CHAPTER_COMPLETE:
			detail = "Evidence recovered: The Sana Pearl has been moved!"
	emit_signal("objective_updated", title, detail, current_stage)


func _audio() -> Node:
	return get_node_or_null("/root/AudioDirector")


func collect_clue(clue_name: String, next_checkpoint_pos: Vector3) -> void:
	clues_collected = mini(clues_collected + 1, total_clues)
	emit_signal("clue_collected", clues_collected, total_clues)
	set_stage(MissionStage.FOLLOW_ROUTE)
	save_checkpoint(next_checkpoint_pos, MissionStage.FOLLOW_ROUTE, clues_collected, health)
	emit_signal("toast_message", "Intelligence Clue Secured: " + clue_name + " (Checkpoint Saved)")
	var aud := _audio()
	if aud:
		aud.play_sfx("pearl_chime")
		aud.play_sfx("mission_notify")


func enter_corridor_route(checkpoint_pos: Vector3) -> void:
	if current_stage < MissionStage.DISCOVER_EVIDENCE:
		set_stage(MissionStage.DISCOVER_EVIDENCE)
		save_checkpoint(checkpoint_pos, MissionStage.DISCOVER_EVIDENCE, clues_collected, health)
		emit_signal("toast_message", "Corridor Cleared — Proceed to the Extraction Vault")
		var aud := _audio()
		if aud:
			aud.play_sfx("mission_notify")


func complete_chapter() -> void:
	if mission_ended:
		return
	mission_ended = true
	mission_active = false
	set_stage(MissionStage.CHAPTER_COMPLETE)
	var rating := "S - GHOST"
	if times_detected == 1:
		rating = "A - SHADOW"
	elif times_detected >= 2:
		rating = "B - SURVIVOR"
	var stats := {
		"time_seconds": elapsed_mission_time,
		"clues": clues_collected,
		"total_clues": total_clues,
		"times_detected": times_detected,
		"health_remaining": health,
		"rating": rating,
	}
	emit_signal("mission_completed", stats)


func damage_player(amount: int) -> void:
	if mission_ended or is_paused:
		return
	health = maxi(0, health - amount)
	emit_signal("health_changed", health, max_health)
	var aud := _audio()
	if aud:
		aud.play_sfx("player_hurt")
	if health <= 0:
		mission_ended = true
		mission_active = false
		if aud:
			aud.play_sfx("mission_fail")
		emit_signal("mission_failed", "Hero neutralized in the New York Security Corridor.")


func heal_player(amount: int) -> void:
	health = mini(max_health, health + amount)
	emit_signal("health_changed", health, max_health)


func set_enemy_alert(is_alerting: bool) -> void:
	var prev_chased := alert_enemy_count > 0
	if is_alerting:
		alert_enemy_count += 1
		if not prev_chased:
			times_detected += 1
	else:
		alert_enemy_count = maxi(0, alert_enemy_count - 1)
	var now_chased := alert_enemy_count > 0
	if prev_chased != now_chased:
		emit_signal("alert_state_changed", now_chased)
	_refresh_music_state()


func set_player_stance(crouching: bool, running: bool) -> void:
	var changed := (crouching != is_player_crouching)
	is_player_crouching = crouching
	is_player_running = running
	if changed:
		_refresh_music_state()


func _refresh_music_state() -> void:
	var aud := _audio()
	if not mission_active or mission_ended or not aud:
		return
	if alert_enemy_count > 0:
		aud.set_music_state(aud.MusicState.CHASE)
	elif is_player_crouching:
		aud.set_music_state(aud.MusicState.STEALTH)
	else:
		aud.set_music_state(aud.MusicState.EXPLORE)


func set_paused(paused: bool) -> void:
	if is_paused == paused:
		return
	is_paused = paused
	get_tree().paused = paused
	var aud := _audio()
	if aud:
		aud.play_sfx("ui_pause" if paused else "ui_resume")
	emit_signal("pause_toggled", paused)


func set_interaction_prompt(show_flag: bool, text: String, target: Node = null) -> void:
	active_interactable = target if show_flag else null
	emit_signal("interaction_prompt_changed", show_flag, text)


func trigger_active_interaction(hero: Node) -> void:
	if active_interactable and is_instance_valid(active_interactable) and active_interactable.has_method("interact"):
		active_interactable.interact(hero)


func save_checkpoint(pos: Vector3, stage: int, clues: int, hp: int) -> void:
	checkpoint_reached = true
	checkpoint_position = pos
	checkpoint_stage = stage
	checkpoint_clues = clues
	var cfg := ConfigFile.new()
	cfg.set_value("checkpoint", "valid", true)
	cfg.set_value("checkpoint", "pos", pos)
	cfg.set_value("checkpoint", "stage", stage)
	cfg.set_value("checkpoint", "clues", clues)
	cfg.set_value("checkpoint", "health", hp)
	cfg.save(SAVE_PATH)


func has_saved_checkpoint() -> bool:
	var cfg := ConfigFile.new()
	if cfg.load(SAVE_PATH) != OK:
		return false
	return bool(cfg.get_value("checkpoint", "valid", false))


func load_checkpoint() -> Dictionary:
	var cfg := ConfigFile.new()
	if cfg.load(SAVE_PATH) != OK:
		return {}
	if not bool(cfg.get_value("checkpoint", "valid", false)):
		return {}
	return {
		"position": cfg.get_value("checkpoint", "pos", Vector3(0.0, 0.2, 42.0)),
		"stage": int(cfg.get_value("checkpoint", "stage", 0)),
		"clues": int(cfg.get_value("checkpoint", "clues", 0)),
		"health": int(cfg.get_value("checkpoint", "health", 100)),
	}


func clear_checkpoint() -> void:
	checkpoint_reached = false
	var cfg := ConfigFile.new()
	cfg.set_value("checkpoint", "valid", false)
	cfg.save(SAVE_PATH)


func save_settings() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("audio", "master_volume", master_volume)
	cfg.set_value("audio", "music_volume", music_volume)
	cfg.set_value("audio", "sfx_volume", sfx_volume)
	cfg.set_value("audio", "music_muted", music_muted)
	cfg.set_value("gameplay", "camera_sensitivity", camera_sensitivity)
	cfg.set_value("gameplay", "target_fps", target_fps)
	cfg.set_value("gameplay", "show_touch_controls", show_touch_controls)
	cfg.save(SETTINGS_PATH)


func load_settings() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(SETTINGS_PATH) != OK:
		return
	master_volume = float(cfg.get_value("audio", "master_volume", 0.90))
	music_volume = float(cfg.get_value("audio", "music_volume", 0.78))
	sfx_volume = float(cfg.get_value("audio", "sfx_volume", 0.88))
	music_muted = bool(cfg.get_value("audio", "music_muted", false))
	camera_sensitivity = float(cfg.get_value("gameplay", "camera_sensitivity", 1.0))
	target_fps = int(cfg.get_value("gameplay", "target_fps", 30))
	show_touch_controls = bool(cfg.get_value("gameplay", "show_touch_controls", true))


func apply_settings() -> void:
	Engine.max_fps = target_fps
	var aud := _audio()
	if aud:
		aud.apply_audio_settings(master_volume, music_volume, sfx_volume, music_muted)
	emit_signal("settings_changed")
