extends Control

const PANEL_SIZE := Vector2(256, 268)
const DIRECTIONS := {"Left": Vector2(-1, 0), "Right": Vector2(1, 0),
    "Up": Vector2(0, 1), "Down": Vector2(0, -1)}

var start_action: Callable
var move_action: Callable
var reset_action: Callable
var available_action: Callable
var active_action: Callable
var buttons := {}
var heading := Label.new()
var hint := Label.new()
var expanded := true
var chinese := true
var pointer_id := -2
var held_action := ""
var held_time := 0.0
var panel_scale := 1.0
var board_pixel_scale := 1.0
var active := false


func _ready() -> void:
    name = "DeckInspector"
    mouse_filter = MOUSE_FILTER_IGNORE
    var background := StyleBoxFlat.new()
    background.bg_color = Color("182b2ae8")
    background.border_color = Color("b49b6d")
    background.set_border_width_all(1)
    background.set_corner_radius_all(12)
    add_theme_stylebox_override("panel", background)
    heading.position = Vector2(14, 10)
    heading.size = Vector2(170, 28)
    heading.add_theme_font_size_override("font_size", 21)
    heading.add_theme_color_override("font_color", Color("ffe5b1"))
    heading.mouse_filter = MOUSE_FILTER_IGNORE
    add_child(heading)
    hint.position = Vector2(14, 46)
    hint.size = Vector2(228, 26)
    hint.add_theme_font_size_override("font_size", 15)
    hint.add_theme_color_override("font_color", Color("c9c9b6"))
    hint.mouse_filter = MOUSE_FILTER_IGNORE
    add_child(hint)
    _button("Toggle", Rect2(188, 8, 56, 32), 16)
    _button("Up", Rect2(92, 80, 72, 52), 28)
    _button("Left", Rect2(16, 140, 72, 52), 28)
    _button("Reset", Rect2(92, 140, 72, 52), 18)
    _button("Right", Rect2(168, 140, 72, 52), 28)
    _button("Far", Rect2(16, 200, 72, 52), 28)
    _button("Down", Rect2(92, 200, 72, 52), 28)
    _button("Near", Rect2(168, 200, 72, 52), 28)
    set_language(chinese)
    layout_for(1.0)


func _draw() -> void:
    draw_style_box(get_theme_stylebox("panel"), Rect2(Vector2.ZERO, size))


func _button(id: String, rect: Rect2, font_size: int) -> void:
    var button := Button.new()
    button.name = id
    button.position = rect.position
    button.size = rect.size
    button.mouse_filter = MOUSE_FILTER_IGNORE
    button.focus_mode = Control.FOCUS_NONE
    button.toggle_mode = true
    button.add_theme_font_size_override("font_size", font_size)
    button.add_theme_color_override("font_color", Color("fff0d0"))
    button.add_theme_color_override("font_pressed_color", Color("1b2925"))
    button.add_theme_color_override("font_disabled_color", Color("7b8780"))
    for state in ["normal", "pressed", "disabled"]:
        var style := StyleBoxFlat.new()
        style.bg_color = Color("d3b476") if state == "pressed" else Color("30403be8")
        style.border_color = Color("d3b476") if state == "pressed" else Color("68705a")
        style.set_border_width_all(1)
        style.set_corner_radius_all(7)
        button.add_theme_stylebox_override(state, style)
    add_child(button)
    buttons[id] = button


func layout_for(board_scale: float) -> void:
    cancel_hold()
    board_pixel_scale = board_scale
    panel_scale = maxf(1.0, .85 / maxf(board_scale, .01))
    scale = Vector2.ONE * panel_scale
    size = PANEL_SIZE if expanded else Vector2(256, 48)
    position = Vector2(1600, 900) - (size + Vector2(18, 18)) * panel_scale
    queue_redraw()


func set_language(value: bool) -> void:
    chinese = value
    if buttons.is_empty():
        return
    heading.text = "场景观察" if chinese else "Scene view"
    hint.text = ("观察中 · 牌局暂停" if active else "长按方向调整视角") if chinese else ("Viewing · game paused" if active else "Hold arrows to orbit")
    buttons.Toggle.text = ("收起" if expanded else "展开") if chinese else ("Hide" if expanded else "Show")
    buttons.Reset.text = "复位" if chinese else "Reset"
    buttons.Up.text = "↑"
    buttons.Down.text = "↓"
    buttons.Left.text = "←"
    buttons.Right.text = "→"
    buttons.Near.text = "+"
    buttons.Far.text = "−"


func contains_point(global_point: Vector2) -> bool:
    return is_visible_in_tree() and Rect2(Vector2.ZERO, size).has_point(_local_point(global_point))


func _local_point(global_point: Vector2) -> Vector2:
    return get_global_transform_with_canvas().affine_inverse() * global_point


func _at(point: Vector2) -> String:
    for id in buttons:
        var button: Button = buttons[id]
        # The start callback checks current availability; the visual disabled
        # state may still reflect the frame before a camera tween finished.
        if button.visible and button.get_rect().has_point(point):
            return id
    return ""


func handle_input(event: InputEvent) -> bool:
    if not is_visible_in_tree():
        return false
    if event is InputEventMouseButton:
        if event.device == InputEvent.DEVICE_ID_EMULATION:
            return contains_point(event.position)
        if event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN] and contains_point(event.position):
            if expanded and event.pressed and start_action.is_valid() and start_action.call():
                move_action.call(Vector2.ZERO, .10 if event.button_index == MOUSE_BUTTON_WHEEL_UP else -.10)
            return true
        if event.button_index == MOUSE_BUTTON_LEFT:
            return _pointer(event.position, event.pressed, -1, false)
    elif event is InputEventScreenTouch:
        return _pointer(event.position, event.pressed, event.index, event.canceled)
    elif event is InputEventMouseMotion:
        return _motion(event.position, -1)
    elif event is InputEventScreenDrag:
        return _motion(event.position, event.index)
    return false


func _pointer(global_point: Vector2, pressed: bool, id: int, canceled: bool) -> bool:
    var inside := contains_point(global_point)
    var point := _local_point(global_point)
    if canceled:
        if id == pointer_id:
            cancel_hold()
            return true
        return inside
    if pressed:
        if pointer_id != -2:
            return true
        if not inside:
            return false
        var action := _at(point)
        if action.is_empty():
            return true
        if action not in ["Reset", "Toggle"] and (not start_action.is_valid() or not start_action.call()):
            return true
        pointer_id = id
        held_action = action
        held_time = 0.0
        buttons[action].set_pressed_no_signal(true)
        if action not in ["Reset", "Toggle"]:
            _move(action, .09)
        return true
    if id == pointer_id:
        var action := held_action
        var activate := not action.is_empty() and action == _at(point)
        cancel_hold()
        if activate and action == "Reset":
            reset_action.call()
        elif activate and action == "Toggle":
            expanded = not expanded
            if not expanded:
                reset_action.call()
            hint.visible = expanded
            for key in buttons:
                buttons[key].visible = expanded or key == "Toggle"
            layout_for(board_pixel_scale)
            set_language(chinese)
        return true
    return inside


func _motion(global_point: Vector2, id: int) -> bool:
    if id == pointer_id:
        if not held_action.is_empty() and _at(_local_point(global_point)) != held_action:
            # Keep ownership until release, but stop immediately on leaving the key.
            buttons[held_action].set_pressed_no_signal(false)
            held_action = ""
        return true
    return contains_point(global_point)


func cancel_hold() -> void:
    if not held_action.is_empty() and buttons.has(held_action):
        buttons[held_action].set_pressed_no_signal(false)
    pointer_id = -2
    held_action = ""
    held_time = 0.0


func _move(action: String, amount: float) -> void:
    if DIRECTIONS.has(action):
        move_action.call(DIRECTIONS[action] * amount, 0.0)
    elif action in ["Near", "Far"]:
        move_action.call(Vector2.ZERO, amount if action == "Near" else -amount)


func _process(delta: float) -> void:
    if not is_visible_in_tree():
        cancel_hold()
        return
    var now_active: bool = active_action.is_valid() and active_action.call()
    if now_active != active:
        active = now_active
        set_language(chinese)
    var available: bool = available_action.is_valid() and available_action.call()
    for id in buttons:
        if id not in ["Reset", "Toggle"]:
            buttons[id].disabled = not available
    if not available and held_action not in ["Reset", "Toggle"]:
        cancel_hold()
    if not held_action.is_empty():
        var previous := held_time
        held_time += delta
        var step := maxf(0, held_time - .28) - maxf(0, previous - .28)
        if step > 0:
            _move(held_action, minf(step, .05) * .85)
