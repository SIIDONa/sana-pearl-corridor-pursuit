extends Area3D

@export var clue_title: String = "Encrypted Pearl Beacon"
@export var checkpoint_offset: Vector3 = Vector3(0.0, 0.2, 0.0)
@export var prompt_label: String = "Collect Intelligence Clue"

@onready var visual_pivot: Node3D = $VisualPivot
@onready var beacon_light: OmniLight3D = $BeaconLight

var collected: bool = false
var _time: float = 0.0


func _ready() -> void:
	add_to_group("mission_clues")
	body_entered.connect(_on_body_entered)
	body_exited.connect(_on_body_exited)


func _process(delta: float) -> void:
	if collected:
		return
	_time += delta
	visual_pivot.rotation.y += 1.4 * delta
	visual_pivot.position.y = 1.05 + sin(_time * 2.5) * 0.14
	beacon_light.light_energy = 2.0 + sin(_time * 3.5) * 0.6


func _on_body_entered(body: Node3D) -> void:
	if collected:
		return
	if body.is_in_group("player"):
		GameManager.set_interaction_prompt(true, prompt_label, self)


func _on_body_exited(body: Node3D) -> void:
	if body.is_in_group("player") and GameManager.active_interactable == self:
		GameManager.set_interaction_prompt(false, "", null)


func interact(_hero: Node) -> void:
	if collected:
		return
	collected = true
	visible = false
	monitoring = false
	if GameManager.active_interactable == self:
		GameManager.set_interaction_prompt(false, "", null)
	GameManager.collect_clue(clue_title, global_position + checkpoint_offset)


func mark_already_collected() -> void:
	collected = true
	visible = false
	monitoring = false
