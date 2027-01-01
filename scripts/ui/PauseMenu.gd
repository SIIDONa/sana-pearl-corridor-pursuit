extends Control

@onready var menu_card: PanelContainer = $Center/MenuCard
@onready var btn_resume: Button = $Center/MenuCard/Margin/VBox/BtnResume
@onready var btn_checkpoint: Button = $Center/MenuCard/Margin/VBox/BtnCheckpoint
@onready var btn_restart: Button = $Center/MenuCard/Margin/VBox/BtnRestart
@onready var btn_settings: Button = $Center/MenuCard/Margin/VBox/BtnSettings
@onready var btn_main_menu: Button = $Center/MenuCard/Margin/VBox/BtnMainMenu
@onready var settings_panel: PanelContainer = $Center/SettingsPanel


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	visible = false
	settings_panel.visible = false
	btn_resume.pressed.connect(_on_resume)
	btn_checkpoint.pressed.connect(_on_load_checkpoint)
	btn_restart.pressed.connect(_on_restart)
	btn_settings.pressed.connect(_on_settings)
	btn_main_menu.pressed.connect(_on_main_menu)
	settings_panel.closed.connect(_on_settings_closed)
	GameManager.pause_toggled.connect(_on_pause_toggled)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause") and not GameManager.mission_ended:
		GameManager.set_paused(not GameManager.is_paused)
		get_viewport().set_input_as_handled()


func _on_pause_toggled(paused: bool) -> void:
	visible = paused
	menu_card.visible = true
	settings_panel.visible = false
	btn_checkpoint.disabled = not GameManager.has_saved_checkpoint()


func _on_resume() -> void:
	AudioDirector.play_sfx("ui_click", -5.0)
	GameManager.set_paused(false)


func _on_load_checkpoint() -> void:
	AudioDirector.play_sfx("ui_click", -5.0)
	GameManager.continue_from_checkpoint()
	get_tree().reload_current_scene()


func _on_restart() -> void:
	AudioDirector.play_sfx("ui_click", -5.0)
	GameManager.start_new_mission()
	get_tree().reload_current_scene()


func _on_settings() -> void:
	AudioDirector.play_sfx("ui_click", -5.0)
	menu_card.visible = false
	settings_panel.refresh_from_manager()
	settings_panel.visible = true


func _on_settings_closed() -> void:
	settings_panel.visible = false
	menu_card.visible = true


func _on_main_menu() -> void:
	AudioDirector.play_sfx("ui_click", -5.0)
	GameManager.set_paused(false)
	AudioDirector.stop_city_ambience()
	get_tree().change_scene_to_file("res://scenes/ui/MainMenu.tscn")
