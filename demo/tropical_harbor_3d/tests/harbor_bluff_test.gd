extends SceneTree

const Fleet = preload("res://demo/tropical_harbor_3d/fleet/fleet_state.gd")
const Bluff = preload("res://demo/tropical_harbor_3d/fleet/harbor_bluff.gd")
var checks := 0
var failures := 0


func verify(ok: bool, message: String) -> void:
    checks+=1
    if not ok:
        failures+=1
        push_error(message)


func _initialize() -> void:
    verify_claim_limits()
    for count in range(3,5):
        var fleet:=Fleet.new(count)
        var game:=Bluff.new(fleet,17)
        verify(game.turn==0 and game.price==3,"human opens and fee remains three")
        verify(game.cards_in_play()==count*3 and game.active_players()==count,"three cards and two chips per active player")
        var all: Array=game.deck.duplicate()
        for hand in game.hands:
            all.append_array(hand)
        for cargo in 4:
            verify(all.count(cargo)==10,"forty-card deck has ten of each cargo")
        verify(not game.challenge(0),"first player cannot challenge absent claim")
        verify(not game.make_claim(1,1,0) and not game.make_claim(0,0,0),"wrong turn and zero claim rejected")
        verify(not game.make_claim(0,1,-1) and not game.make_claim(0,1,4),"invalid cargo rejected")
        verify(not game.make_claim(0,game.cards_in_play()+1,0),"claim limited to actual hand count")
        verify(game.make_claim(0,2,0),"valid claim accepted")
        var next: int=fleet.clockwise_seats()[1]
        verify(game.turn==next and not game.make_claim(0,3,0),"clockwise turn and duplicate protection")
        verify(not game.make_claim(next,2,1),"same number changing cargo is illegal")
        verify(game.make_claim(next,3,1),"raising may change cargo")
        var challenger: int=game.turn
        game.hands[0]=[1,1,1]
        for actor in range(1,count):
            game.hands[actor]=[0,2,3]
        verify(game.challenge(challenger) and game.actual_count==3 and game.loser==challenger,"exact count is a true claim")
        verify(not game.challenge(challenger) and not game.make_claim(challenger,4,1),"reveal locks all calls")
        verify(game.chips[challenger]==2 and game.finish_reveal(),"reveal settles chip after animation")
        verify(game.chips[challenger]==1 and not game.finish_reveal(),"one chip debited once")
        verify(game.next_deal() and game.turn==challenger and not game.next_deal(),"loser starts next deal and redeal is idempotent")
        for player in fleet.players:
            verify(player.cash==30,"contest chips do not spend voyage cash")
        verify(game.make_claim(challenger,game.max_claim_count(),0),"highest count allowed")
        var caller: int=game.turn
        for hand in game.hands:
            hand.fill(1)
        verify(game.challenge(caller) and game.loser==challenger,"false claim costs claimant")
        game.finish_reveal()
        verify(game.chips[challenger]==0,"second loss eliminates")
        game.next_deal()
        verify(game.hands[challenger].is_empty() and game.turn!=challenger and game.cards_in_play()==(count-1)*3,"eliminated players get no cards and lose turn")

    var fleet:=Fleet.new(3)
    var game:=Bluff.new(fleet,12)
    game.chips.assign([2,1,0])
    game.hands=[[0,0,1],[1,2,3],[]]
    game.turn=1
    game.make_claim(1,6,0)
    game.challenge(0)
    verify(game.finish_reveal() and game.phase==game.Phase.AWARDED and game.leader==0,"last player awarded office")
    verify(fleet.players[0].cash==27 and fleet.harbormaster==0 and not game.finish_reveal(),"office fee paid exactly once")
    verify(not game.take_seal(1) and game.take_seal(0),"winner takes seal")
    verify(game.choose_stock(0,"jade") and fleet.players[0].cash==22,"share purchase reaches real money")
    game.goods=["silk","nutmeg","jade"]
    game.starts=[5,1,1]
    verify(not game.sail(0) and fleet.voyage==0,"invalid manifest does not start voyage")
    game.starts=[5,3,1]
    verify(game.sail(0) and fleet.voyage==1 and fleet.current_player==0,"winner starts real voyage first")
    verify(fleet.ships[0].cargo_id=="silk" and fleet.ships[0].progress==5 and not game.sail(0),"cargo and start transferred once")

    fleet=Fleet.new(3)
    for player in fleet.players:
        player.cash=0
    game=Bluff.new(fleet,2)
    verify(game.price==0 and game.active_players()==3,"cash-poor table can compete without debt")
    fleet.players[1].cash=2
    game=Bluff.new(fleet,2)
    verify(game.price==2 and game.leader==1 and fleet.players[1].cash==0,"sole affordable candidate takes office")

    # Opponent hidden cards and undealt deck cannot affect the same AI decision.
    for seed_ in range(1,41):
        var a:=Bluff.new(Fleet.new(),seed_)
        var b:=Bluff.new(Fleet.new(),seed_)
        a.make_claim(0,3,1)
        b.make_claim(0,3,1)
        for actor in b.hands.size():
            if actor!=b.turn:
                b.hands[actor]=[3,3,3]
        b.deck.reverse()
        verify(a.ai_call() and b.ai_call(),"AI acts")
        verify(a.last_action==b.last_action and a.claim_count==b.claim_count and a.claim_cargo==b.claim_cargo,"AI ignores unavailable information")

    # Whole elections must terminate, including an eliminated human.
    for seed_ in range(1,41):
        game=Bluff.new(Fleet.new(3+seed_%2),seed_)
        var calls:=0
        while game.phase==game.Phase.BIDDING and calls<500:
            if game.last_action=="settled":
                game.next_deal()
            elif game.revealing:
                game.finish_reveal()
            elif game.turn==0:
                if game.claimant>=0:
                    game.challenge(0)
                else:
                    game.make_claim(0,1,game.hands[0][0])
            else:
                game.ai_call()
            calls+=1
        verify(calls<500 and game.phase==game.Phase.AWARDED and game.active_players()==1,"complete game terminates with one winner")
    print("BLUFF_RULES checks=%d failures=%d"%[checks,failures])
    quit(int(failures>0))


func verify_claim_limits() -> void:
    for active_count in range(2,5):
        var game:=Bluff.new(Fleet.new(maxi(3,active_count)),19)
        if active_count==2:
            game.chips[2]=0
            game._deal(0)
        var maximum:=mini(10,active_count*3)
        verify(game.max_claim_count()==maximum,"claim maximum follows active hands and independent ten-count cap")
        verify(not game.make_claim(0,0,0) and not game.make_claim(0,-1,0),"count range starts at one")
        verify(not game.make_claim(0,maximum+1,0),"claim above current maximum rejected")
        verify(game.claim_count==0 and game.turn==0,"rejected high claim preserves state")
        verify(game.make_claim(0,maximum,0),"current maximum can be called for two to four active players")
        verify(game.ai_call() and game.revealing and game.last_action=="challenge","AI challenges at current maximum")
        verify(not game.make_claim(game.turn,maximum+1,0),"no raise is accepted during maximum-count reveal")

    var game:=Bluff.new(Fleet.new(4),31)
    game.deck.assign([0])
    for hand in game.hands:
        hand.fill(1)
    verify(game.max_claim_count()==10,"claim cap does not depend on undealt cargo copies")
    verify(game.make_claim(0,10,0),"claim legality does not inspect hidden cargo distribution")
    game=Bluff.new(Fleet.new(4),31)
    for hand in game.hands:
        hand.fill(0)
    verify(game.cards_in_play()==12 and game.max_claim_count()==10,"ten-count cap remains when a fixture contains twelve matching cards")
    verify(not game.make_claim(0,11,0),"matching-card availability cannot raise the independent cap")

    for old_count in [10,11,12,15]:
        game=Bluff.new(Fleet.new(4),23)
        game.claim_count=old_count
        game.claim_cargo=0
        game.claimant=0
        game.turn=game.fleet.clockwise_seats()[1]
        game.last_action="claim"
        verify(not game.make_claim(game.turn,old_count+1,0),"old high claim cannot be raised")
        verify(game.ai_call() and game.revealing,"AI resolves a loaded claim at or above the new cap")
        verify(game.claim_count==old_count,"legacy high claim keeps its original value for reveal")
        verify(game.finish_reveal() and game.next_deal(),"legacy high claim settles and redeals")
        verify(game.claim_count==0 and game.make_claim(game.turn,1,0),"new deal after legacy claim starts in the valid range")

    game=Bluff.new(Fleet.new(4),29)
    game.claim_count=12
    game.claim_cargo=0
    game.claimant=1
    game.turn=0
    game.last_action="claim"
    verify(game.challenge(0) and game.claim_count==12,"human can challenge a loaded claim above the new cap")
