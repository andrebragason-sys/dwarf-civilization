local T=dofile(arg[1]..'/tests/war_stub.lua') dofile(arg[1]..'/lua/war.lua')
local a,b,c,d=T.squad(1,10,7),T.squad(2,10,7),T.squad(3,10,7),T.squad(4,10,4)
local four={a,b,c,d}
local roll=WAR.muster_roll(four)
print('kit',roll[1].kit,roll[4].kit,'ready',WAR.ready(roll,75))
T.foe(1,50000,false,500) T.foe(2,50000,false,501) T.foe(3,6000000,false,500) T.foe(9,1000,true,500)
print('need',(WAR.need({1,2},4)),(WAR.need({3},4)),(WAR.need({9},4)))
local sent,w=WAR.lead({9},four,roll,{{x=100,y=100,z=0}},1,false)
print('state',w.state,'sent',#w.squads,'muster',w.muster~=nil)
for _,s in ipairs(four) do WAR.order(s,w) end
print('order',a.orders[0].kind,#a.orders)
tick(3) print('waiting',claude_war.state,claude_war.here,claude_war.all)
for _,u in pairs(T.units) do if u.citizen then u.pos={x=w.muster.x,y=w.muster.y,z=w.muster.z} end end
tick(1) print('charge',claude_war.state,claude_war.why,a.orders[0].kind,#a.orders,d.orders[0].kind)
T.units[9].alive=false tick(1) print('over',claude_war==nil,#a.orders,claude_war_past.why)
local s2,w2=WAR.lead({1,2},four,roll,{{x=100,y=100,z=0}},1,false) print('small',#w2.squads,w2.state) WAR.stand_down()
local s3,w3=WAR.lead({1},four,roll,{{x=100,y=100,z=0}},1,true) print('inside',w3.state)
