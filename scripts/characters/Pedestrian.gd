extends Node3D

@export var walk_speed: float = 1.55
@export var waypoints: Array[Vector3] = []

@onready var model_root: Node3D = $ModelRoot

var anim_player: AnimationPlayer = null
var _wp_list: Array[Vector3] = []
var _wp_idx: int = 0
var _pause_timer: float = 0.0


func _ready() -> void:
	_anim_lookup(model_root)
	if anim_player and anim_player.has_animation("Walk"):
		var a := anim_player.get_animation("Walk")
		if a:
			a.loop_mode = Animation.LOOP_LINEAR
		anim_player.play("Walk")
	if anim_player and anim_player.has_animation("Idle"):
		var idle_a := anim_player.get_animation("Idle")
		if idle_a:
			idle_a.loop_mode = Animation.LOOP_LINEAR

	for child in get_children():
		if child is Marker3D:
			_wp_list.append(child.global_position)
	if _wp_list.is_empty() and not waypoints.is_empty():
		_wp_list = waypoints.duplicate()
	if _wp_list.is_empty():
		_wp_list = [global_position, global_position + Vector3(0, 0, -14)]


func _anim_lookup(node: Node) -> void:
	if node is AnimationPlayer:
		anim_player = node as AnimationPlayer
		return
	for c in node.get_children():
		_anim_lookup(c)
		if anim_player:
			return


func _process(delta: float) -> void:
	if GameManager.is_paused:
		return
	if _pause_timer > 0.0:
		_pause_timer -= delta
		return
	var target := _wp_list[_wp_idx]
	var diff := target - global_position
	diff.y = 0.0
	if diff.length() < 0.45:
		_wp_idx = (_wp_idx + 1) % _wp_list.size()
		_pause_timer = 1.2
		if anim_player and anim_player.has_animation("Idle"):
			anim_player.play("Idle", 0.2)
		return
	var dir := diff.normalized()
	global_position += dir * walk_speed * delta
	var desired := atan2(-dir.x, -dir.z)
	rotation.y = lerp_angle(rotation.y, desired, clampf(6.0 * delta, 0.0, 1.0))
	if anim_player and anim_player.has_animation("Walk") and anim_player.current_animation != "Walk":
		anim_player.play("Walk", 0.2)
