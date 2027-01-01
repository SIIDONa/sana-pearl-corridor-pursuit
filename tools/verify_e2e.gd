extends Node

const SCRATCH := "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/0ce5fec0-67dc-4bfd-aea5-bd1852194bcb/scratch"


func _ready() -> void:
	get_tree().create_timer(45.0).timeout.connect(func():
		print("TIMEOUT_SAFETY_QUIT")
		get_tree().quit()
	)
	await _run_suite()
	get_tree().quit()


func _snap(filename: String) -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	var img: Image = get_viewport().get_texture().get_image()
	if img:
		img.save_png(SCRATCH + "/" + filename)
		print("SNAPSHOT_SAVED:", filename, img.get_size())


func _wait_frames(n: int) -> void:
	for i in range(n):
		await get_tree().process_frame


func _run_suite() -> void:
	await _wait_frames(2)
	var root: Window = get_tree().root
	var gm: Node = root.get_node("GameManager")
	var aud: Node = root.get_node("AudioDirector")

	# 1. Test CinematicIntro at key beats
	var intro_scene: Control = (load("res://scenes/boot/CinematicIntro.tscn") as PackedScene).instantiate() as Control
	root.add_child(intro_scene)
	await _wait_frames(3)
	intro_scene._elapsed = 2.0
	intro_scene._process(0.01)
	await _snap("shot_01_intro_studio.png")
	intro_scene._elapsed = 6.2
	intro_scene._process(0.01)
	await _snap("shot_02_intro_logo_harbor.png")
	intro_scene._elapsed = 12.2
	intro_scene._process(0.01)
	await _snap("shot_03_intro_hero_closeup.png")
	intro_scene.queue_free()
	await _wait_frames(2)

	# 2. Test MainMenu live 3D showcase
	var menu_scene: Control = (load("res://scenes/ui/MainMenu.tscn") as PackedScene).instantiate() as Control
	root.add_child(menu_scene)
	await _wait_frames(4)
	await _snap("shot_04_main_menu.png")
	menu_scene.queue_free()
	await _wait_frames(2)

	# 3. Test NewYorkChapter1 gameplay E2E
	gm.start_new_mission()
	var game_scene: Node3D = (load("res://scenes/world/NewYorkChapter1.tscn") as PackedScene).instantiate() as Node3D
	root.add_child(game_scene)
	await _wait_frames(4)

	var hero: CharacterBody3D = game_scene.get_node("Hero") as CharacterBody3D
	assert(hero != null, "Hero missing")
	assert(gm.mission_active == true, "Mission not active")
	await _snap("shot_05_gameplay_plaza.png")

	# Test movement + crouch/stealth + animation playback
	hero.set("touch_move_vec", Vector2(0.0, -1.0))
	for i in range(15):
		await get_tree().physics_frame
	hero.set("touch_move_vec", Vector2.ZERO)
	hero.call("toggle_crouch")
	await _wait_frames(3)
	assert(gm.is_player_crouching == true, "Stealth crouch failed")
	assert(aud.current_music_state == aud.MusicState.STEALTH, "Music did not transition to STEALTH")
	print("CHECK_MOVEMENT_AND_STEALTH_OK pos=", hero.global_position)

	# Move near Clue #1 and collect it
	var clue: Area3D = game_scene.get_node("Interactables/IntelClue") as Area3D
	hero.global_position = clue.global_position + Vector3(0.0, 0.2, 0.5)
	await _wait_frames(4)
	await _snap("shot_06_clue_prompt.png")
	hero.call("trigger_interact")
	await _wait_frames(3)
	assert(gm.clues_collected == 1, "Clue collection failed")
	assert(gm.has_saved_checkpoint() == true, "Checkpoint not saved")
	assert(game_scene.get_node("CorridorMarkers").visible == true, "Corridor markers not revealed")
	print("CHECK_CLUE_AND_CHECKPOINT_OK")

	# Move near Enemy Guard in Stealth Alley to capture enemy patrol + vision cone + stealth HUD
	hero.global_position = Vector3(-9.5, 0.2, -5.0)
	hero.call("reset_camera_yaw", 0.0)
	await _wait_frames(4)
	await _snap("shot_07_stealth_corridor.png")

	# Test PauseMenu toggle
	gm.set_paused(true)
	await _wait_frames(3)
	assert(get_tree().paused == true, "Tree did not pause")
	await _snap("shot_08_pause_menu.png")
	gm.set_paused(false)
	await _wait_frames(2)
	assert(get_tree().paused == false, "Tree did not unpause")
	print("CHECK_PAUSE_RESUME_OK")

	# Test Enemy detection
	var enemy: CharacterBody3D = game_scene.get_node("Enemies/EnemyGuard_1") as CharacterBody3D
	hero.call("set_crouch_state", false)
	hero.global_position = enemy.global_position + (-enemy.global_transform.basis.z * 3.0)
	for i in range(6):
		await get_tree().physics_frame
	print("CHECK_ENEMY_STATE state=", enemy.get("state"), " alert_cnt=", gm.alert_enemy_count)

	# Clear alert, reach Containment Vault (MissionTarget), trigger Ending Cinematic
	if enemy.has_method("_enter_patrol"):
		enemy.call("_enter_patrol")
	var vault: Area3D = game_scene.get_node("Interactables/MissionTarget") as Area3D
	hero.global_position = vault.global_position + Vector3(0.0, 0.2, 1.4)
	await _wait_frames(4)
	hero.call("trigger_interact")
	await _wait_frames(3)
	assert(gm.mission_ended == true, "Mission completion did not trigger")
	var ending: Control = game_scene.get_node("EndingLayer/EndingCinematic") as Control
	ending._elapsed = 5.5
	ending._process(0.01)
	await _snap("shot_09_ending_chopper.png")
	ending._elapsed = 9.2
	ending._process(0.01)
	await _snap("shot_10_ending_summary.png")
	print("ALL_E2E_CHECKS_PASSED")
