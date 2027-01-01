extends Node

enum MusicState {
	NONE,
	INTRO,
	EXPLORE,
	STEALTH,
	CHASE,
	VICTORY,
}

const MUSIC_PATHS := {
	MusicState.INTRO: "res://assets/audio/music/intro_16s.ogg",
	MusicState.EXPLORE: "res://assets/audio/music/explore_loop.ogg",
	MusicState.STEALTH: "res://assets/audio/music/stealth_loop.ogg",
	MusicState.CHASE: "res://assets/audio/music/chase_loop.ogg",
	MusicState.VICTORY: "res://assets/audio/music/victory_theme.ogg",
}

const SFX_PATHS := {
	"footstep_concrete_1": "res://assets/audio/sfx/footstep_concrete_1.ogg",
	"footstep_concrete_2": "res://assets/audio/sfx/footstep_concrete_2.ogg",
	"footstep_metal_1": "res://assets/audio/sfx/footstep_metal_1.ogg",
	"footstep_metal_2": "res://assets/audio/sfx/footstep_metal_2.ogg",
	"jump": "res://assets/audio/sfx/jump.ogg",
	"land": "res://assets/audio/sfx/land.ogg",
	"enemy_step": "res://assets/audio/sfx/enemy_step.ogg",
	"enemy_alert": "res://assets/audio/sfx/enemy_alert.ogg",
	"enemy_search": "res://assets/audio/sfx/enemy_search.ogg",
	"mission_notify": "res://assets/audio/sfx/mission_notify.ogg",
	"pearl_chime": "res://assets/audio/sfx/pearl_chime.ogg",
	"ui_click": "res://assets/audio/sfx/ui_click.ogg",
	"ui_pause": "res://assets/audio/sfx/ui_pause.ogg",
	"ui_resume": "res://assets/audio/sfx/ui_resume.ogg",
	"mission_success": "res://assets/audio/sfx/mission_success.ogg",
	"mission_fail": "res://assets/audio/sfx/mission_fail.ogg",
	"player_hurt": "res://assets/audio/sfx/player_hurt.ogg",
}

var _music_a: AudioStreamPlayer
var _music_b: AudioStreamPlayer
var _active_music_is_a: bool = true
var _ambience_player: AudioStreamPlayer
var _sfx_pool: Array[AudioStreamPlayer] = []
var _sfx_cache: Dictionary = {}
var _music_cache: Dictionary = {}

var current_music_state: int = MusicState.NONE
var _fade_tween: Tween


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_music_a = AudioStreamPlayer.new()
	_music_a.bus = &"Music"
	add_child(_music_a)

	_music_b = AudioStreamPlayer.new()
	_music_b.bus = &"Music"
	add_child(_music_b)

	_ambience_player = AudioStreamPlayer.new()
	_ambience_player.bus = &"Ambience"
	add_child(_ambience_player)

	for i in range(10):
		var p := AudioStreamPlayer.new()
		p.bus = &"SFX"
		add_child(p)
		_sfx_pool.append(p)


func apply_audio_settings(master_lin: float, music_lin: float, sfx_lin: float, music_muted: bool) -> void:
	_set_bus_volume("Master", master_lin)
	_set_bus_volume("Music", 0.0 if music_muted else music_lin)
	_set_bus_volume("SFX", sfx_lin)
	_set_bus_volume("Ambience", sfx_lin * 0.65)
	var music_idx := AudioServer.get_bus_index("Music")
	if music_idx >= 0:
		AudioServer.set_bus_mute(music_idx, music_muted)


func _set_bus_volume(bus_name: String, linear_val: float) -> void:
	var idx := AudioServer.get_bus_index(bus_name)
	if idx < 0:
		return
	var clamped := clampf(linear_val, 0.0, 1.0)
	AudioServer.set_bus_volume_db(idx, linear_to_db(clamped) if clamped > 0.001 else -80.0)


func _load_music_stream(state: int) -> AudioStream:
	if _music_cache.has(state):
		return _music_cache[state]
	var path: String = MUSIC_PATHS.get(state, "")
	if path.is_empty() or not ResourceLoader.exists(path):
		return null
	var stream := ResourceLoader.load(path) as AudioStream
	if stream is AudioStreamOggVorbis:
		var should_loop := (state != MusicState.INTRO and state != MusicState.VICTORY)
		(stream as AudioStreamOggVorbis).loop = should_loop
	_music_cache[state] = stream
	return stream


func play_music(state_name: String, fade_time: float = 1.1) -> void:
	match state_name.to_lower():
		"intro":
			set_music_state(MusicState.INTRO, fade_time)
		"explore":
			set_music_state(MusicState.EXPLORE, fade_time)
		"stealth":
			set_music_state(MusicState.STEALTH, fade_time)
		"chase":
			set_music_state(MusicState.CHASE, fade_time)
		"victory":
			set_music_state(MusicState.VICTORY, fade_time)
		_:
			set_music_state(MusicState.NONE, fade_time)


func set_music_state(new_state: int, fade_time: float = 1.1) -> void:
	if new_state == current_music_state:
		return
	current_music_state = new_state
	if new_state == MusicState.NONE:
		stop_music(fade_time)
		return
	var stream := _load_music_stream(new_state)
	if stream == null:
		return

	var incoming := _music_b if _active_music_is_a else _music_a
	var outgoing := _music_a if _active_music_is_a else _music_b
	_active_music_is_a = not _active_music_is_a

	if _fade_tween and _fade_tween.is_valid():
		_fade_tween.kill()

	incoming.stream = stream
	incoming.volume_db = -40.0 if fade_time > 0.05 else 0.0
	incoming.play()

	if fade_time <= 0.05:
		outgoing.stop()
		return

	_fade_tween = create_tween()
	_fade_tween.set_parallel(true)
	_fade_tween.tween_property(incoming, "volume_db", 0.0, fade_time)
	if outgoing.playing:
		_fade_tween.tween_property(outgoing, "volume_db", -42.0, fade_time)
		_fade_tween.chain().tween_callback(outgoing.stop)


func stop_music(fade_time: float = 0.6) -> void:
	current_music_state = MusicState.NONE
	if _fade_tween and _fade_tween.is_valid():
		_fade_tween.kill()
	if fade_time <= 0.05:
		_music_a.stop()
		_music_b.stop()
		return
	_fade_tween = create_tween()
	_fade_tween.set_parallel(true)
	_fade_tween.tween_property(_music_a, "volume_db", -45.0, fade_time)
	_fade_tween.tween_property(_music_b, "volume_db", -45.0, fade_time)
	_fade_tween.chain().tween_callback(func():
		_music_a.stop()
		_music_b.stop()
	)


func start_city_ambience() -> void:
	var path := "res://assets/audio/sfx/city_ambience_loop.ogg"
	if not ResourceLoader.exists(path):
		return
	var stream := ResourceLoader.load(path) as AudioStream
	if stream is AudioStreamOggVorbis:
		(stream as AudioStreamOggVorbis).loop = true
	if _ambience_player.stream != stream:
		_ambience_player.stream = stream
	if not _ambience_player.playing:
		_ambience_player.volume_db = -2.0
		_ambience_player.play()


func stop_city_ambience() -> void:
	_ambience_player.stop()


func play_sfx(sfx_name: String, volume_db: float = 0.0, pitch_scale: float = 1.0) -> void:
	var path: String = SFX_PATHS.get(sfx_name, "")
	if path.is_empty():
		return
	var stream: AudioStream = _sfx_cache.get(sfx_name, null)
	if stream == null:
		if not ResourceLoader.exists(path):
			return
		stream = ResourceLoader.load(path) as AudioStream
		if stream == null:
			return
		_sfx_cache[sfx_name] = stream

	for player in _sfx_pool:
		if not player.playing:
			player.stream = stream
			player.volume_db = volume_db
			player.pitch_scale = pitch_scale
			player.play()
			return
	# Fallback to first pool slot if busy
	_sfx_pool[0].stream = stream
	_sfx_pool[0].volume_db = volume_db
	_sfx_pool[0].pitch_scale = pitch_scale
	_sfx_pool[0].play()
