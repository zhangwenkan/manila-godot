extends Control

# The harbor only needs the small portraits, independently of the selection films.
const PORTRAITS := {
    "Jack": preload("res://character_preview/cinematic/media/jack.webp"),
    "Carmen": preload("res://character_preview/cinematic/media/carmen.webp"),
    "Lakan Bautista": preload("res://character_preview/cinematic/media/lakan.webp"),
    "Li Yunlong": preload("res://character_preview/cinematic/media/li.webp"),
    "Izefia": preload("res://character_preview/cinematic/media/izefia.webp"),
    "Kage": preload("res://character_preview/cinematic/media/kage.webp"),
}
const BACKDROPS := {
    "Jack": Color("edb782"), "Carmen": Color("e8b7bc"),
    "Lakan Bautista": Color("e8ce9c"), "Li Yunlong": Color("adbdc8"),
    "Izefia": Color("b2d7bf"), "Kage": Color("9aa5ac"),
}
const CREAM := Color("fff1cc")
const INK := Color("403329")
const GOLD := Color("efb64b")
const PORTRAIT_RECT := Rect2(7, 0, 65, 67)
const PILL_RECT := Rect2(0, 56, 79, 28)
const PITCH := 97.0

var _players: Array[Dictionary] = []
var _active_id := -1
var _emphasis := PackedFloat32Array()
var _frames := {}
var _face_uvs := PackedVector2Array()
var _face_points := PackedVector2Array()
var _pill: StyleBoxFlat
var _lettering := FontVariation.new()


func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    mouse_filter = Control.MOUSE_FILTER_IGNORE
    texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
    _lettering.base_font = ThemeDB.fallback_font
    _lettering.variation_embolden = 0.8
    for character in BACKDROPS:
        _frames[character] = _frame(BACKDROPS[character], CREAM, 15, 3)
    _pill = _frame(CREAM, Color("fff8e1"), 14, 1)
    # Clip the original transparent portraits to the inside of the rounded frame.
    var inner := PORTRAIT_RECT.grow(-3)
    var radius := 12.0
    var centers := PackedVector2Array([
        Vector2(inner.end.x - radius, inner.position.y + radius),
        inner.end - Vector2.ONE * radius,
        Vector2(inner.position.x + radius, inner.end.y - radius),
        inner.position + Vector2.ONE * radius,
    ])
    for corner in centers.size():
        for j in 9:
            var angle := (corner - 1 + j / 8.0) * PI * 0.5
            var point := centers[corner] + Vector2.from_angle(angle) * radius
            _face_points.append(point)
            # Use a square crop, with a little air above the hat or hair.
            _face_uvs.append((point - inner.position - Vector2(0, 1)) / inner.size.y)
    resized.connect(queue_redraw)
    set_process(false)


func _frame(fill: Color, rim: Color, radius: int, border: int) -> StyleBoxFlat:
    var style := StyleBoxFlat.new()
    style.bg_color = fill
    style.border_color = rim
    style.set_border_width_all(border)
    style.set_corner_radius_all(radius)
    style.corner_detail = 12
    style.shadow_color = Color("283a3b", 0.32)
    style.shadow_size = 2
    style.shadow_offset = Vector2(0, 2)
    return style


func set_players(players: Array[Dictionary], active_player_id: int) -> void:
    if players == _players and active_player_id == _active_id:
        return
    var resized_roster := players.size() != _players.size()
    _players = players.duplicate(true)
    _active_id = active_player_id
    if resized_roster:
        _emphasis.resize(players.size())
    var descriptions := PackedStringArray()
    for i in players.size():
        var player := players[i]
        var active: bool = player.player_id == _active_id
        if resized_roster:
            _emphasis[i] = float(active)
        descriptions.append("%s, %d pesos%s" % [player.character_id, player.cash,
                ", current turn" if active else ""])
    accessibility_name = "Turn order. " + ". ".join(descriptions)
    set_process(not resized_roster)
    queue_redraw()


func _process(delta: float) -> void:
    var transitioning := false
    for i in _players.size():
        var target := float(_players[i].player_id == _active_id)
        _emphasis[i] = move_toward(_emphasis[i], target, delta * 5.8)
        transitioning = transitioning or _emphasis[i] != target
    queue_redraw()
    set_process(transitioning)


func _draw() -> void:
    if _players.is_empty() or _frames.is_empty():
        return
    var stack_height := PILL_RECT.end.y + PITCH * (_players.size() - 1)
    var unit := minf(clampf(size.y / 900.0, 0.62, 1.35), size.y * 0.74 / stack_height)
    var margin := clampf(size.x * 0.013, 11.0, 26.0)
    var top := (size.y - stack_height * unit) * 0.5
    for i in _players.size():
        var amount := smoothstep(0.0, 1.0, _emphasis[i])
        var scale_factor := unit * (1.0 + 0.07 * amount)
        var origin := Vector2(margin + 8.0 * amount * unit,
                top + PITCH * i * unit - 0.5 * PILL_RECT.end.y * (scale_factor - unit))
        draw_set_transform(origin, 0.0, Vector2.ONE * scale_factor)
        _draw_player(_players[i], amount)
    draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)


func _draw_player(player: Dictionary, amount: float) -> void:
    var character: String = player.character_id
    var frame: StyleBoxFlat = _frames.get(character, _frames["Jack"])
    if player.player_id == _active_id:
        var pointer := PackedVector2Array([Vector2(-9, 23), Vector2(1, 31), Vector2(-9, 39)])
        draw_colored_polygon(pointer, GOLD)
        draw_polyline(PackedVector2Array([pointer[0], pointer[1], pointer[2]]),
                CREAM, 1.5, true)
    frame.border_color = CREAM.lerp(GOLD, amount)
    draw_style_box(frame, PORTRAIT_RECT)
    if PORTRAITS.has(character):
        draw_polygon(_face_points, PackedColorArray([Color.WHITE]), _face_uvs, PORTRAITS[character])
    draw_style_box(_pill, PILL_RECT)
    var caption := "%dg" % player.cash
    var font_size := 18
    var width := _lettering.get_string_size(caption, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
    if width > PILL_RECT.size.x - 22.0:
        font_size = maxi(1, floori(font_size * (PILL_RECT.size.x - 22.0) / width))
        width = _lettering.get_string_size(caption, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
    var coin := Vector2((PILL_RECT.size.x - width - 20.0) * 0.5 + 7.5, PILL_RECT.get_center().y)
    draw_circle(coin, 8, Color("bd832b"), true, -1, true)
    draw_circle(coin + Vector2(0, -0.6), 6.8, Color("ffce54"), true, -1, true)
    draw_arc(coin, 5.0, 0, TAU, 24, Color("dd982d"), 0.9, true)
    draw_colored_polygon(PackedVector2Array([coin + Vector2(0,-2.5), coin + Vector2(2,0),
            coin + Vector2(0,2.5), coin + Vector2(-2,0)]), Color("b77c27"))
    var baseline := coin.y + (_lettering.get_ascent(font_size) - _lettering.get_descent(font_size)) * 0.5
    draw_string(_lettering, Vector2(coin.x + 12.5, baseline), caption,
            HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, INK)
