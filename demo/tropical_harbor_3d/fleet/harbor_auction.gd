extends RefCounted
## One public auction and the winning seat's instructions for the coming voyage.

const Fleet = preload("res://demo/tropical_harbor_3d/fleet/fleet_state.gd")
enum Phase { BIDDING, AWARDED, STOCK, MANIFEST, CLOSED }

var fleet: Fleet
var phase := Phase.BIDDING
var turn := 0
var leader := -1
var price := 0
var passed: Array[bool] = []
var bids: Array = []
var budgets: Array[int] = []
var order: Array[int]
var last_raise := 0
var rng := RandomNumberGenerator.new()
var goods: Array = ["jade", "silk", "ginseng"]
var starts: Array = [3, 3, 3]
var purchased := ""


func _init(state: Fleet) -> void:
    fleet = state
    order = state.clockwise_seats()
    turn = maxi(0, fleet.harbormaster)
    for seat in fleet.players:
        passed.append(false)
        bids.append([])
        # A share about to climb from 10 to 20 is worth fighting for.
        var best_lift := 0
        var combined_lift := 0
        for cargo_id in fleet.CARGO:
            var step := Fleet.MARKET_STEPS.find(fleet.market_prices[cargo_id])
            var next_price: int = Fleet.MARKET_STEPS[mini(step + 1, Fleet.MARKET_STEPS.size()-1)]
            var lift: int = seat.holdings[cargo_id] * (next_price - int(fleet.market_prices[cargo_id]))
            combined_lift += lift
            best_lift = maxi(best_lift, lift)
        var value := 3 + roundi(best_lift * .6 + combined_lift * .22) + rng.randi_range(-2, 3)
        var reserve := 5 + rng.randi_range(1, 3)
        budgets.append(clampi(value, 0, maxi(0, seat.cash - reserve)))


func can_act(actor: int) -> bool:
    return phase == Phase.BIDDING and actor == turn and not passed[actor] and actor != leader


func bid(actor: int, amount: int) -> bool:
    if not can_act(actor) or amount <= price or amount > fleet.players[actor].cash:
        return false
    last_raise = amount - price
    price = amount
    leader = actor
    bids[actor].append(amount)
    _advance()
    return true


func fold(actor: int) -> bool:
    if not can_act(actor):
        return false
    passed[actor] = true
    _advance()
    return true


func _advance() -> void:
    var position := order.find(turn)
    for offset in range(1, order.size() + 1):
        var seat := order[(position + offset) % order.size()]
        if not passed[seat] and seat != leader:
            turn = seat
            return
    if leader < 0:
        if fleet.harbormaster < 0:
            passed.fill(false)
            turn = 0
            return
        leader = fleet.harbormaster
    phase = Phase.AWARDED
    turn = leader
    fleet.players[leader].cash -= price
    fleet.harbormaster = leader


func ai_call() -> bool:
    if turn == 0 or not can_act(turn):
        return false
    var remaining := budgets[turn] - price
    if remaining <= 0:
        return fold(turn)
    # Only the public jump and this player's own valuation inform the call.
    var character: String = fleet.players[turn].character_id
    if remaining <= 2 and last_raise >= 4 and rng.randf() < .6:
        return fold(turn)
    var bump := 1
    match character:
        "Carmen", "Kage":
            if remaining >= 5 and (not bids[turn].is_empty() or rng.randf() < .35):
                bump = rng.randi_range(3, 5)
        "Jack", "Lakan Bautista":
            bump = rng.randi_range(2, 4) if remaining >= 4 else 1
        _:
            bump = 2 if remaining >= 5 and last_raise >= 2 else 1
    return bid(turn, price + mini(remaining, bump))


func take_seal(actor: int) -> bool:
    if phase != Phase.AWARDED or leader != actor:
        return false
    phase = Phase.STOCK
    return true


func stock_cost(cargo: String) -> int:
    return maxi(5, fleet.market_prices[cargo])


func choose_stock(actor: int, cargo: String) -> bool:
    if actor != leader or phase != Phase.STOCK:
        return false
    if cargo != "":
        if not fleet.stock_supply.has(cargo) or fleet.stock_supply[cargo] < 1:
            return false
        var seat := fleet.players[actor]
        var cost := stock_cost(cargo)
        if seat.cash < cost:
            return false
        seat.cash -= cost
        seat.holdings[cargo] += 1
        fleet.stock_supply[cargo] -= 1
    purchased = cargo
    phase = Phase.MANIFEST
    return true


func preferred_goods() -> Array:
    var order := Fleet.CARGO.keys()
    var seat := fleet.players[leader]
    order.shuffle()
    order.sort_custom(func(a, b):
        return seat.holdings[a] * 50 + fleet.market_prices[a] > seat.holdings[b] * 50 + fleet.market_prices[b])
    return order


func ai_prepare() -> void:
    if leader <= 0:
        return
    var order := preferred_goods()
    if phase == Phase.STOCK:
        var choice := ""
        for id in order:
            if fleet.stock_supply[id] > 0 and stock_cost(id) + 6 <= fleet.players[leader].cash:
                choice = id
                break
        choose_stock(leader, choice)
        order = preferred_goods()
        goods = order.slice(0, 3)
        starts = [4, 3, 2]


func sail(actor: int) -> bool:
    if actor != leader or phase != Phase.MANIFEST or not fleet.start_voyage(goods, starts).is_empty():
        return false
    phase = Phase.CLOSED
    return true
