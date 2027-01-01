extends Control

@onready var subtitle_panel: PanelContainer = $SubtitlePanel
@onready var subtitle_label: Label = $SubtitlePanel/Margin/SubtitleLabel
@onready var summary_card: PanelContainer = $SummaryCenter/SummaryCard
@onready var stats_label: Label = $SummaryCenter/SummaryCard/Margin/VBox/StatsLabel
@onready var btn_replay: Button = $SummaryCenter/SummaryCard/Margin/VBox/Buttons/BtnReplay
@onready var btn_menu: Button = $SummaryCenter/SummaryCard/Margin/VBox/Buttons/BtnMainMenu

var _running: bool = false
var _elapsed: float = 0.0
var _cutscene_cam: Camera3D = null
var _hero: Node3D = null
var _vault: Node3D = null
var _chopper: Node3D = null


func _ready() -> void:
	visible = false
	subtitle_panel.visible = false
	summary_card.visible = false
	btn_replay.pressed.connect(_on_replay)
	btn_menu.pressed.connect(_on_main_menu)


func start_ending_sequence(cutscene_cam: Camera3D, hero: Node3D, vault: Node3D, chopper: Node3D, stats: Dictionary) -> void:
	_cutscene_cam = cutscene_cam
	_hero = hero
	_vault = vault
	_chopper = chopper
	_running = true
	_elapsed = 0.0
	visible = true
	subtitle_panel.visible = true
	summary_card.visible = false

	if _hero and _hero.has_method("set_cutscene_mode"):
		_hero.set_cutscene_mode(true)
	if _cutscene_cam:
		_cutscene_cam.current = true
	if _chopper and _chopper.has_method("start_ending_escape"):
		_chopper.start_ending_escape(_vault.global_position + Vector3(-18.0, 18.0, -24.0))

	AudioDirector.play_sfx("mission_success", -1.0)
	AudioDirector.set_music_state(AudioDirector.MusicState.VICTORY, 0.8)

	var t_sec := int(stats.get("time_seconds", 0.0))
	var mins := t_sec / 60
	var secs := t_sec % 60
	stats_label.text = "Completion Time: %02d:%02d\nIntelligence Clues: %d / %d\nStealth Rating: %s\nRemaining Health: %d%%" % [
		mins, secs,
		int(stats.get("clues", 1)),
		int(stats.get("total_clues", 1)),
		str(stats.get("rating", "S - GHOST")),
		int(stats.get("health_remaining", 100))
	]


func _process(delta: float) -> void:
	if not _running:
		return
	_elapsed += delta

	if _cutscene_cam and _vault:
		if _elapsed < 4.5:
			var t := _elapsed / 4.5
			var vpos := _vault.global_position
			_cutscene_cam.global_position = vpos + Vector3(lerpf(3.2, -2.5, t), lerpf(2.2, 1.85, t), lerpf(4.2, 3.6, t))
			_cutscene_cam.look_at(vpos + Vector3(0.0, 1.15, 0.0), Vector3.UP)
			subtitle_label.text = "HERO: Residual Sana Pearl energy confirmed inside the vault..."
		elif _elapsed < 8.8:
			var t := (_elapsed - 4.5) / 4.3
			var focus := _chopper.global_position if _chopper else (_vault.global_position + Vector3(12, 16, -24))
			_cutscene_cam.global_position = _vault.global_position + Vector3(lerpf(-2.5, 4.5, t), lerpf(2.0, 5.5, t), lerpf(4.0, 7.5, t))
			_cutscene_cam.look_at(focus, Vector3.UP)
			if t < 0.55:
				subtitle_label.text = "INTEL ALERT: Syndicate helicopter departed 90 seconds ago!"
			else:
				subtitle_label.text = "THE SANA PEARL HAS BEEN MOVED — NEXT DESTINATION DETECTED."
		else:
			_running = false
			subtitle_panel.visible = false
			summary_card.visible = true


func _on_replay() -> void:
	AudioDirector.play_sfx("ui_click", -4.0)
	GameManager.start_new_mission()
	get_tree().reload_current_scene()


func _on_main_menu() -> void:
	AudioDirector.play_sfx("ui_click", -4.0)
	AudioDirector.stop_city_ambience()
	get_tree().change_scene_to_file("res://scenes/ui/MainMenu.tscn")
