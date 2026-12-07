extends ColorRect

signal close_requested

const STATE = preload("res://demo/tropical_harbor_3d/fleet/fleet_state.gd")
const BOARD = preload("res://demo/tropical_harbor_3d/assets/cargo_market/board.webp")
const BACK_ART = preload("res://demo/tropical_harbor_3d/assets/cargo_market/back.png")
const BOARD_SIZE := Vector2(2048, 1152)
const MARKER_SIZE := Vector2(128, 144)
const MARKER_CENTER := Vector2(64, 80)
const TICK_X := [614.0, 872.0, 1098.0, 1414.0, 1702.0]
const CARGO_ROWS := {
    "nutmeg": {"y": 454.0, "art": preload("res://demo/tropical_harbor_3d/assets/cargo_market/marker_nutmeg.png")},
    "ginseng": {"y": 612.0, "art": preload("res://demo/tropical_harbor_3d/assets/cargo_market/marker_ginseng.png")},
    "silk": {"y": 771.0, "art": preload("res://demo/tropical_harbor_3d/assets/cargo_market/marker_silk.png")},
    "jade": {"y": 930.0, "art": preload("res://demo/tropical_harbor_3d/assets/cargo_market/marker_jade.png")},
}

var back_button: Button
var price_markers: Dictionary[String, TextureRect] = {}
var _board: Control
var _prices: Dictionary = {}


func _ready() -> void:
    color = Color("27271f")
    mouse_filter = Control.MOUSE_FILTER_STOP
    mouse_force_pass_scroll_events = false
    accessibility_name = "货物价值"
    texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    _board = Control.new()
    _board.name = "Board"
    _board.size = BOARD_SIZE
    _board.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(_board)

    var art := TextureRect.new()
    art.texture = BOARD
    art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    art.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _board.add_child(art)
    art.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    for cargo_id: String in CARGO_ROWS:
        var marker := TextureRect.new()
        marker.name = "Marker" + cargo_id.capitalize()
        marker.texture = CARGO_ROWS[cargo_id].art
        marker.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
        marker.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
        marker.size = MARKER_SIZE
        marker.mouse_filter = Control.MOUSE_FILTER_IGNORE
        _board.add_child(marker)
        price_markers[cargo_id] = marker

    _build_back_button()
    resized.connect(_layout_board)
    _layout_board()


func set_prices(prices: Dictionary) -> void:
    if _prices == prices:
        return
    _prices = prices.duplicate()
    for cargo_id: String in CARGO_ROWS:
        var price := int(prices[cargo_id])
        var step := STATE.MARKET_STEPS.find(price)
        var marker := price_markers[cargo_id]
        marker.visible = step >= 0
        if step >= 0:
            marker.position = Vector2(TICK_X[step], CARGO_ROWS[cargo_id].y) - MARKER_CENTER
            marker.accessibility_name = "%s，每股 %d" % [STATE.CARGO[cargo_id].label, price]


func _layout_board() -> void:
    var fit := minf(size.x / BOARD_SIZE.x, size.y / BOARD_SIZE.y)
    _board.scale = Vector2.ONE * fit
    _board.position = (size - BOARD_SIZE * fit) * 0.5


func _build_back_button() -> void:
    back_button = Button.new()
    back_button.name = "Back"
    back_button.size = Vector2(155, 96)
    back_button.icon = BACK_ART
    back_button.expand_icon = true
    back_button.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
    back_button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
    back_button.accessibility_name = "返回港口"
    var margins := StyleBoxEmpty.new()
    margins.content_margin_left = 18.0
    margins.content_margin_right = 17.0
    margins.content_margin_top = 11.0
    margins.content_margin_bottom = 11.0
    for state in [&"normal", &"hover", &"pressed", &"hover_pressed"]:
        back_button.add_theme_stylebox_override(state, margins)
    back_button.add_theme_color_override(&"icon_hover_color", Color(1.08, 1.08, 1.08))
    back_button.add_theme_color_override(&"icon_pressed_color", Color(0.86, 0.86, 0.86))
    back_button.add_theme_color_override(&"icon_hover_pressed_color", Color(0.86, 0.86, 0.86))
    back_button.pressed.connect(func(): close_requested.emit())
    _board.add_child(back_button)


func _unhandled_input(event: InputEvent) -> void:
    if not is_visible_in_tree():
        return
    get_viewport().set_input_as_handled()
    if event.is_action_pressed(&"ui_cancel"):
        close_requested.emit()
    elif event.is_action_pressed(&"ui_focus_next") or event.is_action_pressed(&"ui_focus_prev"):
        back_button.grab_focus()
