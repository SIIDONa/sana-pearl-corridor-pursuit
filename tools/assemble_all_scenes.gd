extends Node

var _hero_model_yaw_offset: float = 0.0
var _enemy_model_yaw_offset: float = 0.0
var _ped_model_yaw_offset: float = 0.0
var _vehicle_model_yaw_offset: float = 0.0


func _ready() -> void:
	DirAccess.make_dir_recursive_absolute("res://scenes/characters")
	DirAccess.make_dir_recursive_absolute("res://scenes/world")
	DirAccess.make_dir_recursive_absolute("res://scenes/boot")

	# Auto-detect forward offset override from command line if provided
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--hero-yaw="):
			_hero_model_yaw_offset = deg_to_rad(float(arg.split("=")[1]))
		elif arg.begins_with("--enemy-yaw="):
			_enemy_model_yaw_offset = deg_to_rad(float(arg.split("=")[1]))
		elif arg.begins_with("--ped-yaw="):
			_ped_model_yaw_offset = deg_to_rad(float(arg.split("=")[1]))
		elif arg.begins_with("--veh-yaw="):
			_vehicle_model_yaw_offset = deg_to_rad(float(arg.split("=")[1]))

	_build_hero_scene()
	_build_enemy_scene()
	_build_pedestrian_scene()
	_build_intel_clue_scene()
	_build_mission_target_scene()
	_build_traffic_vehicle_scene("res://assets/models/world/ny_taxi.glb", "res://scenes/world/TrafficTaxi.tscn")
	_build_traffic_vehicle_scene("res://assets/models/world/ny_police_car.glb", "res://scenes/world/TrafficPolice.tscn")
	_build_chopper_scene()
	_build_harbor_backdrop_scene()
	_build_chapter1_world_scene()
	_build_main_menu_scene()
	_build_cinematic_intro_scene()
	print("ASSEMBLE_ALL_SCENES_COMPLETE")
	get_tree().quit()


func _save_scene(root: Node, path: String) -> void:
	var ps := PackedScene.new()
	var err := ps.pack(root)
	if err != OK:
		push_error("Failed to pack scene: " + path + " err=" + str(err))
		return
	err = ResourceSaver.save(ps, path)
	if err != OK:
		push_error("Failed to save scene: " + path + " err=" + str(err))
	else:
		print("Saved: " + path)
	root.free()


func _add(parent: Node, child: Node, owner_root: Node) -> Node:
	parent.add_child(child)
	child.owner = owner_root
	return child


func _inst_glb(path: String, node_name: String, yaw_rad: float = 0.0) -> Node3D:
	if not ResourceLoader.exists(path):
		push_warning("Missing GLB: " + path)
		var fallback := Node3D.new()
		fallback.name = node_name
		return fallback
	var res := load(path) as PackedScene
	var inst := res.instantiate() as Node3D
	inst.name = node_name
	inst.rotation.y = yaw_rad
	return inst


func _inst_scene(path: String, node_name: String) -> Node:
	if not ResourceLoader.exists(path):
		push_warning("Missing Scene: " + path)
		var fallback := Node.new()
		fallback.name = node_name
		return fallback
	var res := load(path) as PackedScene
	var inst := res.instantiate()
	inst.name = node_name
	return inst


func _make_mat(col: Color, tex_path: String = "", uv_scale: Vector3 = Vector3.ONE, rough: float = 0.78, metal: float = 0.0, emission: Color = Color.BLACK, emission_e: float = 0.0, alpha: bool = false) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.roughness = rough
	m.metallic = metal
	if not tex_path.is_empty() and ResourceLoader.exists(tex_path):
		m.albedo_texture = load(tex_path)
		m.uv1_scale = uv_scale
	if emission_e > 0.0:
		m.emission_enabled = true
		m.emission = emission
		m.emission_energy_multiplier = emission_e
	if alpha:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	return m


func _make_box_static(parent: Node, owner_root: Node, bname: String, pos: Vector3, size: Vector3, mat: Material, add_collision: bool = true, extra_group: String = "") -> MeshInstance3D:
	var mesh_inst := MeshInstance3D.new()
	mesh_inst.name = bname
	var bm := BoxMesh.new()
	bm.size = size
	mesh_inst.mesh = bm
	mesh_inst.position = pos
	mesh_inst.material_override = mat
	_add(parent, mesh_inst, owner_root)
	if add_collision:
		var sb := StaticBody3D.new()
		sb.name = bname + "_Col"
		sb.collision_layer = 1
		sb.collision_mask = 0
		if not extra_group.is_empty():
			sb.add_to_group(extra_group)
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = size
		cs.shape = bs
		_add(mesh_inst, sb, owner_root)
		_add(sb, cs, owner_root)
	return mesh_inst


func _build_hero_scene() -> void:
	var root := CharacterBody3D.new()
	root.name = "Hero"
	root.collision_layer = 2
	root.collision_mask = 1 | 4 | 8
	root.set_script(load("res://scripts/characters/HeroCharacter.gd"))

	var cs := CollisionShape3D.new()
	cs.name = "CollisionShape3D"
	var cap := CapsuleShape3D.new()
	cap.radius = 0.36
	cap.height = 1.76
	cs.shape = cap
	cs.position = Vector3(0.0, 0.88, 0.0)
	_add(root, cs, root)

	var ray := RayCast3D.new()
	ray.name = "SurfaceRay"
	ray.position = Vector3(0.0, 0.30, 0.0)
	ray.target_position = Vector3(0.0, -0.55, 0.0)
	ray.collision_mask = 1
	_add(root, ray, root)

	var light := OmniLight3D.new()
	light.name = "ChestPearlLight"
	light.light_color = Color(1.0, 0.83, 0.42)
	light.light_energy = 1.15
	light.omni_range = 3.8
	light.position = Vector3(0.0, 1.32, -0.35)
	_add(root, light, root)

	var model_root := Node3D.new()
	model_root.name = "ModelRoot"
	_add(root, model_root, root)
	var mesh := _inst_glb("res://assets/models/characters/sana_hero.glb", "HeroMesh", _hero_model_yaw_offset)
	_add(model_root, mesh, root)

	var cam_pivot := Node3D.new()
	cam_pivot.name = "CameraPivot"
	cam_pivot.position = Vector3(0.0, 1.48, 0.0)
	_add(root, cam_pivot, root)

	var arm := SpringArm3D.new()
	arm.name = "SpringArm3D"
	arm.spring_length = 4.3
	arm.margin = 0.25
	arm.collision_mask = 1
	arm.rotation.x = -0.30
	_add(cam_pivot, arm, root)

	var cam := Camera3D.new()
	cam.name = "Camera3D"
	cam.fov = 58.0
	cam.far = 420.0
	_add(arm, cam, root)

	_save_scene(root, "res://scenes/characters/Hero.tscn")


func _build_enemy_scene() -> void:
	var root := CharacterBody3D.new()
	root.name = "EnemyPatrol"
	root.collision_layer = 4
	root.collision_mask = 1 | 2
	root.set_script(load("res://scripts/characters/EnemyPatrol.gd"))

	var cs := CollisionShape3D.new()
	cs.name = "CollisionShape3D"
	var cap := CapsuleShape3D.new()
	cap.radius = 0.38
	cap.height = 1.80
	cs.shape = cap
	cs.position = Vector3(0.0, 0.90, 0.0)
	_add(root, cs, root)

	var model_root := Node3D.new()
	model_root.name = "ModelRoot"
	_add(root, model_root, root)
	var mesh := _inst_glb("res://assets/models/characters/enemy_agent.glb", "EnemyMesh", _enemy_model_yaw_offset)
	_add(model_root, mesh, root)

	var eye := Marker3D.new()
	eye.name = "EyeMarker"
	eye.position = Vector3(0.0, 1.56, -0.25)
	_add(root, eye, root)

	var cone := MeshInstance3D.new()
	cone.name = "VisionConeMesh"
	_add(root, cone, root)

	var lbl := Label3D.new()
	lbl.name = "StatusLabel"
	lbl.position = Vector3(0.0, 2.22, 0.0)
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lbl.font_size = 56
	lbl.outline_size = 8
	lbl.text = ""
	_add(root, lbl, root)

	_save_scene(root, "res://scenes/characters/EnemyPatrol.tscn")


func _build_pedestrian_scene() -> void:
	var root := Node3D.new()
	root.name = "Pedestrian"
	root.set_script(load("res://scripts/characters/Pedestrian.gd"))

	var model_root := Node3D.new()
	model_root.name = "ModelRoot"
	_add(root, model_root, root)
	var mesh := _inst_glb("res://assets/models/characters/pedestrian.glb", "PedMesh", _ped_model_yaw_offset)
	_add(model_root, mesh, root)

	_save_scene(root, "res://scenes/characters/Pedestrian.tscn")


func _build_intel_clue_scene() -> void:
	var root := Area3D.new()
	root.name = "IntelClue"
	root.collision_layer = 8
	root.collision_mask = 2
	root.set_script(load("res://scripts/world/IntelClue.gd"))

	var cs := CollisionShape3D.new()
	cs.name = "CollisionShape3D"
	var sp := SphereShape3D.new()
	sp.radius = 2.2
	cs.shape = sp
	cs.position = Vector3(0.0, 1.0, 0.0)
	_add(root, cs, root)

	var piv := Node3D.new()
	piv.name = "VisualPivot"
	piv.position = Vector3(0.0, 1.05, 0.0)
	_add(root, piv, root)
	var orb := _inst_glb("res://assets/models/world/sana_pearl_pickup.glb", "PearlOrb")
	_add(piv, orb, root)

	var light := OmniLight3D.new()
	light.name = "BeaconLight"
	light.light_color = Color(1.0, 0.82, 0.32)
	light.light_energy = 2.4
	light.omni_range = 7.5
	light.position = Vector3(0.0, 1.2, 0.0)
	_add(root, light, root)

	var ring := MeshInstance3D.new()
	ring.name = "FloorRing"
	var tm := TorusMesh.new()
	tm.inner_radius = 0.72
	tm.outer_radius = 0.88
	ring.mesh = tm
	ring.position = Vector3(0.0, 0.06, 0.0)
	ring.material_override = _make_mat(Color(1.0, 0.85, 0.30, 0.85), "", Vector3.ONE, 0.3, 0.8, Color(1.0, 0.8, 0.25), 2.0, true)
	_add(root, ring, root)

	_save_scene(root, "res://scenes/world/IntelClue.tscn")


func _build_mission_target_scene() -> void:
	var root := Area3D.new()
	root.name = "MissionTarget"
	root.collision_layer = 8
	root.collision_mask = 2
	root.set_script(load("res://scripts/world/MissionTarget.gd"))

	var cs := CollisionShape3D.new()
	cs.name = "CollisionShape3D"
	var sp := SphereShape3D.new()
	sp.radius = 2.8
	cs.shape = sp
	cs.position = Vector3(0.0, 1.0, 0.0)
	_add(root, cs, root)

	var piv := Node3D.new()
	piv.name = "CasePivot"
	_add(root, piv, root)
	var mesh := _inst_glb("res://assets/models/world/pearl_containment_case.glb", "ContainmentCase")
	_add(piv, mesh, root)

	var sb := StaticBody3D.new()
	sb.name = "PedestalCol"
	sb.collision_layer = 1
	var bcs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(1.15, 1.25, 0.75)
	bcs.shape = bs
	bcs.position = Vector3(0.0, 0.62, 0.0)
	_add(root, sb, root)
	_add(sb, bcs, root)

	var light := OmniLight3D.new()
	light.name = "GlowLight"
	light.light_color = Color(0.40, 0.90, 0.95)
	light.light_energy = 2.0
	light.omni_range = 8.0
	light.position = Vector3(0.0, 1.6, 0.0)
	_add(root, light, root)

	_save_scene(root, "res://scenes/world/MissionTarget.tscn")


func _build_traffic_vehicle_scene(glb_path: String, out_path: String) -> void:
	var root := Node3D.new()
	root.name = "TrafficVehicle"
	root.set_script(load("res://scripts/world/TrafficVehicle.gd"))
	var piv := Node3D.new()
	piv.name = "ModelPivot"
	_add(root, piv, root)
	var mesh := _inst_glb(glb_path, "VehicleMesh", _vehicle_model_yaw_offset)
	_add(piv, mesh, root)
	_save_scene(root, out_path)


func _build_chopper_scene() -> void:
	var root := Node3D.new()
	root.name = "Chopper"
	root.set_script(load("res://scripts/world/Chopper.gd"))
	var mesh := _inst_glb("res://assets/models/world/helicopter.glb", "HelicopterMesh")
	_add(root, mesh, root)

	var spot := SpotLight3D.new()
	spot.name = "SearchLight"
	spot.light_color = Color(1.0, 0.95, 0.80)
	spot.light_energy = 4.0
	spot.spot_range = 48.0
	spot.spot_angle = 24.0
	spot.rotation.x = deg_to_rad(-65.0)
	spot.position = Vector3(0.0, -0.6, -1.8)
	_add(root, spot, root)

	var rotor_sfx := AudioStreamPlayer3D.new()
	rotor_sfx.name = "RotorAudio"
	if ResourceLoader.exists("res://assets/audio/sfx/helicopter_loop.ogg"):
		var st := load("res://assets/audio/sfx/helicopter_loop.ogg") as AudioStream
		if st is AudioStreamOggVorbis:
			(st as AudioStreamOggVorbis).loop = true
		rotor_sfx.stream = st
	rotor_sfx.bus = &"Ambience"
	rotor_sfx.volume_db = -8.0
	rotor_sfx.unit_size = 18.0
	rotor_sfx.max_distance = 75.0
	rotor_sfx.autoplay = true
	_add(root, rotor_sfx, root)

	_save_scene(root, "res://scenes/world/Chopper.tscn")


func _build_harbor_backdrop_scene() -> void:
	var root := Node3D.new()
	root.name = "NewYorkHarborBackdrop"

	# WorldEnvironment & ProceduralSkyMaterial matching crisp sunny-blue NY sky
	var env := Environment.new()
	var sky := Sky.new()
	var psm := ProceduralSkyMaterial.new()
	psm.sky_top_color = Color(0.16, 0.42, 0.82)
	psm.sky_horizon_color = Color(0.58, 0.78, 0.96)
	psm.ground_bottom_color = Color(0.09, 0.14, 0.22)
	psm.ground_horizon_color = Color(0.32, 0.48, 0.66)
	psm.sun_angle_max = 28.0
	sky.sky_material = psm
	env.sky = sky
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.75
	env.fog_enabled = true
	env.fog_light_color = Color(0.60, 0.75, 0.92)
	env.fog_density = 0.0020

	var we := WorldEnvironment.new()
	we.name = "WorldEnvironment"
	we.environment = env
	_add(root, we, root)

	var sun := DirectionalLight3D.new()
	sun.name = "SunLight"
	sun.light_color = Color(1.0, 0.94, 0.84)
	sun.light_energy = 1.45
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 90.0
	sun.rotation_degrees = Vector3(-38.0, -34.0, 0.0)
	_add(root, sun, root)

	# NY Harbor Water
	var water_mat := _make_mat(Color(0.07, 0.24, 0.40), "", Vector3.ONE, 0.18, 0.35)
	_make_box_static(root, root, "HarborWater", Vector3(0.0, -2.5, -185.0), Vector3(440.0, 0.4, 270.0), water_mat, false)

	# Liberty Island Stone Base & Statue of Liberty
	var island_mat := _make_mat(Color(0.28, 0.36, 0.24), "", Vector3.ONE, 0.9)
	_make_box_static(root, root, "LibertyIsland", Vector3(54.0, -1.6, -126.0), Vector3(24.0, 2.2, 24.0), island_mat, false)
	var liberty := _inst_glb("res://assets/models/world/statue_of_liberty.glb", "StatueOfLiberty", deg_to_rad(-28.0))
	liberty.position = Vector3(54.0, -0.5, -126.0)
	liberty.scale = Vector3(1.15, 1.15, 1.15)
	_add(root, liberty, root)

	# Brooklyn-style Suspension Bridge spanning East-West across harbor (length is Z in GLB -> rotate 90 deg)
	var bridge := _inst_glb("res://assets/models/world/brooklyn_bridge.glb", "BrooklynBridge", PI * 0.5)
	bridge.position = Vector3(-16.0, -2.2, -104.0)
	_add(root, bridge, root)

	# Manhattan Skyline Silhouette Towers
	var sky_mat := _make_mat(Color(0.75, 0.82, 0.92), "res://assets/textures/ny_skyscraper.png", Vector3(3.0, 8.0, 1.0), 0.35, 0.25)
	var spire_mat := _make_mat(Color(0.84, 0.90, 0.98), "res://assets/textures/ny_skyscraper.png", Vector3(4.0, 12.0, 1.0), 0.25, 0.45)
	var skyline_specs := [
		[-88, -150, 18, 54, 18], [-66, -162, 16, 72, 16], [-48, -148, 15, 58, 15],
		[-32, -168, 20, 86, 20], [-14, -175, 22, 118, 22], [10, -164, 18, 82, 18],
		[28, -152, 16, 64, 16], [46, -172, 18, 76, 18], [72, -165, 20, 62, 20],
		[-98, -182, 22, 68, 22], [-4, -196, 24, 96, 24], [36, -192, 20, 88, 20],
	]
	for idx in range(skyline_specs.size()):
		var s = skyline_specs[idx]
		var h: float = float(s[3])
		var mat := spire_mat if idx == 4 else sky_mat
		_make_box_static(root, root, "SkyTower_%d" % idx, Vector3(float(s[0]), h * 0.5 - 2.2, float(s[1])), Vector3(float(s[2]), h, float(s[4])), mat, false)
	# Spire antenna on One-WTC-inspired central tower
	_make_box_static(root, root, "CentralSpire", Vector3(-14.0, 126.0, -175.0), Vector3(1.4, 22.0, 1.4), _make_mat(Color(0.88, 0.92, 0.96), "", Vector3.ONE, 0.3, 0.8), false)

	_save_scene(root, "res://scenes/world/NewYorkHarborBackdrop.tscn")


func _build_chapter1_world_scene() -> void:
	var root := Node3D.new()
	root.name = "NewYorkChapter1"
	root.set_script(load("res://scripts/world/NewYorkChapter1.gd"))

	var backdrop := _inst_glb("res://scenes/world/NewYorkHarborBackdrop.tscn", "HarborBackdrop")
	_add(root, backdrop, root)

	var skyline_node := Node3D.new()
	skyline_node.name = "Skyline"
	_add(root, skyline_node, root)
	var chopper := _inst_glb("res://scenes/world/Chopper.tscn", "Chopper")
	chopper.position = Vector3(10.0, 26.0, -35.0)
	_add(skyline_node, chopper, root)

	# World Geometry & Colliders
	var geo := Node3D.new()
	geo.name = "CityGeometry"
	_add(root, geo, root)

	var mat_road := _make_mat(Color(1, 1, 1), "res://assets/textures/ny_road.png", Vector3(1.0, 10.0, 1.0), 0.88)
	var mat_road_x := _make_mat(Color(1, 1, 1), "res://assets/textures/ny_road.png", Vector3(1.0, 8.0, 1.0), 0.88)
	var mat_walk := _make_mat(Color(1, 1, 1), "res://assets/textures/ny_sidewalk.png", Vector3(8.0, 16.0, 1.0), 0.86)
	var mat_plaza := _make_mat(Color(0.95, 0.93, 0.88), "res://assets/textures/ny_sidewalk.png", Vector3(6.0, 6.0, 1.0), 0.82)
	var mat_brown := _make_mat(Color(1, 1, 1), "res://assets/textures/ny_brownstone.png", Vector3(2.0, 2.5, 1.0), 0.85)
	var mat_glass := _make_mat(Color(0.92, 0.96, 1.0), "res://assets/textures/ny_skyscraper.png", Vector3(2.5, 4.0, 1.0), 0.40, 0.20)
	var mat_ware := _make_mat(Color(0.92, 0.92, 0.94), "res://assets/textures/ny_warehouse.png", Vector3(2.0, 1.5, 1.0), 0.82)
	var mat_metal := _make_mat(Color(0.32, 0.36, 0.42), "res://assets/textures/ny_warehouse.png", Vector3(4.0, 4.0, 1.0), 0.45, 0.65)
	var mat_crate_gold := _make_mat(Color(0.75, 0.56, 0.22), "", Vector3.ONE, 0.62, 0.25)
	var mat_crate_dark := _make_mat(Color(0.18, 0.24, 0.32), "", Vector3.ONE, 0.70, 0.20)
	var mat_lamp_pole := _make_mat(Color(0.14, 0.16, 0.20), "", Vector3.ONE, 0.45, 0.75)
	var mat_lamp_bulb := _make_mat(Color(1.0, 0.90, 0.58), "", Vector3.ONE, 0.2, 0.0, Color(1.0, 0.84, 0.45), 2.5)

	# Solid unified playable ground slab so player can never fall through seams!
	_make_box_static(geo, root, "PlayableBase", Vector3(0.0, -0.5, 6.0), Vector3(84.0, 1.0, 114.0), mat_walk, true)
	# Main N-S Avenue Asphalt Strip
	_make_box_static(geo, root, "MainAvenueRoad", Vector3(0.0, 0.02, 8.0), Vector3(11.0, 0.04, 96.0), mat_road, false)
	# E-W Cross Avenue Asphalt Strip rotated 90 deg so lane markings align East-West!
	var cross_road := _make_box_static(geo, root, "CrossAvenueRoad", Vector3(0.0, 0.03, 18.0), Vector3(10.5, 0.04, 82.0), mat_road_x, false)
	cross_road.rotation.y = PI * 0.5

	# Liberty Plaza Overlook South Patio
	_make_box_static(geo, root, "LibertyPlazaPad", Vector3(0.0, 0.04, 42.0), Vector3(32.0, 0.08, 22.0), mat_plaza, true)
	# Clue Surveillance Kiosk Alcove (East Plaza)
	_make_box_static(geo, root, "ClueKioskWall", Vector3(15.5, 1.6, 29.0), Vector3(1.2, 3.2, 5.5), mat_ware, true)
	_make_box_static(geo, root, "ClueKioskRoof", Vector3(13.2, 3.3, 29.0), Vector3(5.8, 0.3, 5.8), mat_metal, true)

	# Metal Harbor Waterfront Pier Deck (North Extraction Dock) -> triggers metallic footsteps!
	_make_box_static(geo, root, "HarborPierDeck", Vector3(0.0, 0.05, -50.0), Vector3(32.0, 0.14, 18.0), mat_metal, true, "metal_surface")
	# Pier Guard Railings (North edge overlooking harbor + Statue of Liberty!)
	_make_box_static(geo, root, "PierRailLeft", Vector3(-10.0, 0.65, -58.8), Vector3(11.5, 1.1, 0.35), mat_lamp_pole, true)
	_make_box_static(geo, root, "PierRailRight", Vector3(10.0, 0.65, -58.8), Vector3(11.5, 1.1, 0.35), mat_lamp_pole, true)
	_make_box_static(geo, root, "PierRailCenter", Vector3(0.0, 0.65, -58.8), Vector3(8.5, 1.1, 0.35), mat_lamp_pole, true)

	# Perimeter New York Buildings framing the playable district
	var bldgs := [
		["WestBrownstone_1", Vector3(-25.0, 8.0, 40.0), Vector3(12.0, 16.0, 22.0), mat_brown],
		["WestSkyscraper_1", Vector3(-27.0, 14.0, 2.0), Vector3(14.0, 28.0, 18.0), mat_glass],
		["WestWarehouse_1", Vector3(-24.0, 6.0, -24.0), Vector3(12.0, 12.0, 24.0), mat_ware],
		["EastBrownstone_1", Vector3(25.0, 8.5, 40.0), Vector3(12.0, 17.0, 22.0), mat_brown],
		["EastSkyscraper_1", Vector3(27.0, 15.0, 2.0), Vector3(14.0, 30.0, 18.0), mat_glass],
		["EastWarehouse_1", Vector3(24.0, 6.5, -24.0), Vector3(12.0, 13.0, 24.0), mat_ware],
		["SouthPlazaTower", Vector3(0.0, 11.0, 58.0), Vector3(54.0, 22.0, 8.0), mat_brown],
		["WestBoundaryWall", Vector3(-39.0, 3.0, 18.0), Vector3(4.0, 6.0, 100.0), mat_ware],
		["EastBoundaryWall", Vector3(39.0, 3.0, 18.0), Vector3(4.0, 6.0, 100.0), mat_ware],
	]
	for b in bldgs:
		_make_box_static(geo, root, b[0], b[1], b[2], b[3], true)

	# Stealth Cover Crates & Shipping Containers in the Security Corridor (Z = -4 to -40)
	var covers := [
		["CoverCrate_1", Vector3(-11.0, 0.95, 2.0), Vector3(2.8, 1.9, 2.8), mat_crate_dark],
		["CoverCrate_2", Vector3(-9.5, 1.1, -8.5), Vector3(3.4, 2.2, 2.4), mat_crate_gold],
		["CoverContainer_1", Vector3(-12.5, 1.4, -18.5), Vector3(3.2, 2.8, 6.4), mat_crate_dark],
		["CoverCrate_3", Vector3(10.5, 1.0, -10.5), Vector3(3.0, 2.0, 3.0), mat_crate_dark],
		["CoverContainer_2", Vector3(9.5, 1.4, -22.5), Vector3(3.2, 2.8, 5.8), mat_crate_gold],
		["CoverBarrier_1", Vector3(-2.5, 0.75, -24.5), Vector3(4.2, 1.5, 1.1), mat_crate_dark],
		["CoverBarrier_2", Vector3(4.0, 0.75, -34.5), Vector3(4.2, 1.5, 1.1), mat_crate_dark],
		["CoverCrate_4", Vector3(-8.5, 1.0, -37.0), Vector3(2.8, 2.0, 2.8), mat_crate_gold],
		# Jumpable step crates near plaza & alley
		["JumpBox_1", Vector3(-14.5, 0.45, 34.0), Vector3(2.2, 0.9, 2.2), mat_crate_gold],
		["JumpBox_2", Vector3(-14.5, 0.95, 31.4), Vector3(2.2, 1.9, 2.2), mat_crate_dark],
	]
	for cv in covers:
		_make_box_static(geo, root, cv[0], cv[1], cv[2], cv[3], true)

	# NY Street Lamps lining the sidewalks
	var lamp_positions := [
		Vector3(-7.0, 0.0, 38.0), Vector3(7.0, 0.0, 38.0),
		Vector3(-7.0, 0.0, 25.0), Vector3(7.0, 0.0, 25.0),
		Vector3(-7.0, 0.0, 8.0), Vector3(7.0, 0.0, 8.0),
		Vector3(-7.0, 0.0, -14.0), Vector3(7.0, 0.0, -14.0),
		Vector3(-12.0, 0.0, -45.0), Vector3(12.0, 0.0, -45.0),
	]
	for li in range(lamp_positions.size()):
		var lp: Vector3 = lamp_positions[li]
		_make_box_static(geo, root, "LampPole_%d" % li, lp + Vector3(0.0, 2.5, 0.0), Vector3(0.22, 5.0, 0.22), mat_lamp_pole, false)
		_make_box_static(geo, root, "LampHead_%d" % li, lp + Vector3(0.0, 5.05, 0.0), Vector3(0.55, 0.25, 0.55), mat_lamp_bulb, false)

	# Glowing Marked Gold Corridor Route Markers (revealed once Clue #1 is collected)
	var markers := Node3D.new()
	markers.name = "CorridorMarkers"
	_add(root, markers, root)
	var route_pts := [
		Vector3(8.5, 0.09, 22.0),
		Vector3(-8.5, 0.09, 8.0),
		Vector3(-8.5, 0.09, -4.0),
		Vector3(-7.5, 0.09, -15.0),
		Vector3(-4.0, 0.09, -28.0),
		Vector3(0.0, 0.14, -40.0),
		Vector3(0.0, 0.14, -47.0),
	]
	for mi in range(route_pts.size()):
		var m_inst := MeshInstance3D.new()
		m_inst.name = "RouteMarker_%d" % mi
		var cyl := CylinderMesh.new()
		cyl.top_radius = 0.72
		cyl.bottom_radius = 0.72
		cyl.height = 0.08
		m_inst.mesh = cyl
		m_inst.position = route_pts[mi]
		m_inst.material_override = _make_mat(Color(1.0, 0.84, 0.25, 0.65), "", Vector3.ONE, 0.3, 0.5, Color(1.0, 0.80, 0.22), 2.2, true)
		_add(markers, m_inst, root)

	# Triggers
	var triggers := Node3D.new()
	triggers.name = "Triggers"
	_add(root, triggers, root)
	var trig := Area3D.new()
	trig.name = "CorridorClearedTrigger"
	trig.position = Vector3(0.0, 1.5, -28.0)
	trig.collision_layer = 8
	trig.collision_mask = 2
	var tcs := CollisionShape3D.new()
	var tbs := BoxShape3D.new()
	tbs.size = Vector3(28.0, 4.0, 4.0)
	tcs.shape = tbs
	_add(triggers, trig, root)
	_add(trig, tcs, root)

	# Interactables
	var inter := Node3D.new()
	inter.name = "Interactables"
	_add(root, inter, root)
	var clue := _inst_glb("res://scenes/world/IntelClue.tscn", "IntelClue")
	clue.position = Vector3(11.8, 0.08, 29.0)
	_add(inter, clue, root)

	var vault := _inst_glb("res://scenes/world/MissionTarget.tscn", "MissionTarget")
	vault.position = Vector3(0.0, 0.12, -52.5)
	_add(inter, vault, root)

	# Hero Spawn
	var hero := _inst_glb("res://scenes/characters/Hero.tscn", "Hero")
	hero.position = Vector3(0.0, 0.15, 45.0)
	_add(root, hero, root)

	# Enemy Patrols (3 guards with crisp readable patrol paths)
	var enemies_node := Node3D.new()
	enemies_node.name = "Enemies"
	_add(root, enemies_node, root)

	var e1 := _inst_glb("res://scenes/characters/EnemyPatrol.tscn", "EnemyGuard_1")
	e1.position = Vector3(-6.0, 0.15, -6.0)
	_add(enemies_node, e1, root)
	for wi in range(2):
		var wp := Marker3D.new()
		wp.name = "WP%d" % (wi + 1)
		wp.position = Vector3(0.0, 0.0, 0.0) if wi == 0 else Vector3(0.0, 0.0, -15.0)
		_add(e1, wp, root)

	var e2 := _inst_glb("res://scenes/characters/EnemyPatrol.tscn", "EnemyGuard_2")
	e2.position = Vector3(5.5, 0.15, -24.0)
	_add(enemies_node, e2, root)
	for wi in range(2):
		var wp := Marker3D.new()
		wp.name = "WP%d" % (wi + 1)
		wp.position = Vector3(0.0, 0.0, 0.0) if wi == 0 else Vector3(-10.0, 0.0, -10.0)
		_add(e2, wp, root)

	var e3 := _inst_glb("res://scenes/characters/EnemyPatrol.tscn", "EnemyGuard_3")
	e3.position = Vector3(-6.0, 0.15, -40.0)
	_add(enemies_node, e3, root)
	for wi in range(2):
		var wp := Marker3D.new()
		wp.name = "WP%d" % (wi + 1)
		wp.position = Vector3(0.0, 0.0, 0.0) if wi == 0 else Vector3(13.0, 0.0, 0.0)
		_add(e3, wp, root)

	# Pedestrians (4 civilians on plaza & sidewalks)
	var peds_node := Node3D.new()
	peds_node.name = "Pedestrians"
	_add(root, peds_node, root)
	var ped_routes := [
		[Vector3(-10.5, 0.08, 42.0), Vector3(-10.5, 0.08, 25.0)],
		[Vector3(10.5, 0.08, 36.0), Vector3(-6.0, 0.08, 36.0)],
		[Vector3(-14.0, 0.08, 11.5), Vector3(14.0, 0.08, 11.5)],
		[Vector3(14.0, 0.08, 24.5), Vector3(-12.0, 0.08, 24.5)],
	]
	for pi in range(ped_routes.size()):
		var p := _inst_glb("res://scenes/characters/Pedestrian.tscn", "Pedestrian_%d" % pi)
		p.position = ped_routes[pi][0]
		_add(peds_node, p, root)
		for wi in range(2):
			var wp := Marker3D.new()
			wp.name = "WP%d" % (wi + 1)
			wp.position = ped_routes[pi][wi] - ped_routes[pi][0]
			_add(p, wp, root)

	# Traffic Vehicles (2 NY Cabs + 1 Patrol Car looping along the Cross Street & Main Avenue)
	var traf_node := Node3D.new()
	traf_node.name = "Traffic"
	_add(root, traf_node, root)
	var t1 := _inst_glb("res://scenes/world/TrafficTaxi.tscn", "Taxi_Cross_1")
	t1.position = Vector3(-30.0, 0.05, 16.0)
	_add(traf_node, t1, root)
	for pt in [Vector3(0, 0, 0), Vector3(60, 0, 0), Vector3(60, 0, 4), Vector3(0, 0, 4)]:
		var wp := Marker3D.new()
		wp.name = "WP_" + str(randi())
		wp.position = pt
		_add(t1, wp, root)

	var t2 := _inst_glb("res://scenes/world/TrafficTaxi.tscn", "Taxi_Cross_2")
	t2.position = Vector3(28.0, 0.05, 20.0)
	_add(traf_node, t2, root)
	for pt in [Vector3(0, 0, 0), Vector3(-58, 0, 0), Vector3(-58, 0, -4), Vector3(0, 0, -4)]:
		var wp := Marker3D.new()
		wp.name = "WP_" + str(randi())
		wp.position = pt
		_add(t2, wp, root)

	var t3 := _inst_glb("res://scenes/world/TrafficPolice.tscn", "Police_Ave")
	t3.position = Vector3(2.8, 0.05, 30.0)
	_add(traf_node, t3, root)
	for pt in [Vector3(0, 0, 0), Vector3(0, 0, -32), Vector3(-5.6, 0, -32), Vector3(-5.6, 0, 0)]:
		var wp := Marker3D.new()
		wp.name = "WP_" + str(randi())
		wp.position = pt
		_add(t3, wp, root)

	# Cutscene Camera
	var cut_cam := Camera3D.new()
	cut_cam.name = "CutsceneCamera"
	cut_cam.far = 420.0
	_add(root, cut_cam, root)

	# HUD, PauseLayer, EndingLayer
	var hud := _inst_scene("res://scenes/ui/GameHUD.tscn", "GameHUD")
	_add(root, hud, root)

	var pause_layer := CanvasLayer.new()
	pause_layer.name = "PauseLayer"
	pause_layer.layer = 10
	pause_layer.process_mode = Node.PROCESS_MODE_ALWAYS
	_add(root, pause_layer, root)
	var pause_menu := _inst_scene("res://scenes/ui/PauseMenu.tscn", "PauseMenu")
	_add(pause_layer, pause_menu, root)

	var end_layer := CanvasLayer.new()
	end_layer.name = "EndingLayer"
	end_layer.layer = 12
	_add(root, end_layer, root)
	var end_ui := _inst_scene("res://scenes/ui/EndingCinematic.tscn", "EndingCinematic")
	_add(end_layer, end_ui, root)

	_save_scene(root, "res://scenes/world/NewYorkChapter1.tscn")


func _build_main_menu_scene() -> void:
	var root := Control.new()
	root.name = "MainMenu"
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.set_script(load("res://scripts/ui/MainMenu.gd"))

	var bg3d := Node3D.new()
	bg3d.name = "Backdrop3D"
	_add(root, bg3d, root)
	var backdrop := _inst_glb("res://scenes/world/NewYorkHarborBackdrop.tscn", "HarborBackdrop")
	_add(bg3d, backdrop, root)

	var mat_terrace := _make_mat(Color(0.18, 0.20, 0.25), "res://assets/textures/ny_sidewalk.png", Vector3(4, 4, 1), 0.75)
	_make_box_static(bg3d, root, "OverlookTerrace", Vector3(0.0, -0.3, 0.0), Vector3(14.0, 0.6, 14.0), mat_terrace, false)

	var hero_piv := Node3D.new()
	hero_piv.name = "HeroShowcasePivot"
	hero_piv.position = Vector3(1.15, 0.0, 0.0)
	hero_piv.rotation.y = deg_to_rad(158.0)
	_add(bg3d, hero_piv, root)
	var hero_m := _inst_glb("res://assets/models/characters/sana_hero.glb", "HeroMesh", _hero_model_yaw_offset)
	_add(hero_piv, hero_m, root)

	var chopper := _inst_glb("res://scenes/world/Chopper.tscn", "MenuChopper")
	chopper.position = Vector3(-8.0, 14.0, -32.0)
	_add(bg3d, chopper, root)

	var cam := Camera3D.new()
	cam.name = "ShowcaseCamera"
	cam.position = Vector3(0.05, 1.44, 3.25)
	cam.rotation = Vector3(deg_to_rad(-3.0), deg_to_rad(-4.0), 0.0)
	cam.current = true
	cam.far = 420.0
	_add(bg3d, cam, root)

	var ui := CanvasLayer.new()
	ui.name = "UILayer"
	_add(root, ui, root)

	var left_bg := ColorRect.new()
	left_bg.name = "LeftBackdrop"
	left_bg.position = Vector2(24.0, 18.0)
	left_bg.size = Vector2(506.0, 684.0)
	left_bg.color = Color(0.03, 0.05, 0.09, 0.72)
	left_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_add(ui, left_bg, root)

	var left_col := VBoxContainer.new()
	left_col.name = "LeftColumn"
	left_col.position = Vector2(44.0, 34.0)
	left_col.size = Vector2(476.0, 650.0)
	left_col.add_theme_constant_override("separation", 14)
	_add(ui, left_col, root)

	var badge := TextureRect.new()
	badge.name = "SiidonaBadge"
	badge.texture = load("res://assets/ui/siidona_badge.png")
	badge.custom_minimum_size = Vector2(360, 68)
	badge.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	badge.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT
	_add(left_col, badge, root)

	var logo := TextureRect.new()
	logo.name = "GameLogo"
	logo.texture = load("res://assets/ui/sana_pearl_logo.png")
	logo.custom_minimum_size = Vector2(460, 188)
	logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT
	_add(left_col, logo, root)

	var chap := Label.new()
	chap.name = "ChapterLabel"
	chap.text = "CHAPTER 1 — THE NEW YORK MISSION: THE PEARL TRACE"
	chap.add_theme_color_override("font_color", Color(0.98, 0.85, 0.42))
	chap.add_theme_font_size_override("font_size", 15)
	_add(left_col, chap, root)

	var btns := VBoxContainer.new()
	btns.name = "MenuButtons"
	btns.custom_minimum_size = Vector2(340, 0)
	btns.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	btns.add_theme_constant_override("separation", 10)
	_add(left_col, btns, root)

	for pair in [
		["BtnPlay", "PLAY CHAPTER 1"],
		["BtnContinue", "CONTINUE CHECKPOINT"],
		["BtnReplayIntro", "REPLAY INTRO CINEMATIC"],
		["BtnSettings", "SETTINGS"],
		["BtnCredits", "AUDIO & CREDITS"],
	]:
		var b := Button.new()
		b.name = pair[0]
		b.text = pair[1]
		b.custom_minimum_size = Vector2(320, 48)
		_add(btns, b, root)

	var settings := _inst_scene("res://scenes/ui/SettingsPanel.tscn", "SettingsPanel") as Control
	settings.visible = false
	settings.position = Vector2(580, 140)
	_add(ui, settings, root)

	# Credits modal
	var cmod := PanelContainer.new()
	cmod.name = "CreditsModal"
	cmod.visible = false
	cmod.position = Vector2(540, 140)
	cmod.custom_minimum_size = Vector2(560, 380)
	_add(ui, cmod, root)
	var cmarg := MarginContainer.new()
	cmarg.name = "Margin"
	for side in ["margin_left", "margin_top", "margin_right", "margin_bottom"]:
		cmarg.add_theme_constant_override(side, 22)
	_add(cmod, cmarg, root)
	var cvbox := VBoxContainer.new()
	cvbox.name = "VBox"
	cvbox.add_theme_constant_override("separation", 12)
	_add(cmarg, cvbox, root)
	var ct := Label.new()
	ct.name = "Title"
	ct.text = "CREDITS & AUDIO LICENSES"
	ct.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	ct.add_theme_color_override("font_color", Color(0.97, 0.82, 0.36))
	ct.add_theme_font_size_override("font_size", 22)
	_add(cvbox, ct, root)
	var cb := Label.new()
	cb.name = "Body"
	cb.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	cb.text = "SIIDONA GAMES\nSIIDONA ENTERTAINMENT — An entertainment initiative by MELAX DIGITALS\n\nAll orchestral African-percussion BGM tracks (intro_16s, explore_loop, stealth_loop, chase_loop, victory_theme) and all sound effects in assets/audio/ are 100% original compositions & procedural synthesis created specifically for SANA PEARL: CORRIDOR PURSUIT (CC0 / Full Commercial Ownership).\n\nSee assets/audio/AUDIO_CREDITS_AND_LICENSES.md for track inventory."
	_add(cvbox, cb, root)
	var cclose := Button.new()
	cclose.name = "BtnCloseCredits"
	cclose.text = "CLOSE"
	cclose.custom_minimum_size = Vector2(0, 44)
	_add(cvbox, cclose, root)

	_save_scene(root, "res://scenes/ui/MainMenu.tscn")


func _build_cinematic_intro_scene() -> void:
	var root := Control.new()
	root.name = "CinematicIntro"
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.set_script(load("res://scripts/boot/CinematicIntro.gd"))

	var stage := Node3D.new()
	stage.name = "Stage3D"
	_add(root, stage, root)

	var backdrop := _inst_glb("res://scenes/world/NewYorkHarborBackdrop.tscn", "HarborBackdrop")
	_add(stage, backdrop, root)

	var mat_terrace := _make_mat(Color(0.16, 0.19, 0.24), "res://assets/textures/ny_sidewalk.png", Vector3(4, 4, 1), 0.75)
	_make_box_static(stage, root, "HeroOverlook", Vector3(0.0, -0.3, 0.0), Vector3(12.0, 0.6, 12.0), mat_terrace, false)

	var hero_show := Node3D.new()
	hero_show.name = "HeroShowcase"
	hero_show.position = Vector3(0.0, 0.0, 0.0)
	hero_show.rotation.y = PI
	_add(stage, hero_show, root)
	var hero_m := _inst_glb("res://assets/models/characters/sana_hero.glb", "HeroMesh", _hero_model_yaw_offset)
	_add(hero_show, hero_m, root)

	var f_pearl := Node3D.new()
	f_pearl.name = "FloatingPearl"
	f_pearl.position = Vector3(0.65, 2.1, 0.5)
	_add(stage, f_pearl, root)
	var orb := _inst_glb("res://assets/models/world/sana_pearl_pickup.glb", "PearlOrb")
	_add(f_pearl, orb, root)

	var chopper := _inst_glb("res://scenes/world/Chopper.tscn", "Chopper")
	chopper.position = Vector3(-12.0, 14.0, -34.0)
	_add(stage, chopper, root)

	var cam_rig := Node3D.new()
	cam_rig.name = "CinematicCamRig"
	cam_rig.position = Vector3(-12.0, 7.5, -22.0)
	_add(stage, cam_rig, root)
	var cam := Camera3D.new()
	cam.name = "Camera3D"
	cam.current = true
	cam.far = 420.0
	_add(cam_rig, cam, root)

	var overlay := CanvasLayer.new()
	overlay.name = "Overlay"
	_add(root, overlay, root)

	var curtain := ColorRect.new()
	curtain.name = "BlackCurtain"
	curtain.set_anchors_preset(Control.PRESET_FULL_RECT)
	curtain.color = Color(0.02, 0.03, 0.06, 1.0)
	curtain.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_add(overlay, curtain, root)

	var studio := VBoxContainer.new()
	studio.name = "StudioCard"
	studio.set_anchors_preset(Control.PRESET_CENTER)
	studio.offset_left = -360
	studio.offset_right = 360
	studio.offset_top = -90
	studio.offset_bottom = 90
	studio.alignment = BoxContainer.ALIGNMENT_CENTER
	studio.add_theme_constant_override("separation", 10)
	_add(overlay, studio, root)
	var s1 := Label.new()
	s1.text = "SIIDONA ENTERTAINMENT"
	s1.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	s1.add_theme_color_override("font_color", Color(0.98, 0.83, 0.36))
	s1.add_theme_font_size_override("font_size", 40)
	_add(studio, s1, root)
	var s2 := Label.new()
	s2.text = "An entertainment initiative by MELAX DIGITALS"
	s2.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	s2.add_theme_color_override("font_color", Color(0.90, 0.92, 0.97))
	s2.add_theme_font_size_override("font_size", 20)
	_add(studio, s2, root)

	var tcard := VBoxContainer.new()
	tcard.name = "TitleCard"
	tcard.set_anchors_preset(Control.PRESET_CENTER)
	tcard.offset_left = -380
	tcard.offset_right = 380
	tcard.offset_top = -170
	tcard.offset_bottom = 170
	tcard.alignment = BoxContainer.ALIGNMENT_CENTER
	_add(overlay, tcard, root)
	var logo_tr := TextureRect.new()
	logo_tr.texture = load("res://assets/ui/sana_pearl_logo.png")
	logo_tr.custom_minimum_size = Vector2(720, 290)
	logo_tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	logo_tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT
	_add(tcard, logo_tr, root)

	var chap_lbl := Label.new()
	chap_lbl.name = "ChapterBanner"
	chap_lbl.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	chap_lbl.offset_top = -110
	chap_lbl.offset_bottom = -42
	chap_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	chap_lbl.text = "CHAPTER 1 — THE NEW YORK MISSION"
	chap_lbl.add_theme_color_override("font_color", Color(0.98, 0.85, 0.40))
	chap_lbl.add_theme_font_size_override("font_size", 28)
	_add(overlay, chap_lbl, root)

	var skip := Button.new()
	skip.name = "SkipButton"
	skip.text = "SKIP INTRO >>"
	skip.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	skip.offset_left = -190
	skip.offset_top = -66
	skip.offset_right = -24
	skip.offset_bottom = -20
	_add(overlay, skip, root)

	_save_scene(root, "res://scenes/boot/CinematicIntro.tscn")
