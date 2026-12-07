extends CanvasLayer

const STATE = preload("res://demo/tropical_harbor_3d/fleet/fleet_state.gd")
const ELECTION_TABLE = preload("res://demo/tropical_harbor_3d/ui/auction_table.gd")
const ROLL_PANEL = preload("res://demo/tropical_harbor_3d/ui/voyage_roll_button.gd")
const SHIP_STEPS = preload("res://demo/tropical_harbor_3d/ui/voyage_steps.gd")
const PLAYER_RAIL = preload("res://demo/tropical_harbor_3d/ui/player_status_rail.gd")
const VOYAGE_HEADER = preload("res://demo/tropical_harbor_3d/ui/voyage_header.gd")
const CARGO_MARKET = preload("res://demo/tropical_harbor_3d/ui/cargo_market.gd")
const GAME_SHORTCUTS := [
    {
        "name": "Settings",
        "label": "设置",
        "icon": preload("res://ui/icons/game_shortcuts/settings.png"),
    },
    {
        "name": "Map",
        "label": "地图",
        "icon": preload("res://ui/icons/game_shortcuts/map.png"),
    },
    {
        "name": "CargoValue",
        "label": "货物价值",
        "icon": preload("res://ui/icons/game_shortcuts/cargo_value.png"),
    },
]
var harbor: Node3D
var root: Control
var header: VOYAGE_HEADER
var game_shortcuts: HBoxContainer
var cargo_market: CARGO_MARKET
var ship_buttons: Array[Button] = []
var ship_progress: Array[ProgressBar] = []
var ship_captions: Array[Label] = []
var slot_buttons: Array[Button] = []
var overview: Button
var roll_button: ROLL_PANEL
var actions: HBoxContainer
var restart: Button
var detail: PanelContainer
var title: Label
var status: Label
var confirm: Button
var player_rail: PLAYER_RAIL
var selected_slot := -1
var message_until := 0
var message := ""
var info := false
var inspect_button: Button
var observation_hint: Label
var character_button: Button
var character_screen: Control
var selection_paused_before := false
var ship_steps: SHIP_STEPS


func build(owner_: Node3D) -> void:
    harbor = owner_
    root = Control.new()
    root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    root.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(root)
    ship_steps = SHIP_STEPS.new()
    ship_steps.harbor = harbor
    root.add_child(ship_steps)
    header = VOYAGE_HEADER.new()
    header.name = "VoyageHeader"
    root.add_child(header)
    _build_game_shortcuts()
    var top := HBoxContainer.new()
    top.name = "TestToolbar"
    top.position = Vector2(24, header.toolbar_top())
    header.toolbar_position_changed.connect(func(y: float): top.position.y = y)
    top.add_theme_constant_override("separation", 8)
    root.add_child(top)
    overview = _button("航行画面" if harbor.camera.local_harbor else "总览", harbor.overview)
    overview.tooltip_text = "返回当前航段 · V" if harbor.camera.local_harbor else "返回三船总览 · V"
    top.add_child(overview)
    var piers := _button("沿岸" if harbor.camera.local_harbor else "栈桥", harbor.view_piers)
    piers.tooltip_text = "查看沿岸区域 · P" if harbor.camera.local_harbor else "查看栈桥 · P"
    top.add_child(piers)
    var landing := _button("到港码头", harbor.view_landing)
    landing.tooltip_text = "查看三船到港码头 · H"
    top.add_child(landing)
    inspect_button = _button("近船观察", harbor.toggle_inspection)
    inspect_button.tooltip_text = "观察当前船与附近环境 · C" if harbor.camera.local_harbor else "低角度观察当前船只 · C"
    top.add_child(inspect_button)
    for i in 3:
        var button := _button("", harbor.select_ship.bind(i))
        if harbor.camera.local_harbor:
            var column := VBoxContainer.new()
            column.custom_minimum_size.x = 155
            column.add_theme_constant_override("separation", 3)
            top.add_child(column)
            column.add_child(button)
            button.add_theme_color_override("font_disabled_color", Color("fff2d6"))
            button.add_theme_stylebox_override("disabled", button.get_theme_stylebox("normal").duplicate())
            var bar := ProgressBar.new()
            bar.max_value = 14
            bar.step = 0
            bar.show_percentage = false
            bar.custom_minimum_size.y = 7
            bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
            var background := StyleBoxFlat.new()
            background.bg_color = Color("153b40", .95)
            background.set_corner_radius_all(3)
            bar.add_theme_stylebox_override("background", background)
            var fill := StyleBoxFlat.new()
            fill.bg_color = STATE.CARGO[harbor.state.ships[i].cargo_id].color
            fill.set_corner_radius_all(3)
            bar.add_theme_stylebox_override("fill", fill)
            column.add_child(bar)
            ship_progress.append(bar)
            var caption := Label.new()
            caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
            caption.add_theme_font_size_override("font_size", 14)
            caption.add_theme_color_override("font_color", Color("fff2d6"))
            caption.add_theme_color_override("font_shadow_color", Color("193d3e"))
            caption.add_theme_constant_override("shadow_offset_y", 2)
            caption.mouse_filter = Control.MOUSE_FILTER_IGNORE
            column.add_child(caption)
            ship_captions.append(caption)
        else:
            top.add_child(button)
        ship_buttons.append(button)
    if harbor.camera.local_harbor:
        var labels := _button("区域标识", func(): harbor.blockout.set_labels(not harbor.blockout.labels_visible))
        labels.tooltip_text = "显示或隐藏占位区域名称 · L"
        top.add_child(labels)
        var yards := _button("修船厂", harbor.view_shipyard)
        yards.tooltip_text = "查看修船厂 · J；V 返回航行"
        top.add_child(yards)
    var help := _button("?", _help)
    help.tooltip_text = "本阶段范围与操作"
    top.add_child(help)
    character_button = _button("Select Character", _open_character_select)
    character_button.name = "OpenCharacterSelect"
    top.add_child(character_button)
    if get_tree().has_meta("cinematic_start_character"):
        harbor.state.assign_character(0, str(get_tree().get_meta("cinematic_start_character")))
        get_tree().remove_meta("cinematic_start_character")
    for control in top.get_children():
        if control is Button:
            control.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
            control.add_theme_stylebox_override("disabled", control.get_theme_stylebox("normal"))
    actions = HBoxContainer.new()
    actions.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
    actions.alignment = BoxContainer.ALIGNMENT_END
    actions.mouse_filter = Control.MOUSE_FILTER_IGNORE
    actions.add_theme_constant_override("separation", 8)
    root.add_child(actions)
    roll_button = ROLL_PANEL.new()
    roll_button.name = "VoyageRollButton"
    root.add_child(roll_button)
    roll_button.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
    roll_button.pressed.connect(harbor.roll_dice)
    restart = _button("新航程", harbor.new_voyage)
    actions.add_child(restart)
    player_rail = PLAYER_RAIL.new()
    player_rail.name = "PlayerStatusRail"
    root.add_child(player_rail)
    observation_hint = Label.new()
    observation_hint.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
    observation_hint.position = Vector2(-260, -54)
    observation_hint.text = "1 / 2 / 3 看船 · V 当前航段 · L 区域名称" if harbor.camera.local_harbor else "右键拖动环绕 · 滚轮缩放 · 1 / 2 / 3 换船 · V 返回全港"
    observation_hint.add_theme_font_size_override("font_size", 16)
    observation_hint.add_theme_color_override("font_shadow_color", Color("193d3e"))
    observation_hint.add_theme_constant_override("shadow_offset_y", 2)
    observation_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
    root.add_child(observation_hint)
    detail = PanelContainer.new()
    detail.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT if harbor.camera.local_harbor else Control.PRESET_CENTER_BOTTOM)
    detail.offset_left = -535 if harbor.camera.local_harbor else -255
    detail.offset_right = -25 if harbor.camera.local_harbor else 255
    detail.offset_top = -215
    detail.offset_bottom = -75
    var style := StyleBoxFlat.new()
    style.bg_color = Color("183e42", 0.96)
    style.set_corner_radius_all(10)
    style.content_margin_left = 16
    style.content_margin_right = 16
    style.content_margin_top = 10
    style.content_margin_bottom = 10
    detail.add_theme_stylebox_override("panel", style)
    root.add_child(detail)
    var column := VBoxContainer.new()
    column.add_theme_constant_override("separation", 6)
    detail.add_child(column)
    title = Label.new()
    title.add_theme_font_size_override("font_size", 20)
    column.add_child(title)
    var slots := HBoxContainer.new()
    slots.add_theme_constant_override("separation", 6)
    column.add_child(slots)
    for i in 4:
        var button := _button("", select_slot.bind(i))
        slots.add_child(button)
        slot_buttons.append(button)
    var bottom := HBoxContainer.new()
    column.add_child(bottom)
    status = Label.new()
    status.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    status.add_theme_font_size_override("font_size", 14)
    bottom.add_child(status)
    confirm = _button("派遣", _place)
    bottom.add_child(confirm)
    root.resized.connect(_layout_actions)
    _layout_actions()
    refresh()


func _build_game_shortcuts() -> void:
    const BUTTON_SIZE := 80.0
    const SPACING := 10
    game_shortcuts = HBoxContainer.new()
    game_shortcuts.name = "GameShortcuts"
    game_shortcuts.mouse_filter = Control.MOUSE_FILTER_IGNORE
    game_shortcuts.add_theme_constant_override("separation", SPACING)
    root.add_child(game_shortcuts)
    game_shortcuts.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
    var width := BUTTON_SIZE * GAME_SHORTCUTS.size() + SPACING * (GAME_SHORTCUTS.size() - 1)
    game_shortcuts.offset_left = -24.0 - width
    game_shortcuts.offset_right = -24.0
    game_shortcuts.offset_top = 16.0
    game_shortcuts.offset_bottom = game_shortcuts.offset_top + BUTTON_SIZE

    var normal := StyleBoxEmpty.new()
    normal.set_content_margin_all(7.0)
    var pressed := StyleBoxEmpty.new()
    pressed.set_content_margin_all(9.0)
    pressed.content_margin_top = 11.0
    pressed.content_margin_bottom = 7.0
    var shortcut_theme := Theme.new()
    for state in [&"normal", &"hover", &"disabled"]:
        shortcut_theme.set_stylebox(state, &"Button", normal)
    for state in [&"pressed", &"hover_pressed"]:
        shortcut_theme.set_stylebox(state, &"Button", pressed)
    shortcut_theme.set_color(&"icon_hover_color", &"Button", Color(1.08, 1.08, 1.08))
    shortcut_theme.set_color(&"icon_disabled_color", &"Button", Color(1.0, 1.0, 1.0, 0.55))
    game_shortcuts.theme = shortcut_theme

    for shortcut in GAME_SHORTCUTS:
        var button := Button.new()
        button.name = shortcut.name
        button.icon = shortcut.icon
        button.expand_icon = true
        button.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
        button.custom_minimum_size = Vector2(BUTTON_SIZE, BUTTON_SIZE)
        button.focus_mode = Control.FOCUS_NONE
        button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
        button.tooltip_text = shortcut.label
        button.accessibility_name = shortcut.label
        if shortcut.name == "CargoValue":
            button.focus_mode = Control.FOCUS_ALL
            button.pressed.connect(_open_cargo_market)
        game_shortcuts.add_child(button)


func _layout_actions() -> void:
    var width := clampf(root.size.x * .12, 120, ROLL_PANEL.ICON_SIZE.x)
    var margin := clampf(root.size.x * .013, 8, 22)
    var height := roundf(width * ROLL_PANEL.ICON_SIZE.y / ROLL_PANEL.ICON_SIZE.x)
    roll_button.offset_right = -margin
    roll_button.offset_left = -margin - roundf(width)
    roll_button.offset_bottom = -margin
    roll_button.offset_top = -margin - height
    actions.offset_right = roll_button.offset_left - 10
    actions.offset_left = actions.offset_right - 140
    actions.offset_bottom = -margin
    actions.offset_top = -margin - 42
    if harbor.camera.local_harbor:
        detail.offset_bottom = roll_button.offset_top - 10
        detail.offset_top = detail.offset_bottom - 140


func _button(text: String, callback: Callable) -> Button:
    var button := Button.new()
    button.text = text
    button.custom_minimum_size = Vector2(44, 38)
    button.add_theme_font_size_override("font_size", 17)
    var style := StyleBoxFlat.new()
    style.bg_color = Color("234b4c", 0.94)
    style.set_corner_radius_all(6)
    style.content_margin_left = 12
    style.content_margin_right = 12
    var hover := style.duplicate() as StyleBoxFlat
    hover.bg_color = Color("417470")
    button.add_theme_stylebox_override("normal", style)
    button.add_theme_stylebox_override("hover", hover)
    button.add_theme_stylebox_override("pressed", hover)
    button.pressed.connect(callback)
    return button


func select_slot(index: int) -> void:
    info = false
    selected_slot = index
    harbor.ships[harbor.selected].set_selected(true, index)
    refresh()


func _place() -> void:
    var error: String = harbor.state.place(harbor.selected, selected_slot, harbor.state.current_player)
    if not error.is_empty():
        message = error
        message_until = Time.get_ticks_msec() + 2500
    else:
        harbor.ships[harbor.selected].sync_crew(harbor.state.ships[harbor.selected])
        selected_slot = -1
    refresh()


func _help() -> void:
    info = not info
    refresh()


func _open_cargo_market() -> void:
    if not root.visible or harbor.auction_table != null or harbor.is_casting():
        return
    if cargo_market == null:
        var market_layer := CanvasLayer.new()
        market_layer.name = "CargoMarketLayer"
        market_layer.layer = 21  # Keep the board above the harbor's arrival fade.
        add_child(market_layer)
        cargo_market = CARGO_MARKET.new()
        cargo_market.name = "CargoMarket"
        market_layer.add_child(cargo_market)
        cargo_market.close_requested.connect(_close_cargo_market)
    harbor.inspection_dragging = false
    root.hide()
    cargo_market.set_prices(harbor.state.market_prices)
    cargo_market.show()


func _close_cargo_market() -> void:
    cargo_market.hide()
    root.show()


func _open_character_select() -> void:
    if harbor.is_casting() or (is_instance_valid(character_screen) and character_screen.visible):
        return
    if harbor.dice_view != null and harbor.dice_view.visible:
        harbor.dice_view.stop()
    if not is_instance_valid(character_screen):
        character_screen = load("res://character_preview/cinematic/character_select.tscn").instantiate()
        character_screen.hide()
        add_child(character_screen)
        character_screen.character_confirmed.connect(_select_character)
        character_screen.closed.connect(_close_character_select)
    harbor.inspection_dragging = false
    selection_paused_before = get_tree().paused
    get_tree().paused = true
    root.hide()
    character_screen.open(str(harbor.state.players[harbor.state.current_player].character_id))


func _select_character(character_id: String, _display_name: String) -> void:
    harbor.state.assign_character(harbor.state.current_player, character_id)


func _close_character_select() -> void:
    get_tree().paused = selection_paused_before
    root.show()
    character_button.grab_focus()
    refresh()


func _exit_tree() -> void:
    if is_instance_valid(character_screen) and character_screen.visible:
        get_tree().paused = selection_paused_before


func set_dice_view(show_dice: bool) -> void:
    for control in overview.get_parent().get_children():
        if control is Button:
            control.disabled = show_dice
    for button: Button in game_shortcuts.get_children():
        button.disabled = show_dice
    for button in ship_buttons:
        button.disabled = show_dice
        button.add_theme_stylebox_override("disabled", button.get_theme_stylebox("normal"))
    roll_button.disabled = show_dice
    if show_dice:
        player_rail.set_players(harbor.state.players, -1)
        roll_button.sync(harbor.state.ships, harbor.state.rolls, true)
        detail.hide()
        observation_hint.hide()


func refresh() -> void:
    if harbor.state.ships.size() != 3:
        return
    if harbor.is_casting():
        return
    var state: RefCounted = harbor.state
    var moving: bool = harbor.is_moving()
    var finished: bool = state.rolls >= 3 or state.next_berth == 3
    var player: Dictionary = state.players[state.current_player]
    if cargo_market != null and cargo_market.visible:
        cargo_market.set_prices(state.market_prices)
    header.set_status(maxi(1, state.voyage), state.market_prices)
    player_rail.set_players(state.players, -1 if moving or finished else int(player.player_id))
    var observing: bool = harbor.camera.inspecting
    inspect_button.text = ("当前航段" if harbor.camera.focus_ship >= 0 else "关注当前船") if harbor.camera.local_harbor else ("返回全港" if observing else "近船观察")
    inspect_button.tooltip_text = "观察船只与当前局部环境 · C" if harbor.camera.local_harbor else "低角度观察当前船只 · C"
    observation_hint.visible = observing or (harbor.camera.local_harbor and harbor.selected < 0)
    if harbor.camera.local_harbor:
        observation_hint.text = "三船同步航行 · 顶部查看全部进度" if moving else "1 / 2 / 3 看船 · V 当前航段 · L 区域名称"
    for i in 3:
        var data: Dictionary = state.ships[i]
        var cargo: Dictionary = STATE.CARGO[data.cargo_id]
        ship_buttons[i].text = "%s  %s" % [cargo.glyph, "泊" if data.arrived else str(data.progress)]
        if harbor.camera.local_harbor:
            var ship: Node3D = harbor.ships[i]
            var berthed: bool = ship.route_progress >= 14.0
            var at_entry: bool = data.arrived and not ship.route_travelling and ship.route_progress >= harbor.ROUTE.ENTRY
            ship_buttons[i].disabled = moving
            if berthed:
                ship_buttons[i].text = "%s · 泊位 %s" % [cargo.glyph, ["A", "B", "C"][data.berth]]
            elif moving:
                ship_buttons[i].text = "%s %.1f → %s" % [cargo.glyph, minf(ship.route_progress, 13.0), "港" if data.arrived else str(data.progress)]
            ship_progress[i].value = 14 if berthed else minf(ship.route_progress, 13.0)
            (ship_progress[i].get_theme_stylebox("fill") as StyleBoxFlat).bg_color = cargo.color
            var activity := "已到港" if berthed else ("靠泊中" if at_entry else ("航行中" if ship.route_travelling else "停驻"))
            if not berthed and harbor.paused and ship.route_travelling:
                activity = "已暂停"
            var in_view: bool = not harbor.camera.is_position_behind(ship.global_position) and get_viewport().get_visible_rect().grow(-12).has_point(harbor.camera.unproject_position(ship.global_position))
            if not in_view:
                activity += " · 屏外"
            ship_captions[i].text = ("骰 %d · " % data.last_die if data.last_die > 0 else "") + activity
        ship_buttons[i].modulate = cargo.color.lightened(0.35) if harbor.selected == i else Color.WHITE
        ship_buttons[i].tooltip_text = "%s · %s" % [cargo.label, "到港" if data.arrived else "进度 %d" % data.progress]
    roll_button.sync(state.ships, state.rolls, false)
    roll_button.disabled = moving or finished or harbor.paused
    var opening: bool = state.voyage == 0
    roll_button.visible = not opening
    restart.visible = finished or opening
    if ELECTION_TABLE.chinese:
        restart.text = "重新开始" if state.market_closed else "局长竞选"
    else:
        restart.text = "New game" if state.market_closed else "Harbor election"
    if opening:
        actions.offset_right = roll_button.offset_right
        actions.offset_left = actions.offset_right - 190
    else:
        actions.offset_right = roll_button.offset_left - 10
        actions.offset_left = actions.offset_right - 140
    restart.disabled = moving
    detail.visible = not observing and (harbor.selected >= 0 or info)
    if observing:
        return
    if info:
        title.text = "三船空间与派遣验证"
        status.text = "点船查看，点岗位后确认。空格暂停。\n仅含船上派遣与三次骰子，未接入整局规则。"
        for button in slot_buttons:
            button.visible = false
        confirm.visible = false
        return
    if opening:
        detail.visible = false
        return
    if harbor.selected < 0:
        return
    var data: Dictionary = state.ships[harbor.selected]
    title.text = "%s  ·  %s" % [STATE.CARGO[data.cargo_id].label, "已到港" if data.arrived else "航线 %d" % (harbor.selected + 1)]
    for i in 4:
        var button := slot_buttons[i]
        button.visible = i < data.slots.size()
        if not button.visible:
            continue
        var slot: Dictionary = data.slots[i]
        button.text = "%d · %s" % [i + 1, "%d币" % slot.cost if slot.owner < 0 else "玩家%d" % (slot.owner + 1)]
        button.modulate = Color("f3d38d") if selected_slot == i else Color.WHITE
    confirm.visible = selected_slot >= 0 and selected_slot < data.slots.size()
    var crew_status := "可用船员 %d" % player.available
    status.text = crew_status
    if confirm.visible:
        var error: String = state.placement_error(harbor.selected, selected_slot, state.current_player)
        status.text = error if not error.is_empty() else "%s · 派遣费用 %d 币" % [crew_status, data.slots[selected_slot].cost]
        confirm.disabled = not error.is_empty() or moving
    if Time.get_ticks_msec() < message_until:
        status.text = message
