@tool
extends SceneTree

func _init() -> void:
	var tf := load("res://scripts/ui/ThemeFactory.gd")
	var theme: Theme = tf.create_gold_dark_theme()
	ResourceSaver.save(theme, "res://assets/ui/sana_theme.tres")
	print("Saved res://assets/ui/sana_theme.tres")
	quit()
