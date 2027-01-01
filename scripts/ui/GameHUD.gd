extends CanvasLayer

@onready var hp_bar: ProgressBar = $Root/TopLeftCard/Margin/VBox/HealthBar
@onready var hp_label: Label = $Root/TopLeftCard/Margin/VBox/HeaderRow/HealthLabel
@onready var clue_label: Label = $Root/TopLeftCard/Margin/VBox/StatusRow/ClueLabel
@onready var state_badge: Label = $Root/TopLeftCard/Margin/VBox/StatusRow/StateBadge

@onready var mission_title: Label = $Root/ObjectiveBanner/Margin/VBox/MissionTitle
@onready var objective_text: Label = $Root/ObjectiveBanner/Margin/VBox/ObjectiveText

@onready var toast_panel: PanelContainer = $Root/ToastBanner
@onready var toast_label: Label = $Root/ToastBanner/Margin/ToastLabel

@onready var interact_panel: PanelContainer = $Root/InteractPrompt
@onready var interact_label: Label = $Root/InteractPrompt/Margin/InteractLabel

@onready var fail_overlay: Control = $Root/MissionFailOverlay
@onready var fail_reason_label: Label = $Root/MissionFailOverlay/Card/Margin/VBox/FailReasonLabel
@onready var btn_retry_checkpoint: Button = $Root/MissionFailOverlay/Card/Margin/VBox/BtnRow/BtnRetryCheckpoint
@onready var btn_restart_fail: Button = $Root/MissionFailOverlay/Card/Margin/VBox/BtnRow/BtnRestartMission

@onready var touch_controls: Control = $Root/TouchControls

var _toast_timer: float = 0.0


func _ready() -> void:
	toast_panel.visible = false
	interact_panel.visible = false
	fail_overlay.visible = false

	GameManager.health_changed.connect(_on_health_changed)
	GameManager.objective_updated.connect(_on_objective_updated)
	GameManager.clue_collected.connect(_on_clue_collected)
	GameManager.interaction_prompt_changed.connect(_on_interaction_prompt_changed)
	GameManager.toast_message.connect(_on_toast_message)
	GameManager.alert_state_changed.connect(_on_alert_state_changed)
	GameManager.mission_failed.connect(_on_mission_failed)
	GameManager.mission_completed.connect(_on_mission_completed)

	btn_retry_checkpoint.pressed.connect(_on_retry_checkpoint)
	btn_restart_fail.pressed.connect(_on_restart_mission)


func bind_hero(hero: Node) -> void:
	if touch_controls and touch_controls.has_method("set_hero"):
		touch_controls.set_hero(hero)


func _process(delta: float) -> void:
	if _toast_timer > 0.0:
		_toast_timer -= delta
		if _toast_timer <= 0.0:
			toast_panel.visible = false

	if not GameManager.mission_ended:
		if GameManager.alert_enemy_count > 0:
			state_badge.text = "CHASE ALERT!"
			state_badge.modulate = Color(1.0, 0.30, 0.25)
		elif GameManager.is_player_crouching:
			state_badge.text = "STEALTH"
			state_badge.modulate = Color(0.45, 0.90, 1.0)
		else:
			state_badge.text = "EXPLORING"
			state_badge.modulate = Color(0.95, 0.80, 0.35)


func _on_health_changed(new_hp: int, max_hp: int) -> void:
	hp_bar.max_value = max_hp
	hp_bar.value = new_hp
	hp_label.text = "HERO HP: %d / %d" % [new_hp, max_hp]


func _on_objective_updated(title_text: String, detail_text: String, _stage: int) -> void:
	mission_title.text = title_text
	objective_text.text = detail_text


func _on_clue_collected(clues_count: int, total_clues: int) -> void:
	clue_label.text = "CLUES: %d / %d" % [clues_count, total_clues]


func _on_interaction_prompt_changed(visible_flag: bool, prompt_text: String) -> void:
	interact_panel.visible = visible_flag
	if visible_flag:
		interact_label.text = "[USE / E]  " + prompt_text


func _on_toast_message(text: String) -> void:
	toast_label.text = text
	toast_panel.visible = true
	_toast_timer = 4.0


func _on_alert_state_changed(is_chased: bool) -> void:
	if is_chased:
		_on_toast_message("ALERT! Syndicate Patrol Spotted You — Break Line of Sight or Stealth!")


func _on_mission_failed(reason: String) -> void:
	fail_reason_label.text = reason
	btn_retry_checkpoint.visible = GameManager.has_saved_checkpoint()
	fail_overlay.visible = true
	touch_controls.visible = false


func _on_mission_completed(_stats: Dictionary) -> void:
	$Root.visible = false


func _on_retry_checkpoint() -> void:
	AudioDirector.play_sfx("ui_click", -5.0)
	GameManager.continue_from_checkpoint()
	get_tree().reload_current_scene()


func _on_restart_mission() -> void:
	AudioDirector.play_sfx("ui_click", -5.0)
	GameManager.start_new_mission()
	get_tree().reload_current_scene()
