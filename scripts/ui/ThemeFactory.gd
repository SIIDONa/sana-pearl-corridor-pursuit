extends Node

static func create_gold_dark_theme() -> Theme:
	var theme := Theme.new()

	var panel_sb := StyleBoxFlat.new()
	panel_sb.bg_color = Color(0.055, 0.078, 0.13, 0.90)
	panel_sb.border_color = Color(0.89, 0.70, 0.29, 0.92)
	panel_sb.set_border_width_all(2)
	panel_sb.set_corner_radius_all(10)
	panel_sb.set_content_margin_all(12)
	theme.set_stylebox("panel", "PanelContainer", panel_sb)

	var btn_norm := StyleBoxFlat.new()
	btn_norm.bg_color = Color(0.09, 0.13, 0.21, 0.95)
	btn_norm.border_color = Color(0.89, 0.70, 0.29, 0.85)
	btn_norm.set_border_width_all(2)
	btn_norm.set_corner_radius_all(8)
	btn_norm.set_content_margin_all(10)
	theme.set_stylebox("normal", "Button", btn_norm)

	var btn_hover := btn_norm.duplicate()
	btn_hover.bg_color = Color(0.16, 0.21, 0.32, 0.98)
	btn_hover.border_color = Color(1.0, 0.84, 0.42, 1.0)
	theme.set_stylebox("hover", "Button", btn_hover)

	var btn_pressed := btn_norm.duplicate()
	btn_pressed.bg_color = Color(0.85, 0.65, 0.24, 0.95)
	btn_pressed.border_color = Color(1.0, 0.92, 0.65, 1.0)
	theme.set_stylebox("pressed", "Button", btn_pressed)

	var btn_disabled := btn_norm.duplicate()
	btn_disabled.bg_color = Color(0.07, 0.09, 0.13, 0.65)
	btn_disabled.border_color = Color(0.42, 0.36, 0.22, 0.45)
	theme.set_stylebox("disabled", "Button", btn_disabled)

	theme.set_color("font_color", "Button", Color(0.96, 0.93, 0.84))
	theme.set_color("font_hover_color", "Button", Color(1.0, 0.90, 0.56))
	theme.set_color("font_pressed_color", "Button", Color(0.07, 0.09, 0.14))
	theme.set_color("font_disabled_color", "Button", Color(0.50, 0.52, 0.58))
	theme.set_color("font_color", "Label", Color(0.95, 0.95, 0.97))

	var pb_bg := StyleBoxFlat.new()
	pb_bg.bg_color = Color(0.08, 0.10, 0.16, 0.95)
	pb_bg.border_color = Color(0.75, 0.58, 0.24, 0.7)
	pb_bg.set_border_width_all(1)
	pb_bg.set_corner_radius_all(5)
	theme.set_stylebox("background", "ProgressBar", pb_bg)

	var pb_fill := StyleBoxFlat.new()
	pb_fill.bg_color = Color(0.90, 0.71, 0.26, 0.96)
	pb_fill.set_corner_radius_all(4)
	theme.set_stylebox("fill", "ProgressBar", pb_fill)

	return theme
