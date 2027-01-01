extends Node3D

@export var orbit_center: Vector3 = Vector3(0.0, 26.0, -25.0)
@export var orbit_radius: float = 42.0
@export var orbit_speed: float = 0.22

var _angle: float = 0.0
var _main_rotor: Node3D = null
var _tail_rotor: Node3D = null
var _escape_mode: bool = false
var _escape_dir: Vector3 = Vector3(0.7, 0.15, -0.7).normalized()


func _ready() -> void:
	_find_rotors(self)


func _find_rotors(node: Node) -> void:
	if node.name.contains("MainRotor"):
		_main_rotor = node as Node3D
	elif node.name.contains("TailRotor"):
		_tail_rotor = node as Node3D
	for c in node.get_children():
		_find_rotors(c)


func start_ending_escape(start_pos: Vector3) -> void:
	_escape_mode = true
	global_position = start_pos
	rotation = Vector3(0.08, -0.65, -0.08)


func _process(delta: float) -> void:
	if GameManager.is_paused:
		return
	if _main_rotor:
		_main_rotor.rotation.y += 22.0 * delta
	if _tail_rotor:
		_tail_rotor.rotation.x += 28.0 * delta

	if _escape_mode:
		global_position += _escape_dir * 16.0 * delta
		return

	_angle += orbit_speed * delta
	var nx := orbit_center.x + cos(_angle) * orbit_radius
	var nz := orbit_center.z + sin(_angle) * orbit_radius
	var next_pos := Vector3(nx, orbit_center.y + sin(_angle * 2.0) * 1.2, nz)
	var dir := (next_pos - global_position)
	dir.y = 0.0
	if dir.length_squared() > 0.001:
		rotation.y = lerp_angle(rotation.y, atan2(-dir.x, -dir.z), 4.0 * delta)
	global_position = next_pos
