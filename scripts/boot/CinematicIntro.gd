extends Control

@onready var camera_rig: Node3D = $Stage3D/CinematicCamRig
@onready var cam: Camera3D = $Stage3D/CinematicCamRig/Camera3D
@onready var hero_pivot: Node3D = $Stage3D/HeroShowcase
@onready var pearl_pivot: Node3D = $Stage3D/FloatingPearl
@onready var chopper: Node3D = $Stage3D/Chopper

@onready var black_curtain: ColorRect = $Overlay/BlackCurtain
@onready var studio_card: VBoxContainer = $Overlay/StudioCard
@onready var title_card: VBoxContainer = $Overlay/TitleCard
@onready var chapter_banner: Label = $Overlay/ChapterBanner
@onready var skip_btn: Button = $Overlay/SkipButton

var _elapsed: float = 0.0
var _done: bool = false
const INTRO_DURATION := 16.0


func _ready() -> void:
	studio_card.modulate.a = 0.0
	title_card.modulate.a = 0.0
	chapter_banner.modulate.a = 0.0
	black_curtain.color = Color(0.02, 0.03, 0.06, 1.0)
	skip_btn.visible = false
	skip_btn.pressed.connect(_finish_intro)

	var ap := _find_anim(hero_pivot)
	if ap and ap.has_animation("Idle"):
		var a := ap.get_animation("Idle")
		if a:
			a.loop_mode = Animation.LOOP_LINEAR
		ap.play("Idle")

	AudioDirector.stop_city_ambience()
	AudioDirector.set_music_state(AudioDirector.MusicState.INTRO, 0.05)


func _find_anim(node: Node) -> AnimationPlayer:
	if node is AnimationPlayer:
		return node as AnimationPlayer
	for c in node.get_children():
		var r := _find_anim(c)
		if r:
			return r
	return null


func _process(delta: float) -> void:
	if _done:
		return
	_elapsed += delta

	if _elapsed > 1.5 and not skip_btn.visible:
		skip_btn.visible = true

	if pearl_pivot:
		pearl_pivot.rotation.y += 1.8 * delta
		pearl_pivot.position.y = 2.1 + sin(_elapsed * 2.2) * 0.12

	# Phase 1 (0 - 4.2s): Deep boom + SIIDONA ENTERTAINMENT / MELAX DIGITALS
	if _elapsed < 4.2:
		var t := _elapsed / 4.2
		if t < 0.25:
			studio_card.modulate.a = clampf(t / 0.25, 0.0, 1.0)
		elif t > 0.78:
			studio_card.modulate.a = clampf((1.0 - t) / 0.22, 0.0, 1.0)
		else:
			studio_card.modulate.a = 1.0
		black_curtain.color.a = 0.96

	# Phase 2 (4.2 - 9.5s): Reveal NY Harbor & SANA PEARL logo
	elif _elapsed < 9.5:
		studio_card.modulate.a = 0.0
		var t := (_elapsed - 4.2) / 5.3
		black_curtain.color.a = maxf(0.0, 0.96 - t * 2.6)
		title_card.modulate.a = clampf(t * 2.2, 0.0, 1.0) if t < 0.78 else clampf((1.0 - t) / 0.22, 0.0, 1.0)
		camera_rig.position = Vector3(lerpf(-12.0, 2.2, t), lerpf(7.5, 2.4, t), lerpf(-22.0, 5.8, t))
		camera_rig.rotation.y = lerpf(-0.55, 0.22, t)
		cam.look_at(Vector3(0.0, 1.8, 0.0), Vector3.UP)

	# Phase 3 (9.5 - 15.8s): Hero dramatic close-up with Ethiopian scarf & skyline
	else:
		title_card.modulate.a = 0.0
		var t := clampf((_elapsed - 9.5) / 6.3, 0.0, 1.0)
		camera_rig.position = Vector3(lerpf(2.2, -1.35, t), lerpf(2.2, 1.68, t), lerpf(5.8, 2.95, t))
		cam.look_at(Vector3(0.0, 1.48, 0.0), Vector3.UP)
		chapter_banner.modulate.a = clampf(t * 3.0, 0.0, 1.0) if t < 0.80 else clampf((1.0 - t) / 0.20, 0.0, 1.0)
		if t > 0.82:
			black_curtain.color.a = clampf((t - 0.82) / 0.18, 0.0, 1.0)

	if _elapsed >= INTRO_DURATION:
		_finish_intro()


func _finish_intro() -> void:
	if _done:
		return
	_done = true
	AudioDirector.play_sfx("ui_click", -6.0)
	get_tree().change_scene_to_file("res://scenes/ui/MainMenu.tscn")
