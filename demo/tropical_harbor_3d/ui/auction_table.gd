extends Control

signal departed

const Auction = preload("res://demo/tropical_harbor_3d/fleet/harbor_bluff.gd")
const DECK = preload("res://demo/tropical_harbor_3d/ui/auction_deck.tscn")
const INSPECTOR = preload("res://demo/tropical_harbor_3d/ui/deck_inspector.gd")
const KNOCK = preload("res://demo/tropical_harbor_3d/assets/voyage_dice/die_knock.wav")
const CLACK = preload("res://demo/tropical_harbor_3d/assets/voyage_dice/die_clack.wav")
const BOARD := Vector2(1600,900)
const PAPER := Color("fff0d0")
const GOLD := Color("ffd27d")

var game: Auction
var desk := Control.new()
var ink := Control.new()
var controls := Control.new()
var stage: SubViewport
var inspector: INSPECTOR
var sound := AudioStreamPlayer.new()
var buttons := {}
var delay := 0.0
var help_open := false
static var chinese := true
var pointer_id := -2
var pressed_target := ""
var count_grab_offset := 0.0
var pressed_at := Vector2.ZERO
var dragging := false
var transition_pending := false
var departure_pending := false


func open(election: Auction) -> void:
    game=election
    set_anchors_and_offsets_preset(PRESET_FULL_RECT)
    mouse_filter=MOUSE_FILTER_STOP
    add_child(desk)
    desk.size=BOARD
    desk.mouse_filter=MOUSE_FILTER_IGNORE
    stage=DECK.instantiate()
    desk.add_child(stage)
    stage.configure(game.fleet.players)
    stage.contact.connect(_contact)
    var picture:=TextureRect.new()
    picture.texture=stage.get_texture()
    picture.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
    picture.size=BOARD
    picture.mouse_filter=MOUSE_FILTER_IGNORE
    desk.add_child(picture)
    desk.add_child(ink)
    ink.size=BOARD
    ink.mouse_filter=MOUSE_FILTER_IGNORE
    ink.draw.connect(_paint)
    desk.add_child(controls)
    controls.mouse_filter=MOUSE_FILTER_IGNORE
    add_child(sound)
    resized.connect(_layout)
    get_viewport().size_changed.connect(_layout,CONNECT_DEFERRED)
    visibility_changed.connect(_visibility_changed)
    _layout()
    _button("Language",Rect2(1270,25,120,42),_toggle_language)
    _button("Help",Rect2(1400,25,108,42),_toggle_help)
    inspector=INSPECTOR.new()
    inspector.start_action=_begin_inspection
    inspector.move_action=stage.orbit_inspection
    inspector.reset_action=_end_inspection
    inspector.available_action=_can_inspect
    inspector.active_action=func(): return stage.inspection_active
    controls.add_child(inspector)
    _layout()
    _sync()
    modulate.a=0
    create_tween().tween_property(self,"modulate:a",1.0,.3)


func _layout() -> void:
    _cancel_pointer()
    var factor:=minf(size.x/BOARD.x,size.y/BOARD.y)
    desk.scale=Vector2.ONE*factor
    desk.position=(size-BOARD*factor)*.5
    var pixel_scale:=factor
    if is_instance_valid(stage):
        var display_transform:=get_viewport().get_final_transform()*desk.get_global_transform_with_canvas()
        var pixels:=BOARD*display_transform.get_scale()
        pixel_scale=display_transform.get_scale().x
        stage.size=Vector2i(maxi(1,roundi(pixels.x)),maxi(1,roundi(pixels.y)))
    if is_instance_valid(inspector):
        inspector.layout_for(pixel_scale)
    queue_redraw()


func _visibility_changed() -> void:
    _cancel_pointer()
    if is_instance_valid(stage):
        if not is_visible_in_tree():
            stage.peek(false)
            stage.end_inspection()
        stage.render_target_update_mode=SubViewport.UPDATE_ALWAYS if is_visible_in_tree() else SubViewport.UPDATE_DISABLED
        stage.environment_life.set_active(is_visible_in_tree())
        stage.process_mode=Node.PROCESS_MODE_INHERIT if is_visible_in_tree() else Node.PROCESS_MODE_DISABLED


func _notification(what: int) -> void:
    if what==NOTIFICATION_APPLICATION_FOCUS_OUT:
        _cancel_pointer()
        if is_instance_valid(stage):
            stage.peek(false)


func _draw() -> void:
    draw_rect(Rect2(Vector2.ZERO,size),Color("172b2a"))


func _tr(english: String, chinese_text: String) -> String:
    return chinese_text if chinese else english


func _name(actor: int) -> String:
    var id: String=game.fleet.players[actor].character_id
    return {"Jack":"杰克","Carmen":"卡门","Lakan Bautista":"拉坎","Li Yunlong":"李云龙","Izefia":"伊泽菲亚","Kage":"影"}.get(id,id) if chinese else id.get_slice(" ",0)


func _cargo(slot: int) -> String:
    var id: String=game.CARGOS[slot]
    return game.fleet.CARGO[id].label if chinese else id.capitalize()


func _button(id: String, rect: Rect2, action: Callable) -> void:
    var button:=Button.new()
    button.name=id
    button.position=rect.position
    button.size=rect.size
    button.flat=true
    button.add_theme_font_size_override("font_size",22)
    button.add_theme_color_override("font_color",PAPER)
    button.mouse_default_cursor_shape=CURSOR_POINTING_HAND
    button.pressed.connect(action)
    controls.add_child(button)
    buttons[id]=button


func _toggle_language() -> void:
    _cancel_pointer()
    chinese=not chinese
    _labels()
    stage.update_table(game,false,chinese)


func _toggle_help() -> void:
    _cancel_pointer()
    help_open=not help_open
    inspector.visible=not help_open
    if help_open:
        stage.peek(false)
    stage.process_mode=Node.PROCESS_MODE_DISABLED if help_open else Node.PROCESS_MODE_INHERIT
    _labels()


func _labels() -> void:
    buttons.Language.text=_tr("中文","English")
    buttons.Help.text=_tr("Close","关闭") if help_open else _tr("Rules","规则")
    if is_instance_valid(inspector):
        inspector.set_language(chinese)
    ink.queue_redraw()


func _sync(animate := false) -> void:
    _cancel_pointer()
    stage.update_table(game,animate,chinese)
    delay=2.3 if game.last_action=="settled" else 1.0
    _labels()


func can_interact() -> bool:
    return is_visible_in_tree() and not help_open and not stage.inspection_active and delay<=0 and not stage.is_moving() and not transition_pending and not departure_pending


func _can_inspect() -> bool:
    return (is_visible_in_tree() and not help_open and pointer_id==-2 and not transition_pending
        and not departure_pending and stage.intro_finished and not stage.is_moving()
        and game.phase!=Auction.Phase.CLOSED)


func _begin_inspection() -> bool:
    if not _can_inspect():
        return false
    stage.hover("")
    return stage.begin_inspection()


func _end_inspection() -> void:
    inspector.cancel_hold()
    stage.end_inspection()


func target_enabled(id: String) -> bool:
    if id.begins_with("Hand"):
        return (is_visible_in_tree() and not help_open and not stage.inspection_active and not transition_pending and not departure_pending
            and game.phase==Auction.Phase.BIDDING and not game.revealing and game.chips[0]>0
            and stage.intro_finished and not stage.is_moving())
    if not can_interact():
        return false
    match game.phase:
        Auction.Phase.BIDDING:
            if not game.can_act(0):
                return false
            if id=="Claim":
                return stage.selected_cargo>=0 and game.claim_count<game.max_claim_count()
            if id=="Challenge":
                return game.claimant>=0
            return game.claim_count<game.max_claim_count() and (id.begins_with("Cargo") or id=="Count")
        Auction.Phase.AWARDED:
            return game.leader==0 and id=="Seal"
        Auction.Phase.STOCK:
            if game.leader!=0:
                return false
            if id=="Seal":
                return true
            if id.begins_with("Stock"):
                var cargo: String=game.CARGOS[int(id.trim_prefix("Stock"))]
                return game.fleet.stock_supply[cargo]>0 and game.stock_cost(cargo)<=game.fleet.players[0].cash
        Auction.Phase.MANIFEST:
            return game.leader==0 and (id.begins_with("Cargo") or id.begins_with("Boat") or id.begins_with("Lane") or (id=="Seal" and _total()==9))
    return false


func _board_point(global_point: Vector2) -> Vector2:
    return desk.get_global_transform().affine_inverse()*global_point


func _over_controls(point: Vector2) -> bool:
    if is_instance_valid(inspector) and inspector.contains_point(desk.get_global_transform_with_canvas()*point):
        return true
    for id in buttons:
        var button: Button=buttons[id]
        if button.is_visible_in_tree() and button.get_rect().has_point(point):
            return true
    return false


func _owns_pointer_event(event: InputEvent) -> bool:
    if pointer_id==-1:
        return event is InputEventMouseMotion or (event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_LEFT)
    if pointer_id>=0:
        return (event is InputEventScreenTouch or event is InputEventScreenDrag) and event.index==pointer_id
    return false


func _input(event: InputEvent) -> void:
    if game==null or not is_visible_in_tree():
        return
    if not _owns_pointer_event(event) and is_instance_valid(inspector) and inspector.handle_input(event):
        stage.hover("")
        get_viewport().set_input_as_handled()
        return
    if event is InputEventKey and event.pressed and not event.echo and event.keycode==KEY_ESCAPE:
        if help_open:
            _toggle_help()
        elif stage.inspection_active:
            _end_inspection()
        else:
            _cancel_pointer()
            if stage.peek_open:
                stage.toggle_hand()
            stage.select_cargo(-1)
        get_viewport().set_input_as_handled()
        return
    if event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_LEFT:
        if event.device==InputEvent.DEVICE_ID_EMULATION:
            return
        _pointer_button(_board_point(event.position),event.pressed,-1)
    elif event is InputEventScreenTouch:
        _pointer_button(_board_point(event.position),event.pressed,event.index,event.canceled)
    elif event is InputEventMouseMotion and pointer_id in [-2,-1]:
        _pointer_motion(_board_point(event.position))
    elif event is InputEventScreenDrag and event.index==pointer_id:
        _pointer_motion(_board_point(event.position))


func _pointer_button(point: Vector2, pressed: bool, id: int, canceled := false) -> void:
    if pressed:
        if pointer_id!=-2 or _over_controls(point) or not Rect2(Vector2.ZERO,BOARD).has_point(point):
            return
        var target: String=stage.pick(point)
        if not target_enabled(target):
            return
        pointer_id=id
        pressed_target=target
        pressed_at=point
        dragging=false
        stage.hover("")
        if target=="Count":
            count_grab_offset=stage.begin_count_drag(point)
        elif target=="Claim":
            stage.set_submit_enabled(true)
            stage.set_submit_pressed(true)
        get_viewport().set_input_as_handled()
    elif id==pointer_id:
        if not canceled and not _over_controls(point):
            _release_pointer(point)
        _cancel_pointer(canceled or (pressed_target=="Count" and not target_enabled("Count")))
        get_viewport().set_input_as_handled()


func _pointer_motion(point: Vector2) -> void:
    if pointer_id==-2:
        if _over_controls(point):
            stage.hover("")
            mouse_default_cursor_shape=CURSOR_ARROW
            return
        var target: String=stage.pick(point)
        var available:=target_enabled(target)
        stage.hover(target if available else "")
        mouse_default_cursor_shape=CURSOR_POINTING_HAND if available else CURSOR_ARROW
        return
    if pressed_target.begins_with("Hand"):
        dragging=dragging or point.distance_to(pressed_at)>10
        return
    if pressed_target=="Count":
        stage.drag_count_to(point,count_grab_offset)
        return
    if pressed_target=="Claim":
        stage.set_submit_pressed(not _over_controls(point) and target_enabled("Claim") and stage.pick(point)=="Claim")
        return
    if not dragging and point.distance_to(pressed_at)>10 and (pressed_target.begins_with("Boat") or pressed_target=="Challenge"):
        dragging=true
        stage.begin_drag(pressed_target)
    if dragging:
        stage.drag_to(point)


func _release_pointer(point: Vector2) -> void:
    if pressed_target.begins_with("Hand"):
        if not dragging and point.distance_to(pressed_at)<=10 and target_enabled(pressed_target) and stage.pick(point).begins_with("Hand"):
            stage.toggle_hand()
        return
    if not target_enabled(pressed_target):
        return
    if pressed_target=="Count":
        stage.drag_count_to(point,count_grab_offset)
        return
    if dragging:
        if game.phase==Auction.Phase.BIDDING and pressed_target=="Challenge" and stage.latch_pull>=.45:
            _activate("Challenge",point)
        elif game.phase==Auction.Phase.MANIFEST and pressed_target.begins_with("Boat"):
            _set_start(int(pressed_target.trim_prefix("Boat")),stage.progress_at(point))
        return
    if pressed_target=="Count" or stage.pick(point)==pressed_target:
        _activate(pressed_target,point)


func _cancel_pointer(canceled := true) -> void:
    if is_instance_valid(inspector):
        inspector.cancel_hold()
    if is_instance_valid(stage) and stage.current_game!=null:
        stage.end_count_drag(canceled)
        stage.cancel_submit_press(canceled)
        stage.end_drag()
        stage.hover("")
        if game.phase==Auction.Phase.MANIFEST and stage.seen_phase==game.phase:
            stage.update_table(game,false,chinese)
    pointer_id=-2
    pressed_target=""
    count_grab_offset=0.0
    dragging=false


func _activate(id: String, point: Vector2) -> void:
    match game.phase:
        Auction.Phase.BIDDING:
            if id.begins_with("Cargo"):
                var cargo:=int(id.trim_prefix("Cargo"))
                stage.select_cargo(-1 if stage.selected_cargo==cargo else cargo)
                stage.prop_sound.emit("detent",stage.cargo_position(cargo))
            elif id=="Claim":
                if stage.selected_cargo>=0:
                    _claim(stage.selected_cargo)
            elif id=="Challenge":
                if game.challenge(0):
                    _acted()
        Auction.Phase.AWARDED:
            _take_seal()
        Auction.Phase.STOCK:
            _stock(-1 if id=="Seal" else int(id.trim_prefix("Stock")))
        Auction.Phase.MANIFEST:
            if id.begins_with("Cargo"):
                _leave_ashore(int(id.trim_prefix("Cargo")))
            elif id.begins_with("Lane") or id.begins_with("Boat"):
                _set_start(int(id.trim_prefix("Lane").trim_prefix("Boat")),stage.progress_at(point))
            elif id=="Seal":
                _sail()


func _claim(cargo: int) -> void:
    stage.prepare_claim(cargo)
    if game.make_claim(0,stage.selected_count,cargo):
        _acted()
        stage.pulse_submit()


func _acted() -> void:
    _sync(true)


func _contact(pitch: float) -> void:
    sound.stream=KNOCK if pitch<1.05 else CLACK
    sound.pitch_scale=pitch
    sound.volume_db=-17
    sound.play()


func _take_seal() -> void:
    if game.take_seal(game.leader):
        _contact(.85)
        _sync()


func _stock(slot: int) -> void:
    if game.choose_stock(0,"" if slot<0 else game.CARGOS[slot]):
        if slot>=0:
            stage.pay_stock(slot)
            transition_pending=true
        else:
            _sync()


func _leave_ashore(slot: int) -> void:
    var id: String=game.CARGOS[slot]
    if id in game.goods:
        for replacement in game.CARGOS:
            if replacement not in game.goods:
                game.goods[game.goods.find(id)]=replacement
                break
        _contact(1.1)
        stage.update_table(game,false,chinese)


func _set_start(index: int, progress: int) -> void:
    game.starts[index]=clampi(progress,0,5)
    stage.drag_id=""
    stage.update_table(game,false,chinese)
    _contact(.95)


func _total() -> int:
    return int(game.starts[0])+int(game.starts[1])+int(game.starts[2])


func _sail() -> void:
    if game.sail(game.leader):
        departure_pending=true
        stage.sail_animation()


func _process(delta: float) -> void:
    if game==null or not is_visible_in_tree():
        return
    stage.set_submit_enabled(target_enabled("Claim"))
    ink.queue_redraw()
    if help_open or stage.inspection_active or stage.is_moving() or (pointer_id!=-2 and not pressed_target.begins_with("Hand")):
        return
    if transition_pending:
        transition_pending=false
        _sync()
        return
    if departure_pending:
        departure_pending=false
        controls.hide()
        departed.emit()
        return
    if game.phase==Auction.Phase.CLOSED:
        return
    delay-=delta
    if delay>0:
        return
    match game.phase:
        Auction.Phase.BIDDING:
            if game.last_action=="settled":
                game.next_deal()
                _sync()
            elif game.revealing:
                game.finish_reveal()
                _sync()
            elif game.turn!=0 and game.ai_call():
                _acted()
        Auction.Phase.AWARDED:
            if game.leader!=0:
                _take_seal()
        Auction.Phase.STOCK:
            if game.leader!=0:
                game.ai_prepare()
                _sync()
        Auction.Phase.MANIFEST:
            if game.leader!=0:
                _sail()


func _text(at: Vector2, caption: String, px: int, color: Color = PAPER, width := -1.0, align := HORIZONTAL_ALIGNMENT_LEFT) -> void:
    var font: Font=ThemeDB.fallback_font
    ink.draw_string_outline(font,at,caption,align,width,px,4,Color("152420dd"))
    ink.draw_string(font,at,caption,align,width,px,color)


func _tag(world: Vector3, caption: String, color: Color = PAPER, offset := Vector2.ZERO) -> void:
    var at: Vector2=stage.project(world)+offset
    _text(at+Vector2(-180,0),caption,19,color,360,HORIZONTAL_ALIGNMENT_CENTER)


func _paint() -> void:
    if game==null:
        return
    if stage.inspection_active and not help_open:
        return
    if not stage.peek_open and not stage.player_focused:
        for actor in game.fleet.players.size():
            var at: Vector2=stage.project(stage.head_position(actor))+Vector2(-85,-30)
            if stage.character_seats[game.fleet.players[actor].character_id] == "jack":
                at=stage.project(stage.head_position(actor)-Vector3(0,.85,0))+Vector2(35,-5)
            at.x=clampf(at.x,12,1415)
            at.y=clampf(at.y,122,780)
            var active: bool=game.phase==Auction.Phase.BIDDING and not game.revealing and game.turn==actor
            var state_: String="●".repeat(game.chips[actor])+"○".repeat(2-game.chips[actor])
            if game.chips[actor]==0:
                state_=_tr("Watching","旁观")
            _text(at,_name(actor)+(_tr(" · You"," · 你") if actor==0 else ""),20,GOLD if active else PAPER,180,HORIZONTAL_ALIGNMENT_CENTER)
            _text(at+Vector2(0,24),state_,22,GOLD if active else Color("d7ccad"),180,HORIZONTAL_ALIGNMENT_CENTER)
    match game.phase:
        Auction.Phase.AWARDED:
            if is_instance_valid(stage.seal):
                _tag(stage.seal.position+Vector3(0,.12,0),_tr("Take office","接印就任"),GOLD,Vector2(0,-34))
        Auction.Phase.STOCK:
            for slot in 4:
                var id: String=game.CARGOS[slot]
                if game.fleet.stock_supply[id]<=0 or game.stock_cost(id)>game.fleet.players[game.leader].cash:
                    _tag(Vector3((slot-1.5)*.59,1.18,.05),_tr("Unavailable","不可购买"),Color("e2a589"))
        Auction.Phase.MANIFEST, Auction.Phase.CLOSED:
            for slot in 3:
                _tag(stage.boat_position(slot,game.starts[slot])+Vector3(0,.12,0),"%s  %d"%[_cargo(game.CARGOS.find(game.goods[slot])),game.starts[slot]],PAPER,Vector2(0,-28))
            _tag(Vector3(0,1.3,1.27),_tr("Seal & sail","盖印开航") if _total()==9 else _tr("Starts %d / 9","起点合计 %d / 9")%_total(),GOLD,Vector2(0,-28))
    if help_open:
        ink.draw_rect(Rect2(0,88,1600,725),Color("112925ee"))
        _text(Vector2(260,215),_tr("Cargo bluff","货单吹牛"),42,GOLD)
        var lines:=[
            _tr("Three cards and two chips each. Your hand opens on your turn; tap to fold or open.","每人三张暗牌、两枚筹码。本人回合自动展牌，轻点手牌展开或扣回。"),
            _tr("Claim 1–%d cards of one cargo across all hands, up to the total in play.","叫全桌至少有多少张同种货物，数量为 1–%d，且不能超过在场总牌数。")%game.MAX_CLAIM_COUNT,
            _tr("Choose a cargo, set the count, then press Confirm beside the ruler. The ballot inserts automatically.","点选货物、拨好数量，再按数量尺旁的确认按片，货单会自动插入箱内。"),
            _tr("Raise with any cargo, or pull the star latch to challenge. At the limit, challenge.","下家须增加数量、货物可换，也可拉星徽扣查验；叫到上限后须查验。"),
            _tr("Reveal all cards. A true claim costs the challenger one chip.","所有人揭牌。数量够，质疑的人输；数量不够，叫价的人输。"),
            _tr("The loser gives up a chip. Deal again. Lose both chips and sit out.","输家交出一枚筹码，重新发牌。两枚都输掉就退出。"),
            _tr("Last player pays %d gold and becomes harbormaster.","最后一人支付 %d 金任职费，当选港务局长。")%game.price,
            _tr("Buy a share, choose cargo and ship starts, then place first.","局长可买一股、决定三种货物和起点，并优先派遣。")]
        for index in lines.size():
            _text(Vector2(260,285+index*57),lines[index],23)
