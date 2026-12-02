extends Button
## The three-dice illustration is the roll input target.

const ART = preload("res://demo/tropical_harbor_3d/assets/voyage_dice/roll_trigger.png")
const STATE = preload("res://demo/tropical_harbor_3d/fleet/fleet_state.gd")
const ICON_SIZE := Vector2(190, 154)

var cargos: Array[String] = []
var rolls := -1
var casting := false
var hit_mask := BitMap.new()


func _ready() -> void:
    flat = true
    mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
    texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
    var empty := StyleBoxEmpty.new()
    for state in ["normal", "hover", "pressed", "hover_pressed", "disabled", "focus"]:
        add_theme_stylebox_override(state, empty)
    hit_mask.create_from_image_alpha(ART.get_image(), .2)


func sync(ships: Array[Dictionary], used: int, throwing: bool) -> void:
    if rolls == used and casting == throwing and cargos.size() == 3:
        if cargos[0] == ships[0].cargo_id and cargos[1] == ships[1].cargo_id and cargos[2] == ships[2].cargo_id:
            return
    rolls = used
    casting = throwing
    cargos.clear()
    var names := PackedStringArray()
    for ship in ships:
        cargos.append(ship.cargo_id)
        names.append(STATE.CARGO[ship.cargo_id].label)
    accessibility_name = "掷骰 · %s · 已投 %d/3" % ["、".join(names), rolls]
    queue_redraw()


func _image_rect() -> Rect2:
    var available := (size - Vector2(8, 8)).max(Vector2.ONE)
    var factor := minf(available.x / ART.get_width(), available.y / ART.get_height())
    var drawn := ART.get_size() * factor
    return Rect2((size - drawn) * .5, drawn)


func _has_point(point: Vector2) -> bool:
    var box := _image_rect()
    if not box.has_point(point):
        return false
    var pixel := Vector2i((point - box.position) / box.size * Vector2(hit_mask.get_size()))
    return hit_mask.get_bitv(pixel)


func _draw() -> void:
    var mode := get_draw_mode()
    var pressed_now := mode in [BaseButton.DRAW_PRESSED, BaseButton.DRAW_HOVER_PRESSED]
    var scale_ := .94 if pressed_now else 1.0
    var tint := Color.WHITE
    if disabled:
        tint.a = .58
    elif mode == BaseButton.DRAW_HOVER or has_focus():
        tint = Color(1.08, 1.08, 1.08)
    var box := _image_rect()
    box.position -= size * .5
    draw_set_transform(size * .5, 0, Vector2.ONE * scale_)
    draw_texture_rect(ART, box, false, tint)
    draw_set_transform(Vector2.ZERO)
