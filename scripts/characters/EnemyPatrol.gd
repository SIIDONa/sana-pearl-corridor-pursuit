extends CharacterBody3D

enum AIState {
	PATROL,
	SUSPICIOUS,
	CHASE,
}

@export var patrol_speed: float = 2.5
@export var chase_speed: float = 5.4
@export var sight_range_standing: float = 14.5
@export var sight_range_crouching: float = 8.2
@export var sight_half_angle_deg: float = 56.0
@export var attack_range: float = 2.1
@export var attack_damage: int = 20
@export var patrol_points: Array[Vector3] = []

@onready var model_root: Node3D = $ModelRoot
@onready var eye_marker: Marker3D = $EyeMarker
@onready var cone_mesh: MeshInstance3D = $VisionConeMesh
@onready var status_label: Label3D = $StatusLabel

var anim_player: AnimationPlayer = null
var current_anim: String = ""
var state: int = AIState.PATROL

var _waypoints: Array[Vector3] = []
var _wp_index: int = 0
var _wait_timer: float = 0.0
var _suspicious_timer: float = 0.0
var _lose_sight_timer: float = 0.0
var _attack_cooldown: float = 0.0
var _step_timer: float = 0.0
var _last_seen_pos: Vector3 = Vector3.ZERO
var _hero: Node3D = null
var _cone_mat: StandardMaterial3D = null
var _alert_registered: bool = false


func _ready() -> void:
	add_to_group("enemies")
	_find_anim_player()
	_setup_waypoints()
	_build_vision_cone()
	_set_cone_color(Color(0.95, 0.78, 0.22, 0.20))
	_play_anim("Idle")


func _exit_tree() -> void:
	if _alert_registered and GameManager:
		GameManager.set_enemy_alert(false)
		_alert_registered = false


func _find_anim_player() -> void:
	anim_player = _recursive_find_anim(model_root)
	if anim_player:
		for loop_name in ["Idle", "Walk", "Run"]:
			if anim_player.has_animation(loop_name):
				var anim := anim_player.get_animation(loop_name)
				if anim:
					anim.loop_mode = Animation.LOOP_LINEAR


func _recursive_find_anim(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node as AnimationPlayer
	for c in node.get_children():
		var found := _recursive_find_anim(c)
		if found:
			return found
	return null


func _setup_waypoints() -> void:
	_waypoints.clear()
	for child in get_children():
		if child is Marker3D and child.name.begins_with("WP"):
			_waypoints.append(child.global_position)
	if _waypoints.is_empty() and not patrol_points.is_empty():
		_waypoints = patrol_points.duplicate()
	if _waypoints.is_empty():
		_waypoints.append(global_position)
		_waypoints.append(global_position + Vector3(0, 0, -10))


func _build_vision_cone() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var radius := sight_range_standing
	var half_rad := deg_to_rad(sight_half_angle_deg)
	var segments := 14
	var origin := Vector3(0.0, 0.08, 0.0)
	for i in range(segments):
		var a0 := lerpf(-half_rad, half_rad, float(i) / float(segments))
		var a1 := lerpf(-half_rad, half_rad, float(i + 1) / float(segments))
		var p0 := Vector3(sin(a0) * radius, 0.08, -cos(a0) * radius)
		var p1 := Vector3(sin(a1) * radius, 0.08, -cos(a1) * radius)
		st.add_vertex(origin)
		st.add_vertex(p1)
		st.add_vertex(p0)
	cone_mesh.mesh = st.commit()
	_cone_mat = StandardMaterial3D.new()
	_cone_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_cone_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_cone_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_cone_mat.albedo_color = Color(0.95, 0.78, 0.22, 0.20)
	cone_mesh.material_override = _cone_mat


func _set_cone_color(col: Color) -> void:
	if _cone_mat:
		_cone_mat.albedo_color = col


func _physics_process(delta: float) -> void:
	if GameManager.is_paused or GameManager.mission_ended:
		return

	if not _hero:
		var players := get_tree().get_nodes_in_group("player")
		if players.size() > 0:
			_hero = players[0] as Node3D

	if _attack_cooldown > 0.0:
		_attack_cooldown -= delta

	var can_see_hero := false
	var can_hear_hero := false
	if _hero and not _hero.get("cutscene_locked"):
		can_see_hero = _check_sight(_hero)
		can_hear_hero = _check_hearing(_hero)

	match state:
		AIState.PATROL:
			status_label.text = ""
			if can_see_hero:
				_enter_chase(_hero.global_position)
			elif can_hear_hero:
				_enter_suspicious(_hero.global_position)
			else:
				_process_patrol(delta)
		AIState.SUSPICIOUS:
			status_label.text = "?"
			status_label.modulate = Color(1.0, 0.80, 0.25)
			if can_see_hero:
				_enter_chase(_hero.global_position)
			else:
				_process_suspicious(delta)
		AIState.CHASE:
			status_label.text = "!"
			status_label.modulate = Color(1.0, 0.24, 0.20)
			if can_see_hero or can_hear_hero:
				_last_seen_pos = _hero.global_position
				_lose_sight_timer = 4.2
			else:
				_lose_sight_timer -= delta
				if _lose_sight_timer <= 0.0:
					_enter_suspicious(_last_seen_pos)
					return
			_process_chase(delta)

	if not is_on_floor():
		velocity.y -= 18.0 * delta
	else:
		velocity.y = 0.0
	move_and_slide()

	var hspeed := Vector2(velocity.x, velocity.z).length()
	if hspeed > 0.4 and is_on_floor():
		_step_timer += delta
		var interval := 0.34 if state == AIState.CHASE else 0.52
		if _step_timer >= interval:
			_step_timer = 0.0
			if _hero and global_position.distance_to(_hero.global_position) < 16.0:
				AudioDirector.play_sfx("enemy_step", -11.0, randf_range(0.92, 1.08))
		_play_anim("Run" if state == AIState.CHASE else "Walk")
	else:
		_play_anim("Alert" if state == AIState.CHASE else "Idle")


func _check_sight(hero: Node3D) -> bool:
	var is_crouched := bool(hero.get("is_crouching"))
	var max_dist := sight_range_crouching if is_crouched else sight_range_standing
	var to_hero := hero.global_position - global_position
	to_hero.y = 0.0
	var dist := to_hero.length()
	if dist > max_dist or dist < 0.1:
		return false
	var forward := -global_transform.basis.z
	forward.y = 0.0
	forward = forward.normalized()
	var angle_deg := rad_to_deg(forward.angle_to(to_hero.normalized()))
	if angle_deg > sight_half_angle_deg:
		return false

	# Line of sight raycast against World layer (layer 1)
	var space_state := get_world_3d().direct_space_state
	var from_pt := eye_marker.global_position
	var to_pt := hero.global_position + Vector3(0.0, 0.85 if is_crouched else 1.30, 0.0)
	var query := PhysicsRayQueryParameters3D.create(from_pt, to_pt, 1)
	query.exclude = [self]
	var hit := space_state.intersect_ray(query)
	return hit.is_empty()


func _check_hearing(hero: Node3D) -> bool:
	if not hero.has_method("get_noise_radius"):
		return false
	var noise_r: float = hero.get_noise_radius()
	if noise_r <= 0.1:
		return false
	return global_position.distance_to(hero.global_position) <= noise_r


func _enter_suspicious(pos: Vector3) -> void:
	if _alert_registered:
		GameManager.set_enemy_alert(false)
		_alert_registered = false
	state = AIState.SUSPICIOUS
	_last_seen_pos = pos
	_suspicious_timer = 4.0
	_set_cone_color(Color(1.0, 0.56, 0.15, 0.25))
	AudioDirector.play_sfx("enemy_search", -5.0)


func _enter_chase(pos: Vector3) -> void:
	if not _alert_registered:
		GameManager.set_enemy_alert(true)
		_alert_registered = true
	state = AIState.CHASE
	_last_seen_pos = pos
	_lose_sight_timer = 4.2
	_set_cone_color(Color(0.98, 0.18, 0.16, 0.30))
	AudioDirector.play_sfx("enemy_alert", -2.0)


func _enter_patrol() -> void:
	if _alert_registered:
		GameManager.set_enemy_alert(false)
		_alert_registered = false
	state = AIState.PATROL
	_set_cone_color(Color(0.95, 0.78, 0.22, 0.20))


func _process_patrol(delta: float) -> void:
	if _wait_timer > 0.0:
		_wait_timer -= delta
		velocity.x = 0.0
		velocity.z = 0.0
		return
	var target := _waypoints[_wp_index]
	var to_target := target - global_position
	to_target.y = 0.0
	if to_target.length() < 0.75:
		_wp_index = (_wp_index + 1) % _waypoints.size()
		_wait_timer = 1.4
		velocity.x = 0.0
		velocity.z = 0.0
		return
	var dir := to_target.normalized()
	velocity.x = dir.x * patrol_speed
	velocity.z = dir.z * patrol_speed
	_face_direction(dir, delta, 6.0)


func _process_suspicious(delta: float) -> void:
	var to_last := _last_seen_pos - global_position
	to_last.y = 0.0
	if to_last.length() > 1.1:
		var dir := to_last.normalized()
		velocity.x = dir.x * patrol_speed * 1.1
		velocity.z = dir.z * patrol_speed * 1.1
		_face_direction(dir, delta, 8.0)
	else:
		velocity.x = 0.0
		velocity.z = 0.0
		rotation.y += sin(_suspicious_timer * 2.5) * 1.1 * delta
		_suspicious_timer -= delta
		if _suspicious_timer <= 0.0:
			_enter_patrol()


func _process_chase(delta: float) -> void:
	var target := _hero.global_position if _hero else _last_seen_pos
	var to_target := target - global_position
	to_target.y = 0.0
	var dist := to_target.length()
	if dist > 0.1:
		var dir := to_target.normalized()
		_face_direction(dir, delta, 12.0)
		if dist > attack_range * 0.8:
			velocity.x = dir.x * chase_speed
			velocity.z = dir.z * chase_speed
		else:
			velocity.x = 0.0
			velocity.z = 0.0
	if _hero and dist <= attack_range and _attack_cooldown <= 0.0:
		_attack_cooldown = 1.35
		GameManager.damage_player(attack_damage)


func _face_direction(dir: Vector3, delta: float, turn_spd: float) -> void:
	var desired := atan2(-dir.x, -dir.z)
	rotation.y = lerp_angle(rotation.y, desired, clampf(turn_spd * delta, 0.0, 1.0))


func _play_anim(anim_name: String) -> void:
	if not anim_player or current_anim == anim_name:
		return
	var chosen := anim_name
	if not anim_player.has_animation(chosen):
		chosen = "Idle" if anim_player.has_animation("Idle") else ""
	if chosen.is_empty():
		return
	current_anim = anim_name
	anim_player.play(chosen, 0.15)


func get_alert_state() -> int:
	return state
