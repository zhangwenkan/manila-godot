extends "res://demo/tropical_harbor_3d/fleet/harbor_auction.gd"
## Cargo claims elect the harbormaster who prepares the real voyage.

const CARGOS := ["jade", "silk", "ginseng", "nutmeg"]
const CARDS_PER_HAND := 3
const MAX_CLAIM_COUNT := 10
const OFFICE_FEE := 3

var hands: Array = []
var chips: Array[int] = []
var eligible: Array[bool] = []
var deck: Array[int] = []
var deal_number := 0
var claim_count := 0
var claim_cargo := -1
var claimant := -1
var challenger := -1
var actual_count := 0
var loser := -1
var revealing := false
var last_actor := -1
var last_action := ""


func _init(state: Fleet, random_seed: int = 0) -> void:
    super(state)
    if random_seed != 0:
        rng.seed = random_seed
    var richest := 0
    for player in fleet.players:
        richest = maxi(richest, player.cash)
    price = mini(OFFICE_FEE, richest)
    for player in fleet.players:
        eligible.append(player.cash >= price)
        chips.append(2 if player.cash >= price else 0)
        hands.append([])
    _deal(maxi(0, fleet.harbormaster))
    if active_players() == 1:
        _award(turn)


func active_players() -> int:
    var count := 0
    for value in chips:
        count += int(value > 0)
    return count


func cards_in_play() -> int:
    var count := 0
    for hand in hands:
        count += hand.size()
    return count


func max_claim_count() -> int:
    return mini(MAX_CLAIM_COUNT,cards_in_play())


func _deal(starter: int) -> void:
    deal_number += 1
    deck.clear()
    for copy in 10:
        for cargo in 4:
            deck.append(cargo)
    for index in range(deck.size() - 1, 0, -1):
        var other := rng.randi_range(0, index)
        var value := deck[index]
        deck[index] = deck[other]
        deck[other] = value
    for actor in hands.size():
        hands[actor] = []
        if chips[actor] > 0:
            for card in CARDS_PER_HAND:
                hands[actor].append(deck.pop_back())
    claim_count = 0
    claim_cargo = -1
    claimant = -1
    challenger = -1
    loser = -1
    actual_count = 0
    revealing = false
    turn = starter if chips[starter] > 0 else _next_active(starter)


func _next_active(actor: int) -> int:
    var start := order.find(actor)
    for offset in range(1, order.size() + 1):
        var candidate := order[(start + offset) % order.size()]
        if chips[candidate] > 0:
            return candidate
    return -1


func can_act(actor: int) -> bool:
    return phase == Phase.BIDDING and not revealing and actor == turn and chips[actor] > 0


func make_claim(actor: int, count: int, cargo: int) -> bool:
    if not can_act(actor) or cargo < 0 or cargo >= CARGOS.size():
        return false
    if count <= claim_count or count > max_claim_count():
        return false
    claim_count = count
    claim_cargo = cargo
    claimant = actor
    last_actor = actor
    last_action = "claim"
    turn = _next_active(actor)
    return true


func challenge(actor: int) -> bool:
    if not can_act(actor) or claimant < 0:
        return false
    challenger = actor
    actual_count = 0
    for hand in hands:
        actual_count += hand.count(claim_cargo)
    loser = challenger if actual_count >= claim_count else claimant
    revealing = true
    last_actor = actor
    last_action = "challenge"
    return true


func finish_reveal() -> bool:
    if phase != Phase.BIDDING or not revealing or last_action != "challenge":
        return false
    chips[loser] -= 1
    last_action = "settled"
    if active_players() == 1:
        _award(_next_active(loser))
    return true


func next_deal() -> bool:
    if phase != Phase.BIDDING or last_action != "settled":
        return false
    var starter := loser
    _deal(starter)
    last_action = "deal"
    return true


func _award(actor: int) -> void:
    leader = actor
    turn = actor
    phase = Phase.AWARDED
    fleet.harbormaster = actor
    fleet.players[actor].cash -= price


func ai_call() -> bool:
    if turn == 0 or not can_act(turn):
        return false
    var actor := turn
    var character: String = fleet.players[actor].character_id
    var challenge_threshold := .38 if character in ["Jack", "Lakan Bautista"] else .48
    # Decisions use only this actor's cards, public claims and remaining hand sizes.
    if claimant >= 0 and (claim_count >= max_claim_count() or claim_probability(actor, claim_count, claim_cargo) < challenge_threshold):
        return challenge(actor)
    var count := claim_count + 1
    var cargo := 0
    var best := -1.0
    for candidate in CARGOS.size():
        var score := claim_probability(actor, count, candidate) + rng.randf_range(0, .16)
        if score > best:
            best = score
            cargo = candidate
    # Occasionally claim the less likely cargo, while keeping the same simple action.
    if rng.randf() < .16:
        cargo = rng.randi_range(0, CARGOS.size() - 1)
    return make_claim(actor, count, cargo)


func claim_probability(actor: int, count: int, cargo: int) -> float:
    var known: int = hands[actor].count(cargo)
    var needed := count - known
    var unseen: int = 40 - hands[actor].size()
    var successes := 10 - known
    var drawn: int = cards_in_play() - hands[actor].size()
    if needed <= 0:
        return 1.0
    var probability := 0.0
    for matching in range(needed, mini(successes, drawn) + 1):
        probability += _combinations(successes, matching) * _combinations(unseen - successes, drawn - matching)
    return probability / _combinations(unseen, drawn)


func _combinations(n: int, k: int) -> float:
    if k < 0 or k > n:
        return 0.0
    var result := 1.0
    for i in range(1, mini(k, n - k) + 1):
        result *= float(n - i + 1) / i
    return result
