extends Area3D

signal destination_reached

@onready var case_pivot: Node3D = $CasePivot
@onready var glow_light: OmniLight3D = $GlowLight

var _activated: bool = false
var _time: float = 0.0


func _ready() -> void:
	add_to_group("mission_target")
	body_entered.connect(_on_body_entered)
	body_exited.connect(_on_body_exited)


func _process(delta: float) -> void:
	_time += delta
	if glow_light:
		glow_light.light_energy = 1.6 + sin(_time * 3.0) * 0.5


func _on_body_entered(body: Node3D) -> void:
	if _activated:
		return
	if body.is_in_group("player"):
		if GameManager.clues_collected < GameManager.total_clues:
			GameManager.emit_signal("toast_message", "Find the Intelligence Clue first before opening the Vault!")
		else:
			GameManager.set_interaction_prompt(true, "Inspect Pearl Containment Terminal", self)


func _on_body_exited(body: Node3D) -> void:
	if body.is_in_group("player") and GameManager.active_interactable == self:
		GameManager.set_interaction_prompt(false, "", null)


func interact(_hero: Node) -> void:
	if _activated or GameManager.clues_collected < GameManager.total_clues:
		return
	_activated = true
	if GameManager.active_interactable == self:
		GameManager.set_interaction_prompt(false, "", null)
	AudioDirector.play_sfx("pearl_chime", 0.0)
	emit_signal("destination_reached")
