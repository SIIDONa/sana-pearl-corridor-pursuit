extends Control

@export var radar_range: float = 45.0

var _hero: Node3D = null
var _clues: Array[Node] = []
var _enemies: Array[Node] = []
var _target: Node3D = null


func _process(_delta: float) -> void:
	queue_redraw()


func _draw() -> void:
	var center := size * 0.5
	var radius := minf(size.x, size.y) * 0.47

	# Dark obsidian radar disc & gold border
	draw_circle(center, radius, Color(0.05, 0.08, 0.14, 0.88))
	draw_arc(center, radius, 0.0, TAU, 48, Color(0.90, 0.71, 0.29, 0.95), 2.5)
	draw_arc(center, radius * 0.55, 0.0, TAU, 36, Color(0.90, 0.71, 0.29, 0.22), 1.0)
	draw_line(center + Vector2(-radius + 4, 0), center + Vector2(radius - 4, 0), Color(0.9, 0.71, 0.29, 0.16), 1.0)
	draw_line(center + Vector2(0, -radius + 4), center + Vector2(0, radius - 4), Color(0.9, 0.71, 0.29, 0.16), 1.0)

	if not _hero or not is_instance_valid(_hero):
		var players := get_tree().get_nodes_in_group("player")
		if players.size() > 0:
			_hero = players[0] as Node3D
	if not _hero:
		return

	var hero_pos := _hero.global_position
	var scale_px := (radius - 8.0) / radar_range

	# Draw clues (bright gold diamonds)
	for c in get_tree().get_nodes_in_group("mission_clues"):
		if not is_instance_valid(c) or not c.visible:
			continue
		var rel := _world_to_radar((c as Node3D).global_position - hero_pos, scale_px, radius - 7.0)
		var pt := center + rel
		draw_rect(Rect2(pt - Vector2(4, 4), Vector2(8, 8)), Color(1.0, 0.88, 0.30, 1.0))

	# Draw destination vault (cyan-gold beacon)
	for t in get_tree().get_nodes_in_group("mission_target"):
		if not is_instance_valid(t):
			continue
		var rel := _world_to_radar((t as Node3D).global_position - hero_pos, scale_px, radius - 7.0)
		var pt := center + rel
		var col := Color(0.28, 0.92, 0.85, 1.0) if GameManager.clues_collected >= GameManager.total_clues else Color(0.55, 0.65, 0.75, 0.6)
		draw_circle(pt, 5.5, col)
		draw_arc(pt, 8.0, 0.0, TAU, 16, col, 1.5)

	# Draw enemies (red/orange dots)
	for e in get_tree().get_nodes_in_group("enemies"):
		if not is_instance_valid(e):
			continue
		var en := e as Node3D
		var rel := _world_to_radar(en.global_position - hero_pos, scale_px, radius - 7.0)
		var alert_st := 0
		if e.has_method("get_alert_state"):
			alert_st = int(e.get_alert_state())
		var ecol := Color(1.0, 0.22, 0.20, 1.0) if alert_st == 2 else (Color(1.0, 0.65, 0.18, 1.0) if alert_st == 1 else Color(0.92, 0.38, 0.32, 0.85))
		draw_circle(center + rel, 4.2, ecol)

	# Draw hero triangle at center pointing along hero model forward
	var model_root := _hero.get_node_or_null("ModelRoot") as Node3D
	var yaw := model_root.rotation.y if model_root else 0.0
	var fwd := Vector2(-sin(yaw), -cos(yaw)).normalized()
	var right := Vector2(-fwd.y, fwd.x)
	var pts := PackedVector2Array([
		center + fwd * 7.5,
		center - fwd * 5.0 + right * 5.0,
		center - fwd * 5.0 - right * 5.0,
	])
	draw_colored_polygon(pts, Color(0.98, 0.86, 0.42, 1.0))


func _world_to_radar(diff: Vector3, scale_px: float, max_r: float) -> Vector2:
	var v := Vector2(diff.x, diff.z) * scale_px
	if v.length() > max_r:
		v = v.normalized() * max_r
	return v
