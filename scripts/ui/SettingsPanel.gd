extends PanelContainer

signal closed

@onready var master_slider: HSlider = $Margin/VBox/MasterRow/MasterSlider
@onready var music_slider: HSlider = $Margin/VBox/MusicRow/MusicSlider
@onready var sfx_slider: HSlider = $Margin/VBox/SfxRow/SfxSlider
@onready var mute_music_check: CheckButton = $Margin/VBox/MuteMusicCheck
@onready var sens_slider: HSlider = $Margin/VBox/SensRow/SensSlider
@onready var fps_btn: Button = $Margin/VBox/FpsRow/FpsToggleBtn
@onready var touch_check: CheckButton = $Margin/VBox/TouchControlsCheck
@onready var close_btn: Button = $Margin/VBox/CloseBtn


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	master_slider.value_changed.connect(_on_master_changed)
	music_slider.value_changed.connect(_on_music_changed)
	sfx_slider.value_changed.connect(_on_sfx_changed)
	mute_music_check.toggled.connect(_on_mute_toggled)
	sens_slider.value_changed.connect(_on_sens_changed)
	fps_btn.pressed.connect(_on_fps_pressed)
	touch_check.toggled.connect(_on_touch_toggled)
	close_btn.pressed.connect(_on_close_pressed)
	refresh_from_manager()


func refresh_from_manager() -> void:
	master_slider.set_value_no_signal(GameManager.master_volume * 100.0)
	music_slider.set_value_no_signal(GameManager.music_volume * 100.0)
	sfx_slider.set_value_no_signal(GameManager.sfx_volume * 100.0)
	mute_music_check.set_pressed_no_signal(GameManager.music_muted)
	sens_slider.set_value_no_signal(GameManager.camera_sensitivity * 100.0)
	fps_btn.text = "30 FPS (Android Target)" if GameManager.target_fps <= 30 else "60 FPS (Smooth)"
	touch_check.set_pressed_no_signal(GameManager.show_touch_controls)


func _on_master_changed(val: float) -> void:
	GameManager.master_volume = val / 100.0
	GameManager.apply_settings()


func _on_music_changed(val: float) -> void:
	GameManager.music_volume = val / 100.0
	GameManager.apply_settings()


func _on_sfx_changed(val: float) -> void:
	GameManager.sfx_volume = val / 100.0
	GameManager.apply_settings()


func _on_mute_toggled(toggled: bool) -> void:
	AudioDirector.play_sfx("ui_click", -5.0)
	GameManager.music_muted = toggled
	GameManager.apply_settings()


func _on_sens_changed(val: float) -> void:
	GameManager.camera_sensitivity = val / 100.0
	GameManager.apply_settings()


func _on_fps_pressed() -> void:
	AudioDirector.play_sfx("ui_click", -5.0)
	GameManager.target_fps = 60 if GameManager.target_fps <= 30 else 30
	fps_btn.text = "30 FPS (Android Target)" if GameManager.target_fps <= 30 else "60 FPS (Smooth)"
	GameManager.apply_settings()


func _on_touch_toggled(toggled: bool) -> void:
	AudioDirector.play_sfx("ui_click", -5.0)
	GameManager.show_touch_controls = toggled
	GameManager.apply_settings()


func _on_close_pressed() -> void:
	AudioDirector.play_sfx("ui_click", -4.0)
	GameManager.save_settings()
	visible = false
	emit_signal("closed")
