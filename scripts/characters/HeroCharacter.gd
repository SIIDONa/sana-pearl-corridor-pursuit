extends CharacterBody3D

@export var walk_speed: float = 4.6
@export var run_speed: float = 8.0
@export var crouch_speed: float = 2.6
@export var jump_velocity: float = 6.4
@export var gravity: float = 18.0
@export var rotation_speed: float = 10.0

@onready var camera_pivot: Node3D = $CameraPivot
@onready var spring_arm: SpringArm3D = $CameraPivot/SpringArm3D
@onready var camera: Camera3D = $CameraPivot/SpringArm3D/Camera3D
@onready var model_root: Node3D = $ModelRoot
@onready var collision_shape: CollisionShape3D = $CollisionShape3D
@onready var chest_light: OmniLight3D = $ChestPearlLight
@onready var surface_ray: RayCast3D = $SurfaceRay

var anim_player: AnimationPlayer = null
var current_anim: String = ""

# External touch inputs set by TouchControls UI
var touch_move_vec: Vector2 = Vector2.ZERO
var touch_run_active: bool = false
var touch_crouch_active: bool = false
var touch_jump_queued: bool = false

var is_crouching: bool = false
var is_running: bool = false
var is_interacting: bool = false
var cutscene_locked: bool = false

var _cam_yaw: float = 0.0
var _cam_pitch: float = -0.32
var _coyote_timer: float = 0.0
var _was_on_floor: bool = true
var _step_timer: float = 0.0
var _step_toggle: bool = false
var _interact_timer: float = 0.0

var _standing_height: float = 1.76
var _crouch_height: float = 1.12


func _ready() -> void:
	add_to_group("player")
	_find_animation_player()
	_play_anim("Idle")


func _find_animation_player() -> void:
	anim_player = _recursive_find_anim_player(model_root)
	if anim_player:
		# Ensure loop modes on cyclical animations
		for loop_name in ["Idle", "Walk", "Run", "CrouchIdle", "CrouchWalk"]:
			if anim_player.has_animation(loop_name):
				var anim := anim_player.get_animation(loop_name)
				if anim:
					anim.loop_mode = Animation.LOOP_LINEAR


func _recursive_find_anim_player(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node as AnimationPlayer
	for child in node.get_children():
		var found := _recursive_find_anim_player(child)
		if found:
			return found
	return null


func set_cutscene_mode(locked: bool) -> void:
	cutscene_locked = locked
	if locked:
		velocity = Vector3.ZERO
		touch_move_vec = Vector2.ZERO
		_play_anim("Idle")
	camera.current = not locked


func reset_camera_yaw(yaw_rad: float) -> void:
	_cam_yaw = yaw_rad
	_cam_pitch = -0.30
	camera_pivot.rotation.y = _cam_yaw
	spring_arm.rotation.x = _cam_pitch


func add_camera_delta(delta_px: Vector2) -> void:
	if cutscene_locked or GameManager.is_paused:
		return
	var sens := 0.0045 * GameManager.camera_sensitivity
	_cam_yaw -= delta_px.x * sens
	_cam_pitch = clampf(_cam_pitch - delta_px.y * sens, -1.05, 0.38)
	camera_pivot.rotation.y = _cam_yaw
	spring_arm.rotation.x = _cam_pitch


func _unhandled_input(event: InputEvent) -> void:
	if cutscene_locked or GameManager.is_paused:
		return
	if event is InputEventMouseMotion:
		var mm := event as InputEventMouseMotion
		if Input.get_mouse_mode() == Input.MOUSE_MODE_CAPTURED or Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT):
			add_camera_delta(mm.relative)
	elif event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_RIGHT and mb.pressed:
			# Allow quick mouse-look drag without trapping mobile touch
			pass
	if event.is_action_pressed("crouch"):
		toggle_crouch()
	if event.is_action_pressed("interact"):
		trigger_interact()


func toggle_crouch() -> void:
	if cutscene_locked:
		return
	is_crouching = not is_crouching
	touch_crouch_active = is_crouching
	if is_crouching:
		is_running = false
		touch_run_active = false
	_apply_stance_collider()


func set_crouch_state(enabled: bool) -> void:
	is_crouching = enabled
	touch_crouch_active = enabled
	if enabled:
		is_running = false
		touch_run_active = false
	_apply_stance_collider()


func toggle_run() -> void:
	if cutscene_locked:
		return
	touch_run_active = not touch_run_active
	if touch_run_active and is_crouching:
		set_crouch_state(false)


func queue_jump() -> void:
	if not cutscene_locked:
		touch_jump_queued = true


func trigger_interact() -> void:
	if cutscene_locked or GameManager.is_paused:
		return
	if GameManager.active_interactable:
		is_interacting = true
		_interact_timer = 0.55
		_play_anim("Interact")
		GameManager.trigger_active_interaction(self)


func _apply_stance_collider() -> void:
	var cap := collision_shape.shape as CapsuleShape3D
	if cap:
		var target_h := _crouch_height if is_crouching else _standing_height
		cap.height = target_h
		collision_shape.position.y = target_h * 0.5


func _physics_process(delta: float) -> void:
	if cutscene_locked or GameManager.mission_ended:
		return

	if _interact_timer > 0.0:
		_interact_timer -= delta
		if _interact_timer <= 0.0:
			is_interacting = false

	# Gather movement vector from Keyboard + Virtual Joystick
	var kb_vec := Vector2(
		Input.get_action_strength("move_right") - Input.get_action_strength("move_left"),
		Input.get_action_strength("move_backward") - Input.get_action_strength("move_forward")
	)
	var input_vec := touch_move_vec if touch_move_vec.length() > 0.08 else kb_vec
	if input_vec.length() > 1.0:
		input_vec = input_vec.normalized()

	var kb_sprint := Input.is_action_pressed("sprint")
	var wants_run := (touch_run_active or kb_sprint) and input_vec.length() > 0.2
	if wants_run and is_crouching:
		if kb_sprint:
			set_crouch_state(false)
		else:
			wants_run = false
	is_running = wants_run

	GameManager.set_player_stance(is_crouching, is_running)

	# Gravity & coyote time
	var on_floor := is_on_floor()
	if on_floor:
		_coyote_timer = 0.14
		if not _was_on_floor and velocity.y < -3.0:
			AudioDirector.play_sfx("land", -4.0)
	else:
		_coyote_timer = maxf(0.0, _coyote_timer - delta)
		velocity.y -= gravity * delta

	var wants_jump := touch_jump_queued or Input.is_action_just_pressed("jump")
	touch_jump_queued = false
	if wants_jump and _coyote_timer > 0.0:
		if is_crouching:
			set_crouch_state(false)
		velocity.y = jump_velocity
		_coyote_timer = 0.0
		AudioDirector.play_sfx("jump", -3.0)

	_was_on_floor = on_floor

	# Camera-relative movement direction
	var cam_basis := Basis(Vector3.UP, _cam_yaw)
	var world_dir := (cam_basis * Vector3(input_vec.x, 0.0, input_vec.y))
	world_dir.y = 0.0
	if world_dir.length_squared() > 0.001:
		world_dir = world_dir.normalized()

	var speed := walk_speed
	if is_crouching:
		speed = crouch_speed
	elif is_running:
		speed = run_speed

	var target_vx := world_dir.x * speed
	var target_vz := world_dir.z * speed
	var accel := 14.0 if on_floor else 6.0
	velocity.x = move_toward(velocity.x, target_vx, accel * delta * 5.0)
	velocity.z = move_toward(velocity.z, target_vz, accel * delta * 5.0)

	move_and_slide()

	# Smoothly rotate hero toward movement direction
	var horiz_speed := Vector2(velocity.x, velocity.z).length()
	if world_dir.length_squared() > 0.01:
		var target_yaw := atan2(-world_dir.x, -world_dir.z)
		model_root.rotation.y = lerp_angle(model_root.rotation.y, target_yaw, clampf(rotation_speed * delta, 0.0, 1.0))

	# Smoothly adjust camera pivot height for crouch vs stand
	var desired_pivot_y := 1.08 if is_crouching else 1.48
	camera_pivot.position.y = lerpf(camera_pivot.position.y, desired_pivot_y, clampf(8.0 * delta, 0.0, 1.0))
	chest_light.position.y = lerpf(chest_light.position.y, 0.85 if is_crouching else 1.32, clampf(8.0 * delta, 0.0, 1.0))

	# Footstep audio timer
	if on_floor and horiz_speed > 0.9:
		var step_interval := 0.50 if is_crouching else (0.29 if is_running else 0.42)
		_step_timer += delta
		if _step_timer >= step_interval:
			_step_timer = 0.0
			_play_footstep()
	else:
		_step_timer = 0.2

	# Choose animation
	if is_interacting:
		_play_anim("Interact")
	elif not on_floor:
		_play_anim("Jump")
	elif horiz_speed > 0.6:
		if is_crouching:
			_play_anim("CrouchWalk")
		elif is_running:
			_play_anim("Run")
		else:
			_play_anim("Walk")
	else:
		_play_anim("CrouchIdle" if is_crouching else "Idle")


func _play_footstep() -> void:
	_step_toggle = not _step_toggle
	var is_metal := false
	if surface_ray.is_colliding():
		var col := surface_ray.get_collider()
		if col and col.is_in_group("metal_surface"):
			is_metal = true
	var vol := -12.0 if is_crouching else (-2.0 if is_running else -6.0)
	var pitch := randf_range(0.94, 1.06)
	if is_metal:
		AudioDirector.play_sfx("footstep_metal_1" if _step_toggle else "footstep_metal_2", vol, pitch)
	else:
		AudioDirector.play_sfx("footstep_concrete_1" if _step_toggle else "footstep_concrete_2", vol, pitch)


func _play_anim(anim_name: String) -> void:
	if not anim_player:
		return
	if current_anim == anim_name:
		return
	var chosen := anim_name
	if not anim_player.has_animation(chosen):
		if chosen == "CrouchWalk" and anim_player.has_animation("Walk"):
			chosen = "Walk"
		elif chosen == "CrouchIdle" and anim_player.has_animation("Idle"):
			chosen = "Idle"
		elif chosen == "Interact" and anim_player.has_animation("Idle"):
			chosen = "Idle"
		elif anim_player.has_animation("Idle"):
			chosen = "Idle"
		else:
			return
	current_anim = anim_name
	anim_player.play(chosen, 0.16)


func get_noise_radius() -> float:
	var horiz := Vector2(velocity.x, velocity.z).length()
	if horiz < 0.5 or is_crouching:
		return 0.0
	return 6.2 if is_running else 2.2
