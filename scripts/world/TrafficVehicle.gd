extends Node3D

@export var speed: float = 9.5
@export var waypoints: Array[Vector3] = []

var _wp_idx: int = 0
var _wp_list: Array[Vector3] = []
var _hero: Node3D = null


func _ready() -> void:
	for c in get_children():
		if c is Marker3D:
			_wp_list.append(c.global_position)
	if _wp_list.is_empty():
		_wp_list = waypoints.duplicate()
	if _wp_list.is_empty():
		_wp_list = [global_position, global_position + Vector3(0, 0, -40)]


func _process(delta: float) -> void:
	if GameManager.is_paused:
		return
	if not _hero:
		var players := get_tree().get_nodes_in_group("player")
		if players.size() > 0:
			_hero = players[0] as Node3D
	# Yield gently if hero is directly in front
	if _hero:
		var to_hero := _hero.global_position - global_position
		if to_hero.length() < 4.5 and (-global_transform.basis.z).dot(to_hero.normalized()) > 0.65:
			return

	var target := _wp_list[_wp_idx]
	var diff := target - global_position
	diff.y = 0.0
	if diff.length() < 1.2:
		_wp_idx = (_wp_idx + 1) % _wp_list.size()
		return
	var dir := diff.normalized()
	global_position += dir * speed * delta
	var desired := atan2(-dir.x, -dir.z)
	rotation.y = lerp_angle(rotation.y, desired, clampf(5.0 * delta, 0.0, 1.0))
