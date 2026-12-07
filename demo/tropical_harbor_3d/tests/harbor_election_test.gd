extends SceneTree

const Fleet = preload("res://demo/tropical_harbor_3d/fleet/fleet_state.gd")
const Election = preload("res://demo/tropical_harbor_3d/fleet/harbor_election.gd")
var checks := 0
var failed := 0

func verify(ok: bool, why: String) -> void:
    checks += 1
    if not ok:
        failed += 1
        push_error(why)

func finish(game: Election) -> void:
    while not game.revealing:
        game.stand(game.turn)
    game.finish_reveal()

func _initialize() -> void:
    for count in [3,4]:
        var fleet := Fleet.new(count)
        var game := Election.new(fleet,71)
        verify(game.price==3 and game.turn==0 and game.market.size()==3,"normal election starts at human with three market cards")
        verify(game.available_cash(0)==27 and fleet.players[0].cash==30,"office fee reserved without charging")
        verify(not game.hit(1) and not game.buy_card(0,-1) and not game.buy_card(0,3),"reject invalid actions")
        var available: Array[int] = []
        available.resize(11)
        available.fill(0)
        for card in game.deck+game.market:
            available[card]+=1
        for hand in game.hands:
            for card in hand:
                available[card]+=1
        verify(available.slice(1)==[4,4,4,4,4,4,4,4,4,4],"forty-card deck conserved")
        game.hands[0]=[3,4]
        game.market.assign([2,4,6])
        verify(game.buy_card(0,1) and game.total(0)==11 and game.bought[0]==1 and fleet.players[0].cash==29,"known card charges actual cash once")
        verify(game.turn==fleet.clockwise_seats()[1] and not game.buy_card(0,1),"action advances clockwise and rejects duplicate input")
        while game.turn!=0:
            game.stand(game.turn)
        game.deck.append(2)
        verify(game.hit(0) and game.total(0)==13 and fleet.players[0].cash==29,"free draw changes no cash")
        game.deck.append(1)
        verify(game.hit(0) and game.draws_left(0)==0 and game.stopped[0] and game.revealing,"three added cards automatically lock hand")
        verify(not game.hit(0),"cannot draw after lock")
        game.hands[0]=[10,9,2]
        for actor in range(1,count):
            game.hands[actor]=[9,8]
        verify(game.finish_reveal() and game.leader==0 and fleet.players[0].cash==26,"highest legal hand wins and fee settles")
        verify(not game.finish_reveal() and fleet.players[0].cash==26,"winner cannot be charged twice")
        verify(not game.take_seal(1) and game.take_seal(0),"only winner takes office")
        var supply: int = fleet.stock_supply.jade
        verify(game.choose_stock(0,"jade") and fleet.players[0].cash==21 and fleet.stock_supply.jade==supply-1,"stock purchase uses same fleet money and supply")
        game.goods=["silk","nutmeg","jade"]
        game.starts=[5,1,1]
        verify(not game.sail(0) and fleet.voyage==0,"invalid manifest remains atomic")
        game.starts=[5,3,1]
        verify(game.sail(0) and fleet.voyage==1 and fleet.current_player==0,"winner's manifest begins actual voyage and first placement")
        verify(fleet.ships[0].cargo_id=="silk" and fleet.ships[0].progress==5,"real ship receives chosen cargo and start")
        verify(not game.sail(0),"no duplicate departure")

    var fleet := Fleet.new()
    var game := Election.new(fleet,25)
    game.hands=[[10,9],[10,9],[10,8],[9,8]]
    game.bought.assign([1,0,0,0])
    finish(game)
    verify(game.leader==1,"same total favors fewer purchased cards")
    fleet.harbormaster=2
    game=Election.new(fleet,25)
    verify(game.turn==2,"incumbent starts next election")
    game.hands=[[10,9],[10,9],[10,9],[10,9]]
    finish(game)
    verify(game.leader==2 and game.tied,"exact ties use starting seat clockwise")
    game.take_seal(2)
    game.ai_prepare()
    verify(game.phase==Election.Phase.MANIFEST and game.sail(2) and fleet.current_player==2,"AI winner completes stock manifest and first placement")

    fleet=Fleet.new()
    game=Election.new(fleet,39)
    game.hands=[[10,10],[10,10],[10,10],[10,10]]
    for actor in game.order:
        game.market[0]=2
        verify(game.buy_card(actor,0),"busting purchase is legal and charged")
    verify(game.revealing and not game.finish_reveal() and game.deal_number==2,"all bust redeals")
    verify(fleet.players[0].cash==29 and game.bought==[0,0,0,0],"redeal retains real costs and clears hand tie counts")
    verify(game.hands[0].size()==2 and not game.stopped[0] and not game.revealing,"redeal resets turn and cards")

    fleet=Fleet.new()
    for actor in fleet.players.size():
        fleet.players[actor].cash=3 if actor==0 else 2
    game=Election.new(fleet,2)
    verify(not game.buy_card(0,0) and game.available_cash(0)==0,"cannot spend reserved office fee")
    verify(game.eligible==[true,false,false,false],"unaffordable seats watch")
    finish(game)
    verify(game.leader==0 and fleet.players[0].cash==0,"low cash winner never goes into debt")
    for player in fleet.players:
        player.cash=0
    game=Election.new(fleet,2)
    verify(game.price==0 and not game.eligible.has(false),"empty purses can still elect a harbormaster")
    finish(game)
    verify(game.leader>=0 and fleet.players[game.leader].cash==0,"free office resolves")

    # Alter only an opponent's secret while keeping public information identical.
    var first := Election.new(Fleet.new(),71)
    var second := Election.new(Fleet.new(),71)
    first.turn=2
    second.turn=2
    second.hands[0][1]=1 if first.hands[0][1]!=1 else 10
    first.ai_call()
    second.ai_call()
    verify(first.last_action==second.last_action and first.last_market==second.last_market,"AI decision ignores opponent's hidden card")

    # Several full contests exercise every seat assignment and finite turn limits.
    for seed_value in range(1,25):
        fleet=Fleet.new(3+seed_value%2)
        fleet.assign_character(0,Fleet.CHARACTER_IDS[seed_value%6])
        game=Election.new(fleet,seed_value)
        var turns := 0
        while game.phase==Election.Phase.BIDDING and turns<80:
            turns+=1
            if game.revealing:
                game.finish_reveal()
            elif game.turn==0:
                if game.total(0)<16:
                    game.hit(0)
                else:
                    game.stand(0)
            else:
                verify(game.ai_call(),"AI always takes a legal turn")
        verify(game.phase==Election.Phase.AWARDED and turns<80,"contest terminates")
        for player in fleet.players:
            verify(player.cash>=0,"contests preserve nonnegative cash")
    print("ELECTION_RULES checks=%d failed=%d" % [checks,failed])
    quit(int(failed!=0))
