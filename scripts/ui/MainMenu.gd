extends Control

@onready var btn_play: Button = $UILayer/LeftColumn/MenuButtons/BtnPlay
@onready var btn_continue: Button = $UILayer/LeftColumn/MenuButtons/BtnContinue
@onready var btn_intro: Button = $UILayer/LeftColumn/MenuButtons/BtnReplayIntro
@onready var btn_settings: Button = $UILayer/LeftColumn/MenuButtons/BtnSettings
@onready var btn_credits: Button = $UILayer/LeftColumn/MenuButtons/BtnCredits

@onready var settings_panel: PanelContainer = $UILayer/SettingsPanel
@onready var credits_modal: PanelContainer = $UILayer/CreditsModal
@onready var btn_close_credits: Button = $UILayer/CreditsModal/Margin/VBox/BtnCloseCredits
@onready var hero_preview_pivot: Node3D = $Backdrop3D/HeroShowcasePivot
@onready var preview_cam: Camera3D = $Backdrop3D/ShowcaseCamera

var _time: float = 0.0


func _ready() -> void:
	btn_play.pressed.connect(_on_play)
	btn_continue.pressed.connect(_on_continue)
	btn_intro.pressed.connect(_on_replay_intro)
	btn_settings.pressed.connect(_on_settings)
	btn_credits.pressed.connect(_on_credits)
	btn_close_credits.pressed.connect(_on_close_credits)
	settings_panel.closed.connect(func(): settings_panel.visible = false)

	settings_panel.visible = false
	credits_modal.visible = false

	var has_cp := GameManager.has_saved_checkpoint()
	btn_continue.visible = has_cp
	btn_continue.disabled = not has_cp

	# Play Idle animation on showcase hero
	var ap := _find_anim(hero_preview_pivot)
	if ap and ap.has_animation("Idle"):
		var a := ap.get_animation("Idle")
		if a:
			a.loop_mode = Animation.LOOP_LINEAR
		ap.play("Idle")

	AudioDirector.stop_city_ambience()
	AudioDirector.set_music_state(AudioDirector.MusicState.EXPLORE, 1.0)


func _find_anim(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node as AnimationPlayer
	for c in node.get_children():
		var r := _find_anim(c)
		if r:
			return r
	return null


func _process(delta: float) -> void:
	_time += delta
	if hero_preview_pivot:
		hero_preview_pivot.rotation.y = 2.75 + sin(_time * 0.45) * 0.14
	if preview_cam:
		preview_cam.position.y = 1.44 + sin(_time * 0.6) * 0.04


func _on_play() -> void:
	AudioDirector.play_sfx("ui_click", -4.0)
	GameManager.start_new_mission()
	get_tree().change_scene_to_file("res://scenes/world/NewYorkChapter1.tscn")


func _on_continue() -> void:
	AudioDirector.play_sfx("ui_click", -4.0)
	GameManager.continue_from_checkpoint()
	get_tree().change_scene_to_file("res://scenes/world/NewYorkChapter1.tscn")


func _on_replay_intro() -> void:
	AudioDirector.play_sfx("ui_click", -4.0)
	get_tree().change_scene_to_file("res://scenes/boot/CinematicIntro.tscn")


func _on_settings() -> void:
	AudioDirector.play_sfx("ui_click", -4.0)
	credits_modal.visible = false
	settings_panel.refresh_from_manager()
	settings_panel.visible = true


func _on_credits() -> void:
	AudioDirector.play_sfx("ui_click", -4.0)
	settings_panel.visible = false
	credits_modal.visible = true


func _on_close_credits() -> void:
	AudioDirector.play_sfx("ui_click", -4.0)
	credits_modal.visible = false
