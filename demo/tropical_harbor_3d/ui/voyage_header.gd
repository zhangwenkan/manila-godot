extends Control

signal toolbar_position_changed(top: float)

const PAPER := Color("fff2d5")
const INK := Color("37382b")
const CARGO_TOKEN = preload("res://demo/tropical_harbor_3d/ui/voyage_reward.gd")
const QUOTE_SIZE := Vector2(85, 44)
const QUOTE_GAP := 8.0

var round_rect := Rect2()
var stock_rect := Rect2()
var _round_text := "Round 1"
var _prices: Dictionary = {}
var _scale := 1.0
var _quote_scale := 1.0
var _type := FontVariation.new()
var _round_plate := StyleBoxFlat.new()
var _stock_plate := StyleBoxFlat.new()


func _ready() -> void:
    mouse_filter = Control.MOUSE_FILTER_IGNORE
    texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    _type.base_font = ThemeDB.fallback_font
    _type.variation_embolden = 0.75
    _round_plate = _plate(20)
    _stock_plate = _plate(22)
    resized.connect(_layout)
    _layout()


func _plate(radius: int) -> StyleBoxFlat:
    var plate := StyleBoxFlat.new()
    plate.bg_color = PAPER
    plate.set_corner_radius_all(radius)
    plate.corner_detail = 12
    plate.set_border_width_all(1)
    plate.border_color = Color("fff9e8")
    plate.shadow_color = Color("283934", 0.27)
    plate.shadow_size = 3
    plate.shadow_offset = Vector2(0, 2)
    return plate


func set_status(voyage_number: int, market_prices: Dictionary) -> void:
    var round_title := "Round %d" % voyage_number
    if _round_text == round_title and _prices == market_prices:
        return
    _round_text = round_title
    _prices = market_prices.duplicate()
    var quotes := PackedStringArray()
    for cargo in CARGO_TOKEN.CARGO_COLUMN:
        quotes.append("%s %d" % [str(cargo).capitalize(), _prices[cargo]])
    accessibility_name = "%s. Market prices in pesos. %s." % [_round_text, ", ".join(quotes)]
    if is_node_ready():
        _layout()


func toolbar_top() -> float:
    return ceilf(maxf(round_rect.end.y, stock_rect.end.y) + 14.0 * _scale)


func _layout() -> void:
    _scale = clampf(size.y / 900.0, 0.78, 1.25)
    var margin := clampf(size.x * 0.015, 10.0, 28.0)
    var title_width := maxf(200.0, _type.get_string_size(_round_text, HORIZONTAL_ALIGNMENT_LEFT, -1, 31).x + 54.0)
    var round_size := Vector2(title_width, 58) * _scale
    round_rect = Rect2(Vector2((size.x - round_size.x) * 0.5, 14.0 * _scale), round_size)
    var count := CARGO_TOKEN.CARGO_COLUMN.size()
    var stock_width := count * QUOTE_SIZE.x + (count - 1) * QUOTE_GAP
    _quote_scale = minf(_scale, maxf(1.0, size.x - 2.0 * margin) / stock_width)
    var stock_size := Vector2(stock_width, QUOTE_SIZE.y) * _quote_scale
    var stock_y := 17.0 * _scale
    if margin + stock_size.x + 10.0 > round_rect.position.x:
        stock_y = round_rect.end.y + 8.0 * _scale
    stock_rect = Rect2(Vector2(margin, stock_y), stock_size)
    toolbar_position_changed.emit(toolbar_top())
    queue_redraw()


func _draw() -> void:
    draw_set_transform(round_rect.position, 0, Vector2.ONE * _scale)
    var round_size := round_rect.size / _scale
    draw_style_box(_round_plate, Rect2(Vector2.ZERO, round_size))
    draw_string(_type, Vector2(0, _baseline(round_size.y, 31)), _round_text,
            HORIZONTAL_ALIGNMENT_CENTER, round_size.x, 31, INK)

    draw_set_transform(stock_rect.position, 0, Vector2.ONE * _quote_scale)
    for cargo in CARGO_TOKEN.CARGO_COLUMN:
        var column: int = CARGO_TOKEN.CARGO_COLUMN[cargo]
        var x := column * (QUOTE_SIZE.x + QUOTE_GAP)
        draw_style_box(_stock_plate, Rect2(Vector2(x, 0), QUOTE_SIZE))
        draw_texture_rect_region(CARGO_TOKEN.ATLAS, Rect2(x + 3, 1, 42, 42),
                CARGO_TOKEN.token_region(column))
        draw_string(_type, Vector2(x + 43, _baseline(QUOTE_SIZE.y, 21)),
                "%dg" % _prices.get(cargo, 0), HORIZONTAL_ALIGNMENT_CENTER, 36, 21, INK)
    draw_set_transform(Vector2.ZERO, 0, Vector2.ONE)


func _baseline(height: float, font_size: int) -> float:
    return (height + _type.get_ascent(font_size) - _type.get_descent(font_size)) * 0.5
