extends "res://demo/tropical_harbor_3d/fleet/harbor_auction.gd"
## A short table contest for the next voyage's existing harbormaster powers.

const TARGET := 21
const MAX_DRAWS := 3
const OFFICE_FEE := 3

var hands: Array = []
var market: Array[int] = []
var deck: Array[int] = []
var stopped: Array[bool] = []
var eligible: Array[bool] = []
var bought: Array[int] = []
var revealing := false
var deal_number := 0
var last_actor := -1
var last_action := ""
var last_value := 0
var last_market := -1
var tied := false


func _init(state: Fleet, random_seed: int = 0) -> void:
    super(state)
    if random_seed != 0:
        rng.seed = random_seed
    var richest := 0
    for player in fleet.players:
        richest = maxi(richest, player.cash)
    # A cash-poor table can still elect a captain without creating debt.
    price = mini(OFFICE_FEE, richest)
    for player in fleet.players:
        eligible.append(player.cash >= price)
        bought.append(0)
    _deal()


func _deal() -> void:
    deal_number += 1
    deck.clear()
    for copy in 4:
        for value in range(1, 11):
            deck.append(value)
    for index in range(deck.size() - 1, 0, -1):
        var other := rng.randi_range(0, index)
        var value := deck[index]
        deck[index] = deck[other]
        deck[other] = value
    hands.clear()
    stopped.clear()
    market.clear()
    bought.fill(0)
    for actor in fleet.players.size():
        hands.append([deck.pop_back(), deck.pop_back()] if eligible[actor] else [])
        stopped.append(not eligible[actor])
    for slot in 3:
        market.append(deck.pop_back())
    revealing = false
    var starter := maxi(0, fleet.harbormaster)
    turn = starter
    if stopped[turn]:
        _next_player()


func total(actor: int) -> int:
    var result := 0
    for value in hands[actor]:
        result += value
    return result


func public_total(actor: int) -> int:
    if hands[actor].is_empty():
        return 0
    return total(actor) - int(hands[actor][1])


func draws_left(actor: int) -> int:
    return maxi(0, MAX_DRAWS - maxi(0, hands[actor].size() - 2))


func available_cash(actor: int) -> int:
    return maxi(0, int(fleet.players[actor].cash) - price)


func can_act(actor: int) -> bool:
    return phase == Phase.BIDDING and not revealing and actor == turn and eligible[actor] and not stopped[actor]


func hit(actor: int) -> bool:
    if not can_act(actor) or draws_left(actor) == 0 or deck.is_empty():
        return false
    _add_card(actor, deck.pop_back(), "draw", -1)
    return true


func buy_card(actor: int, slot: int) -> bool:
    if not can_act(actor) or draws_left(actor) == 0 or available_cash(actor) < 1:
        return false
    if slot < 0 or slot >= market.size() or deck.is_empty():
        return false
    var value := market[slot]
    market[slot] = deck.pop_back()
    fleet.players[actor].cash -= 1
    bought[actor] += 1
    _add_card(actor, value, "buy", slot)
    return true


func stand(actor: int) -> bool:
    if not can_act(actor):
        return false
    stopped[actor] = true
    last_actor = actor
    last_action = "stand"
    last_market = -1
    _next_player()
    return true


func _add_card(actor: int, value: int, action: String, slot: int) -> void:
    hands[actor].append(value)
    last_actor = actor
    last_action = action
    last_market = slot
    last_value = value
    if total(actor) >= TARGET or draws_left(actor) == 0:
        stopped[actor] = true
    _next_player()


func _next_player() -> void:
    var index := order.find(turn)
    for offset in range(1, order.size() + 1):
        var candidate := order[(index + offset) % order.size()]
        if not stopped[candidate]:
            turn = candidate
            return
    revealing = true


func finish_reveal() -> bool:
    if phase != Phase.BIDDING or not revealing:
        return false
    var candidates: Array[int] = []
    var best := -1
    var cheapest := 100
    # Resolve exact ties clockwise from this voyage's starting player.
    var start := order.find(maxi(0, fleet.harbormaster))
    for offset in order.size():
        var actor := order[(start + offset) % order.size()]
        var score := total(actor)
        if not eligible[actor] or score > TARGET:
            continue
        if score > best or (score == best and bought[actor] < cheapest):
            candidates.clear()
            best = score
            cheapest = bought[actor]
        if score == best and bought[actor] == cheapest:
            candidates.append(actor)
    if candidates.is_empty():
        last_action = "redeal"
        _deal()
        return false
    leader = candidates[0]
    tied = candidates.size() > 1
    fleet.players[leader].cash -= price
    fleet.harbormaster = leader
    phase = Phase.AWARDED
    turn = leader
    return true


func ai_call() -> bool:
    if turn == 0 or not can_act(turn):
        return false
    var actor := turn
    var score := total(actor)
    var best_value := _score_chance(actor, score)
    var action := -2 # stand
    # Only visible cards and this actor's own cards inform this distribution.
    var unknown: Array[int] = []
    unknown.resize(11)
    unknown.fill(4)
    for value in market:
        unknown[value] -= 1
    for seat in hands.size():
        for index in hands[seat].size():
            if seat == actor or index != 1:
                unknown[hands[seat][index]] -= 1
    var expected := 0.0
    var remaining := 0
    for value in range(1, 11):
        expected += _score_chance(actor, score + value) * unknown[value]
        remaining += unknown[value]
    var character: String = fleet.players[actor].character_id
    var boldness := 1.04 if character in ["Jack", "Lakan Bautista"] else 0.97
    expected = expected / maxf(1, remaining) * boldness
    if expected > best_value:
        best_value = expected
        action = -1
    if available_cash(actor) > 0:
        var cost_weight := .08 + .18 / maxf(1, available_cash(actor))
        for slot in market.size():
            var value := _score_chance(actor, score + market[slot]) - cost_weight
            if value > best_value:
                best_value = value
                action = slot
    if action >= 0:
        return buy_card(actor, action)
    if action == -1:
        return hit(actor)
    return stand(actor)


func _score_chance(actor: int, score: int) -> float:
    if score > TARGET:
        return 0.0
    var chance := 1.0
    for rival in hands.size():
        if rival == actor or not eligible[rival]:
            continue
        var public := public_total(rival)
        var beaten := 0.0
        for hidden in range(1, 11):
            var estimate := public + hidden
            if not stopped[rival]:
                estimate = maxi(estimate, 17)
            if estimate > TARGET or estimate < score:
                beaten += 1.0
            elif estimate == score:
                beaten += .5
        chance *= beaten / 10.0
    return chance + score * .001
