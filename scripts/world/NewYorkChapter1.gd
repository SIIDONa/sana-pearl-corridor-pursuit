extends Node3D

@onready var hero: CharacterBody3D = $Hero
@onready var hud: CanvasLayer = $GameHUD
@onready var pause_menu: Control = $PauseLayer/PauseMenu
@onready var ending_cinematic: Control = $EndingLayer/EndingCinematic
@onready var cutscene_camera: Camera3D = $CutsceneCamera
@onready var intel_clue: Area3D = $Interactables/IntelClue
@onready var corridor_route_group: Node3D = $CorridorMarkers
@onready var corridor_trigger: Area3D = $Triggers/CorridorClearedTrigger
@onready var mission_target: Area3D = $Interactables/MissionTarget
@onready var chopper: Node3D = $Skyline/Chopper

var _route_pulse_time: float = 0.0


func _ready() -> void:
	hud.bind_hero(hero)
	mission_target.destination_reached.connect(_on_destination_reached)
	corridor_trigger.body_entered.connect(_on_corridor_trigger_entered)
	GameManager.clue_collected.connect(_on_clue_collected)
	GameManager.mission_completed.connect(_on_mission_completed)

	if GameManager.pending_load_checkpoint and GameManager.has_saved_checkpoint():
		GameManager.pending_load_checkpoint = false
		hero.global_position = GameManager.checkpoint_position
		if GameManager.clues_collected >= GameManager.total_clues:
			intel_clue.mark_already_collected()
			corridor_route_group.visible = true
		else:
			corridor_route_group.visible = false
	else:
		corridor_route_group.visible = false

	hero.reset_camera_yaw(0.0)
	hero.set_cutscene_mode(false)
	GameManager.begin_gameplay_tracking()
	AudioDirector.start_city_ambience()
	AudioDirector.set_music_state(AudioDirector.MusicState.EXPLORE, 1.0)
	GameManager.emit_signal("toast_message", "THE PEARL TRACE — Explore New York Plaza to find the first Intelligence Clue")


func _process(delta: float) -> void:
	if corridor_route_group.visible:
		_route_pulse_time += delta
		var alpha := 0.45 + 0.35 * sin(_route_pulse_time * 3.2)
		for child in corridor_route_group.get_children():
			if child is MeshInstance3D:
				var mat := (child as MeshInstance3D).material_override as StandardMaterial3D
				if mat:
					mat.albedo_color.a = alpha


func _on_clue_collected(clues_count: int, _total: int) -> void:
	if clues_count >= 1:
		corridor_route_group.visible = true


func _on_corridor_trigger_entered(body: Node3D) -> void:
	if body.is_in_group("player") and GameManager.clues_collected >= GameManager.total_clues:
		if GameManager.current_stage < GameManager.MissionStage.DISCOVER_EVIDENCE:
			GameManager.enter_corridor_route(hero.global_position + Vector3(0.0, 0.2, 0.0))


func _on_destination_reached() -> void:
	GameManager.complete_chapter()


func _on_mission_completed(stats: Dictionary) -> void:
	pause_menu.visible = false
	ending_cinematic.start_ending_sequence(cutscene_camera, hero, mission_target, chopper, stats)
