extends Button

const GLASS = preload("res://character_preview/cinematic/roster_glass.gdshader")
const ORBIT_PARTICLES = preload("res://character_preview/cinematic/carmen_orbit_particles.gdshader")
const SLANT := tan(deg_to_rad(8.0))
# Each pair controls portrait scale and horizontal offset as a fraction of its width.
const PORTRAIT_FITS := {
	"Jack": Vector2(.85, -.015), "Carmen": Vector2(.87, -.080),
	"Lakan": Vector2(.92, -.015), "Li Yunlong": Vector2(.88, -.020),
	"Izefia": Vector2(.86, -.050), "Kage": Vector2(.88, -.080),
}

var photo: Texture2D
var caption: String
var localized_caption: String
var tint: Color
var active := false
var _surface: ColorRect
var _glass: ShaderMaterial
var _trail: MultiMeshInstance2D
var _trail_material: ShaderMaterial
var _selection := 0.0
var _velocity := 0.0
var _hover := 0.0
var _tilt := 0.0
var _tilt_velocity := 0.0
var _effect_time := 0.0


func setup(display_name: String, localized_name: String, portrait: Texture2D, color: Color, _font: Font) -> void:
	caption = display_name
	localized_caption = localized_name
	photo = portrait
	tint = color
	flat = true
	text = ""
	accessibility_name = "%s · %s" % [localized_name,display_name]
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	for state in ["normal", "hover", "pressed", "hover_pressed", "focus"]:
		add_theme_stylebox_override(state, StyleBoxEmpty.new())
	_glass = ShaderMaterial.new()
	_glass.shader = GLASS
	_glass.set_shader_parameter("portrait", photo)
	_glass.set_shader_parameter("tint", tint)
	_glass.set_shader_parameter("slant", SLANT)
	_glass.set_shader_parameter("portrait_fit", PORTRAIT_FITS.get(caption,Vector2(.88,.035)))
	_surface = ColorRect.new()
	_surface.name = "GlassPortrait"
	_surface.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_surface.material = _glass
	add_child(_surface)
	_build_orbit_trail()
	resized.connect(_update_visual)
	mouse_entered.connect(_wake)
	mouse_exited.connect(_wake)
	focus_entered.connect(_wake)
	focus_exited.connect(_wake)
	visibility_changed.connect(_visibility)
	set_process(false)


func _build_orbit_trail() -> void:
	var quads := MultiMesh.new()
	quads.transform_format = MultiMesh.TRANSFORM_2D
	quads.mesh = QuadMesh.new()
	quads.instance_count = 24
	for i in quads.instance_count:
		quads.set_instance_transform_2d(i, Transform2D.IDENTITY)
	_trail_material = ShaderMaterial.new()
	_trail_material.shader = ORBIT_PARTICLES
	_trail_material.set_shader_parameter("slant", SLANT)
	_trail_material.set_shader_parameter("pool_size", float(quads.instance_count))
	_trail = MultiMeshInstance2D.new()
	_trail.name = "OrbitTrail"
	_trail.multimesh = quads
	_trail.material = _trail_material
	_trail.hide()
	_surface.add_child(_trail)


func set_selected(value: bool, animate := true, direction := 0) -> void:
	var changed := active != value
	active = value
	z_index = 2 if active else 0
	if changed and active:
		_effect_time = 0.0
	if not animate:
		_selection = 1.0 if active else 0.0
		_velocity = 0.0
		_tilt = 0.0
		_tilt_velocity = 0.0
	elif changed and active:
		# Retain spring velocity on reversal instead of stacking tweens.
		_tilt_velocity = float(direction) * 25.0
	_update_visual()
	_wake()


func _wake() -> void:
	set_process(is_visible_in_tree())


func _visibility() -> void:
	if is_visible_in_tree():
		_wake()
	else:
		set_process(false)
		_selection = 1.0 if active else 0.0
		_velocity = 0.0
		_hover = 0.0
		_tilt = 0.0
		_tilt_velocity = 0.0
		_update_visual()


# Exact damped-spring integration is stable at both low and high frame rates.
func _spring(value: float, velocity: float, target: float, delta: float) -> Vector2:
	const OMEGA := 20.0
	const DAMPING := 0.58
	var frequency := OMEGA * sqrt(1.0 - DAMPING * DAMPING)
	var offset := value - target
	var b := (velocity + DAMPING * OMEGA * offset) / frequency
	var decay := exp(-DAMPING * OMEGA * delta)
	var wave_cos := cos(frequency * delta)
	var wave_sin := sin(frequency * delta)
	return Vector2(target + decay * (offset * wave_cos + b * wave_sin),
		decay * (velocity * wave_cos - (DAMPING * OMEGA * b + frequency * offset) * wave_sin))


func _process(delta: float) -> void:
	_effect_time += delta
	var goal := 1.0 if active else 0.0
	var hover_goal := 1.0 if is_hovered() or has_focus() else 0.0
	var spring := _spring(_selection, _velocity, goal, delta)
	_selection = spring.x
	_velocity = spring.y
	spring = _spring(_tilt, _tilt_velocity, 0.0, delta)
	_tilt = spring.x
	_tilt_velocity = spring.y
	_hover = lerpf(_hover, hover_goal, 1.0-exp(-18.0*delta))
	if absf(_selection-goal) < .001 and absf(_velocity) < .015 and absf(_tilt) < .005 and absf(_tilt_velocity) < .03 and absf(_hover-hover_goal) < .002:
		_selection = goal
		_velocity = 0.0
		_tilt = 0.0
		_tilt_velocity = 0.0
		_hover = hover_goal
		# Only the selected card keeps its fine edge light and sparks moving.
		set_process(active)
	_update_visual()


func _update_visual() -> void:
	if not is_instance_valid(_surface):
		return
	var u := size.y / 112.0
	var padding := 22.0*u
	_surface.size = size + Vector2.ONE*padding*2.0
	_surface.pivot_offset = _surface.size * .5
	_surface.scale = Vector2.ONE * (1.0 + .105*_selection + .018*_hover*(1.0-_selection))
	_surface.position = -Vector2.ONE*padding + Vector2(0,-(8.0*_selection + 2.0*_hover*(1.0-_selection))*u)
	_surface.rotation = deg_to_rad(_tilt)
	_glass.set_shader_parameter("extent",size)
	_glass.set_shader_parameter("unit",u)
	_glass.set_shader_parameter("padding",padding)
	_glass.set_shader_parameter("selected",clampf(_selection,0.0,1.0))
	_glass.set_shader_parameter("hovered",_hover)
	_glass.set_shader_parameter("spring_motion",_selection)
	_glass.set_shader_parameter("effect_time",_effect_time)
	var center := _surface.size * .5
	if _trail.position != center:
		_trail.position = center
		_trail.multimesh.custom_aabb = AABB(Vector3(-center.x, -center.y, -1.0), Vector3(_surface.size.x, _surface.size.y, 2.0))
		_trail_material.set_shader_parameter("extent", size)
		_trail_material.set_shader_parameter("unit", u)
	_trail.visible = _selection > .001
	if _trail.visible:
		_trail_material.set_shader_parameter("selected", clampf(_selection, 0.0, 1.0))
		_trail_material.set_shader_parameter("effect_time", _effect_time)


func _has_point(point: Vector2) -> bool:
	if not is_instance_valid(_surface):
		return Rect2(Vector2.ZERO,size).has_point(point)
	# The tighter row overlaps empty slot corners. Only the visible slanted card
	# should catch a tap, including its spring lift but excluding the outer glow.
	var p := _surface.get_transform().affine_inverse()*point - _surface.size*.5
	var u := size.y/112.0
	var half_height := size.y*.5-8*u
	var half_width := size.x*.5-u-SLANT*half_height
	return absf(p.y) <= half_height and absf(p.x+SLANT*p.y) <= half_width
