extends Control

@export var hero_path: NodePath

@onready var joystick_area: Control = $JoystickArea
@onready var joystick_bg: TextureRect = $JoystickArea/JoystickBG
@onready var joystick_knob: TextureRect = $JoystickArea/JoystickBG/JoystickKnob
@onready var btn_jump: TextureButton = $RightCluster/BtnJump
@onready var btn_run: TextureButton = $RightCluster/BtnRun
@onready var btn_crouch: TextureButton = $RightCluster/BtnCrouch
@onready var btn_interact: TextureButton = $RightCluster/BtnInteract
@onready var btn_pause: TextureButton = $BtnPause

var hero: Node = null
var _joy_finger: int = -1
var _cam_finger: int = -1
var _joy_origin: Vector2 = Vector2.ZERO
var _joy_radius: float = 54.0
var _joy_default_center: Vector2 = Vector2.ZERO


func _ready() -> void:
	if not hero_path.is_empty():
		hero = get_node_or_null(hero_path)
	btn_jump.pressed.connect(_on_jump_pressed)
	btn_run.pressed.connect(_on_run_pressed)
	btn_crouch.pressed.connect(_on_crouch_pressed)
	btn_interact.pressed.connect(_on_interact_pressed)
	btn_pause.pressed.connect(_on_pause_pressed)
	GameManager.interaction_prompt_changed.connect(_on_interact_prompt_changed)
	GameManager.settings_changed.connect(_sync_visibility)
	_sync_visibility()
	call_deferred("_cache_joystick_center")


func _cache_joystick_center() -> void:
	_joy_default_center = joystick_bg.position + joystick_bg.size * 0.5
	_reset_knob()


func set_hero(hero_node: Node) -> void:
	hero = hero_node


func _sync_visibility() -> void:
	var show_touch := GameManager.show_touch_controls
	joystick_area.visible = show_touch
	$RightCluster.visible = show_touch
	btn_pause.visible = true


func _process(_delta: float) -> void:
	if not hero:
		return
	var is_crouched := bool(hero.get("is_crouching"))
	var is_running := bool(hero.get("touch_run_active"))
	btn_crouch.modulate = Color(1.0, 0.85, 0.30, 1.0) if is_crouched else Color(1, 1, 1, 0.88)
	btn_run.modulate = Color(1.0, 0.85, 0.30, 1.0) if is_running else Color(1, 1, 1, 0.88)


func _on_interact_prompt_changed(visible_flag: bool, _txt: String) -> void:
	if visible_flag:
		btn_interact.modulate = Color(1.15, 0.95, 0.45, 1.0)
		btn_interact.scale = Vector2(1.08, 1.08)
	else:
		btn_interact.modulate = Color(0.85, 0.85, 0.85, 0.72)
		btn_interact.scale = Vector2.ONE


func _input(event: InputEvent) -> void:
	if GameManager.is_paused or GameManager.mission_ended or not hero or bool(hero.get("cutscene_locked")):
		if _joy_finger != -1:
			_release_joystick()
		_cam_finger = -1
		return

	if event is InputEventScreenTouch:
		var st := event as InputEventScreenTouch
		if st.pressed:
			if _is_point_on_button(st.position):
				return
			var half_x := get_viewport_rect().size.x * 0.44
			if GameManager.show_touch_controls and st.position.x < half_x and _joy_finger == -1:
				_joy_finger = st.index
				_joy_origin = joystick_bg.get_global_rect().get_center()
				_update_joystick(st.position)
			elif _cam_finger == -1 and st.position.x >= half_x:
				_cam_finger = st.index
		else:
			if st.index == _joy_finger:
				_release_joystick()
			elif st.index == _cam_finger:
				_cam_finger = -1

	elif event is InputEventScreenDrag:
		var sd := event as InputEventScreenDrag
		if sd.index == _joy_finger:
			_update_joystick(sd.position)
		elif sd.index == _cam_finger:
			if hero.has_method("add_camera_delta"):
				hero.add_camera_delta(sd.relative)


func _is_point_on_button(pos: Vector2) -> bool:
	for b in [btn_jump, btn_run, btn_crouch, btn_interact, btn_pause]:
		if b and b.visible and b.get_global_rect().grow(10.0).has_point(pos):
			return true
	return false


func _update_joystick(touch_pos: Vector2) -> void:
	var offset := touch_pos - _joy_origin
	if offset.length() > _joy_radius:
		offset = offset.normalized() * _joy_radius
	var norm := offset / _joy_radius
	if hero:
		hero.set("touch_move_vec", norm)
	var bg_half := joystick_bg.size * 0.5
	var knob_half := joystick_knob.size * 0.5
	joystick_knob.position = bg_half - knob_half + offset


func _release_joystick() -> void:
	_joy_finger = -1
	if hero:
		hero.set("touch_move_vec", Vector2.ZERO)
	_reset_knob()


func _reset_knob() -> void:
	if joystick_bg and joystick_knob:
		joystick_knob.position = joystick_bg.size * 0.5 - joystick_knob.size * 0.5


func _on_jump_pressed() -> void:
	AudioDirector.play_sfx("ui_click", -8.0)
	if hero and hero.has_method("queue_jump"):
		hero.queue_jump()


func _on_run_pressed() -> void:
	AudioDirector.play_sfx("ui_click", -8.0)
	if hero and hero.has_method("toggle_run"):
		hero.toggle_run()


func _on_crouch_pressed() -> void:
	AudioDirector.play_sfx("ui_click", -8.0)
	if hero and hero.has_method("toggle_crouch"):
		hero.toggle_crouch()


func _on_interact_pressed() -> void:
	AudioDirector.play_sfx("ui_click", -6.0)
	if hero and hero.has_method("trigger_interact"):
		hero.trigger_interact()


func _on_pause_pressed() -> void:
	AudioDirector.play_sfx("ui_click", -6.0)
	GameManager.set_paused(not GameManager.is_paused)
