extends RefCounted

const CARGO := {
    "ginseng": {"label": "人参", "glyph": "参", "color": Color("d5b852"), "costs": [1, 2, 3]},
    "nutmeg": {"label": "肉豆蔻", "glyph": "蔻", "color": Color("ba815b"), "costs": [2, 3, 4]},
    "silk": {"label": "丝绸", "glyph": "绸", "color": Color("6eaaca"), "costs": [3, 4, 5]},
    "jade": {"label": "玉石", "glyph": "玉", "color": Color("76b89a"), "costs": [3, 4, 5, 5]}
}
const CHARACTER_IDS := ["Jack", "Carmen", "Lakan Bautista", "Li Yunlong", "Izefia", "Kage"]
const SEATING = preload("res://demo/tropical_harbor_3d/fleet/deck_seating.gd")
const MAX_PLAYERS := SEATING.MAX_PLAYERS
const MARKET_STEPS := [0, 5, 10, 20, 30]
const PLAYER_COLORS := [Color("d67558"), Color("5b91c0"), Color("d4b758"), Color("81b991"), Color("ac8cc4")]
const LAYOUT = preload("res://demo/tropical_harbor_3d/environment/harbor_layout.gd")
const ROUTE = preload("res://demo/tropical_harbor_3d/fleet/harbor_route.gd")
const LANES := LAYOUT.LANES
const START_Z := LAYOUT.START_Z
const STEP := LAYOUT.STEP

var ships: Array[Dictionary] = []
var players: Array[Dictionary] = []
var market_prices := {}
var stock_supply := {}
var market_closed := false
var _market_settled := false
var current_player := 0
var harbormaster := -1
var rolls := 0
var voyage := 0
var next_berth := 0
var scenic_routes := false


func _init(player_count: int = 4) -> void:
    player_count = clampi(player_count, 3, MAX_PLAYERS)
    var deck: Array[String] = []
    for cargo_id in CARGO:
        market_prices[cargo_id] = 0
        stock_supply[cargo_id] = 5
        # Two of each ware stay in the supply during the initial deal.
        for copy in 3:
            deck.append(cargo_id)
    deck.shuffle()
    for i in player_count:
        var holdings := {}
        for cargo_id in CARGO:
            holdings[cargo_id] = 0
        for card in 2:
            var cargo_id: String = deck.pop_back()
            holdings[cargo_id] += 1
            stock_supply[cargo_id] -= 1
        players.append({"player_id": i, "character_id": CHARACTER_IDS[i], "cash": 30,
            "available": _crew_per_player(player_count), "holdings": holdings})


func clockwise_seats() -> Array[int]:
    var order: Array[int] = []
    var seating := SEATING.assign(players)
    for slot in SEATING.CLOCKWISE:
        for seat in players:
            if seating.get(seat.character_id, "") == slot:
                order.append(seat.player_id)
                break
    return order


func _crew_per_player(player_count: int) -> int:
    return 4 if player_count == 3 else 3


func stock_value(player_id: int) -> int:
    var holdings: Dictionary = players[player_id].holdings
    var total := 0
    for cargo_id in holdings:
        total += int(holdings[cargo_id]) * int(market_prices[cargo_id])
    return total


func settle_market() -> bool:
    if _market_settled or (rolls < 3 and next_berth < 3):
        return false
    for ship in ships:
        if ship.arrived:
            var cargo_id: String = ship.cargo_id
            var step := MARKET_STEPS.find(market_prices[cargo_id]) + 1
            market_prices[cargo_id] = MARKET_STEPS[mini(step, MARKET_STEPS.size() - 1)]
    market_closed = MARKET_STEPS.back() in market_prices.values()
    _market_settled = true
    return true


func assign_character(player_id: int, character_id: String) -> void:
    if player_id < 0 or player_id >= players.size() or character_id not in CHARACTER_IDS:
        return
    var seat := players[player_id]
    if seat.character_id == character_id:
        return
    for other in players:
        if other.character_id == character_id:
            other.character_id = seat.character_id
            break
    seat.character_id = character_id


func start_voyage(cargos: Array, starts: Array) -> String:
    if cargos.size() != 3 or starts.size() != 3:
        return "需要三种货物和三个起点"
    var used: Array = []
    var total := 0
    for i in 3:
        if not CARGO.has(cargos[i]) or cargos[i] in used:
            return "货物必须三种且不重复"
        if not starts[i] is int or starts[i] < 0 or starts[i] > 5:
            return "起点必须为 0–5 的整数"
        used.append(cargos[i])
        total += starts[i]
    if total != 9:
        return "起点之和必须为 9"
    settle_market()
    if market_closed:
        return "行情已达 30，游戏结束"
    build_ships(cargos, starts)
    rolls = 0
    next_berth = 0
    current_player = maxi(0, harbormaster)
    voyage += 1
    _market_settled = false
    for player in players:
        player.available = _crew_per_player(players.size())
    return ""


func build_ships(cargos: Array, starts: Array) -> void:
    ships.clear()
    for i in 3:
        var slots: Array[Dictionary] = []
        for index in CARGO[cargos[i]].costs.size():
            slots.append({"slot_id": index, "cost": CARGO[cargos[i]].costs[index], "owner": -1})
        ships.append({"ship_id": i, "cargo_id": cargos[i], "progress": starts[i],
            "arrived": false, "berth": -1, "slots": slots, "last_die": 0})


func placement_error(ship_id: int, slot_id: int, player_id: int) -> String:
    if voyage == 0:
        return "请先竞选港务局长"
    if ship_id < 0 or ship_id >= ships.size() or player_id < 0 or player_id >= players.size():
        return "无效目标"
    var ship: Dictionary = ships[ship_id]
    if slot_id < 0 or slot_id >= ship.slots.size():
        return "岗位不存在"
    if ship.arrived:
        return "已到港，不再接收船员"
    if rolls >= 3:
        return "三次航行结束"
    var slot: Dictionary = ship.slots[slot_id]
    if slot.owner != -1:
        return "岗位已有人"
    for other in ship.slots:
        if other.owner == -1 and other.cost < slot.cost:
            return "先选更便宜的空位"
    if player_id != current_player:
        return "尚未轮到该玩家"
    if players[player_id].available <= 0:
        return "没有可用船员"
    if players[player_id].cash < slot.cost:
        return "资金不足（本阶段未接入贷款）"
    return ""


func place(ship_id: int, slot_id: int, player_id: int) -> String:
    var error := placement_error(ship_id, slot_id, player_id)
    if not error.is_empty():
        return error
    var slot: Dictionary = ships[ship_id].slots[slot_id]
    slot.owner = player_id
    players[player_id].cash -= slot.cost
    players[player_id].available -= 1
    if harbormaster >= 0:
        var order := clockwise_seats()
        current_player = order[(order.find(current_player) + 1) % order.size()]
    else:
        current_player = (current_player + 1) % players.size()
    return ""


func roll(dice: Array) -> String:
    if voyage == 0 or ships.size() != 3 or dice.size() != 3 or rolls >= 3 or next_berth >= 3:
        return "当前不可航行"
    for die in dice:
        if not die is int or die < 1 or die > 6:
            return "骰子必须为 1–6"
    rolls += 1
    for i in 3:
        var ship: Dictionary = ships[i]
        if ship.arrived:
            continue
        ship.last_die = dice[i]
        ship.progress = mini(ship.progress + dice[i], 14)
        if ship.progress > 13:
            ship.arrived = true
            ship.berth = next_berth
            next_berth += 1
    return ""


func world_position(ship: Dictionary) -> Vector3:
    if ship.arrived:
        return Vector3(LAYOUT.BERTH_X[ship.berth], 0.0, LAYOUT.BERTH_Z)
    if scenic_routes:
        return ROUTE.point(ship.ship_id, ship.progress)
    return Vector3(LANES[ship.ship_id], 0.0, START_Z - ship.progress * STEP)
