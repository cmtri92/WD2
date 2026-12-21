// Rule-level unit tests: run with `node tests/rules.js` (needs jsdom: `npm install`)
const {JSDOM}=require('jsdom');const fs=require('fs');const path=require('path');
const html=fs.readFileSync(path.join(__dirname,'..','index.html'),'utf8');
let pass=0,fail=0;const fails=[];
const ok=(name,cond,detail)=>{if(cond)pass++;else{fail++;fails.push(name+(detail!==undefined?' :: '+JSON.stringify(detail):''));}};
function world(opts){const dom=new JSDOM(html,{runScripts:'dangerously',beforeParse(w){w.__NOBOOT=true;}});const w=dom.window;const wd=w.__wd;
  wd.newGame(Object.assign({diff:1,opponents:4,color:['RED','#d6392b']},opts||{}));return {w,wd,G:wd.G};}
// peace everywhere so only scripted actions happen
function sandbox(G){G.players.forEach(p=>{for(let j=0;j<5;j++)if(j!==p.num)p.cease[j]=999;p.actions=[];});}
function war(G,a,b){G.players[a].cease[b]=0;G.players[b].cease[a]=0;}
function turn(wd,G,acts){G.players.forEach(p=>p.actions=(acts[p.num]||[]).map(x=>JSON.parse(JSON.stringify(x))));wd.resolveTurn();}

// --- setup / starting values per difficulty
for(const diff of [0,1,2]){const {G,wd}=world({diff});const H=G.players[0];
  ok(`d${diff} human money`,H.money===[80,65,55][diff],H.money);
  ok(`d${diff} human pop`,wd.popOf(H)===[500,450,400][diff],wd.popOf(H));
  ok(`d${diff} ai pop`,G.players.slice(1).every(p=>wd.popOf(p)===450));
  ok(`d${diff} 5 cities each`,G.players.every(p=>p.cities.length===5&&p.cities.every(c=>c.pop>0)));
  ok(`d${diff} anti tech known`,G.players.every(p=>p.tech.has('antiAir')&&p.tech.has('antiRocket')));}
for(const n of [1,2,3,4]){const {G}=world({opponents:n});ok(`${n} opponents`,G.players.length===n+1);}

// --- resources income = pop / 11 (normal)
{const {G,wd}=world();sandbox(G);const H=G.players[0];const m0=H.money,inc=Math.round(wd.popOf(H)/11);
  turn(wd,G,{0:[{type:'resources'}]});ok('resources income',H.money===m0+inc,[m0,inc,H.money]);}
// --- production: cost and stock cap 4
{const {G,wd}=world();sandbox(G);const H=G.players[0];H.money=500;H.stock.sol1=3;
  turn(wd,G,{0:[{type:'production',orders:{sol1:3},cost:15}]});ok('stock cap 4',H.stock.sol1===4,H.stock.sol1);ok('only pays for delivered',H.money===495,H.money);}
// --- research needs prerequisite & money
{const {G,wd}=world();sandbox(G);const H=G.players[0];H.money=100;
  turn(wd,G,{0:[{type:'research',techs:['rocket3'],cost:15}]});ok('research prereq enforced',!H.tech.has('rocket3'));
  turn(wd,G,{0:[{type:'research',techs:['rocket2'],cost:10}]});ok('research invents',H.tech.has('rocket2')&&H.money===90,H.money);}
// --- mass media
{const {G,wd}=world();sandbox(G);const H=G.players[0];H.religion=50;turn(wd,G,{0:[{type:'media'}]});
  ok('media raises propaganda (after decay)',H.religion>=50-10+30&&H.religion<=50-5+30,H.religion);}
// --- direct attack damage range & ceasefire blocks
{let inRange=true;for(let i=0;i<40;i++){const {G,wd}=world();sandbox(G);war(G,0,1);const H=G.players[0];H.tech.add('soldier3');H.stock.sol3=1;
   const c=G.players[1].cities[0];c.pop=200;turn(wd,G,{0:[{type:'direct',wid:'sol3',city:c.id}]});const k=200-c.pop;if(k<10||k>21)inRange=false;}
 ok('tank kills 10.5–21M',inRange);
 const {G,wd}=world();sandbox(G);G.players[0].stock.sol1=1;const c=G.players[1].cities[0],p0=c.pop;turn(wd,G,{0:[{type:'direct',wid:'sol1',city:c.id}]});
 ok('ceasefire blocks attacks',c.pop===p0&&G.players[0].stock.sol1===1);}
// --- prepared attack: two turns, carrier consumed on prepare, payload on launch
{const {G,wd}=world();sandbox(G);war(G,0,1);const H=G.players[0];H.stock.roc1=1;H.stock.war1=1;
  turn(wd,G,{0:[{type:'prepared',mode:'prepare',carrier:'roc1'}]});ok('prepare consumes carrier',H.stock.roc1===0&&H.pre.status==='ready');
  const c=G.players[1].cities[2];c.pop=100;G.players[1].def=null;
  turn(wd,G,{0:[{type:'prepared',mode:'launch',strikes:[{payload:'war1',city:c.id}]}]});
  ok('launch hits & consumes payload',c.pop<100&&H.stock.war1===0&&H.pre.status==='inactive',[c.pop,H.stock.war1]);}
{const {G,wd}=world();sandbox(G);const H=G.players[0];H.stock.roc1=1;turn(wd,G,{0:[{type:'prepared',mode:'prepare',carrier:'roc1'}]});
  turn(wd,G,{0:[{type:'resources'}]});ok('unused preparation is cancelled',H.pre.status==='inactive');}
// payload compatibility
{const {G,wd}=world();sandbox(G);war(G,0,1);const H=G.players[0];['rocket2','warhead2'].forEach(t=>H.tech.add(t));H.stock.war2=1;H.pre={status:'ready',carrier:'roc1'};
  const c=G.players[1].cities[0];const p0=c.pop;turn(wd,G,{0:[{type:'prepared',mode:'launch',strikes:[{payload:'war2',city:c.id}]}]});
  ok('rocket lvl1 cannot carry lvl2 warhead',c.pop===p0&&H.stock.war2===1);}
// --- interception odds: rockets ~8/9 stopped by anti-rocket; subs never
function interceptRate(carrier,anti,payload,n){let blocked=0;for(let i=0;i<n;i++){const {G,wd}=world();sandbox(G);war(G,0,1);const H=G.players[0],A=G.players[1];
  WPN_TECH(H);H.pre={status:'ready',carrier};H.stock[payload]=1;A.stock[anti]=1;const c=A.cities[0];c.pop=300;
  turn(wd,G,{0:[{type:'prepared',mode:'launch',strikes:[{payload,city:c.id}]}],1:[{type:'defense',wid:anti}]});if(c.pop===300)blocked++;}return blocked/n;}
function WPN_TECH(H){['rocket2','rocket3','rocket4','warhead2','warhead3','warhead4','plane2','sub','ship','space','specialLoad','bioload2'].forEach(t=>H.tech.add(t));}
{const r=interceptRate('roc2','antiRocket','war2',300);ok('anti-rocket blocks ~89%',r>0.8&&r<0.96,r);
 const r2=interceptRate('plane1','antiAir','war1',200);ok('anti-air blocks planes ~89%',r2>0.8&&r2<0.97,r2);
 const r3=interceptRate('sub','antiRocket','war3',60);ok('submarine cannot be intercepted',r3===0,r3);
 const r4=interceptRate('roc2','antiAir','war2',60);ok('wrong defense does not block',r4===0,r4);}
// --- ship: 3 strikes on one nation; space+satellite wipes a city
{const {G,wd}=world();sandbox(G);war(G,0,1);const H=G.players[0];WPN_TECH(H);H.pre={status:'ready',carrier:'ship'};H.stock.war3=3;const cs=G.players[1].cities;cs.forEach(c=>c.pop=200);
  turn(wd,G,{0:[{type:'prepared',mode:'launch',strikes:[0,1,2].map(i=>({payload:'war3',city:cs[i].id}))}]});
  ok('carrier hits 3 cities',cs.slice(0,3).every(c=>c.pop<200)&&H.stock.war3===0,cs.map(c=>c.pop));}
{const {G,wd}=world();sandbox(G);war(G,0,1);const H=G.players[0];WPN_TECH(H);H.pre={status:'ready',carrier:'space'};H.stock.sat=1;const c=G.players[1].cities[3];c.pop=150;
  turn(wd,G,{0:[{type:'prepared',mode:'launch',strikes:[{payload:'sat',city:c.id}]}]});ok('satellite destroys city',c.pop===0,c.pop);}
// --- bioload disables actions & weapons next turn
{const {G,wd}=world();sandbox(G);war(G,0,1);const H=G.players[0];WPN_TECH(H);H.pre={status:'ready',carrier:'roc2'};H.stock.bio2=1;
  turn(wd,G,{0:[{type:'prepared',mode:'launch',strikes:[{payload:'bio2',city:G.players[1].cities[0].id}]}]});
  ok('bioload contaminates target',G.players[1].bio.actions.length>=1,G.players[1].bio);}
// --- spy steals money (capped) and weapons/tech
{const {G,wd}=world();sandbox(G);war(G,0,1);const H=G.players[0],A=G.players[1];H.stock.spy1=1;A.money=200;A.stock.war1=2;const m0=H.money;
  turn(wd,G,{0:[{type:'direct',wid:'spy1',city:A.cities[0].id}]});ok('spy steals money ≤20% (lvl1)',H.money>m0&&H.money-m0<=40,H.money-m0);}
// --- propaganda moves citizens
{const {G,wd}=world();sandbox(G);war(G,0,1);const H=G.players[0],A=G.players[1];H.religion=95;A.religion=10;const c=A.cities[0];c.pop=150;const h0=wd.popOf(H);
  turn(wd,G,{0:[{type:'propaganda',city:c.id}]});ok('propaganda steals citizens',c.pop<150&&wd.popOf(H)>h0,[c.pop,wd.popOf(H)-h0]);}
// --- diplomacy: accepted offer sets ceasefire & transfers money
{let acc=0;for(let i=0;i<20;i++){const {G,wd}=world();sandbox(G);war(G,0,1);const H=G.players[0],A=G.players[1];H.money=200;A.regard[0]=90;
  turn(wd,G,{0:[{type:'diplomacy',leader:1,option:2,cost:90}]});if(A.cease[0]>0){acc++;if(!(H.money<=200-90+5))fails.push('offer money');}}
 ok('generous offer to friendly leader accepted',acc>=15,acc);}
// --- elimination, win and lose
{const {G,wd}=world({opponents:1});sandbox(G);war(G,0,1);const H=G.players[0],A=G.players[1];WPN_TECH(H);A.cities.forEach((c,i)=>c.pop=i===0?20:0);
  H.pre={status:'ready',carrier:'space'};H.stock.sat=1;turn(wd,G,{0:[{type:'prepared',mode:'launch',strikes:[{payload:'sat',city:A.cities[0].id}]}]});
  ok('enemy eliminated',!A.alive);ok('victory detected',G.over==='win',G.over);}
{const {G,wd}=world({opponents:1});sandbox(G);war(G,0,1);const H=G.players[0],A=G.players[1];WPN_TECH(A);H.cities.forEach((c,i)=>c.pop=i===0?10:0);
  A.pre={status:'ready',carrier:'space'};A.stock.sat=1;turn(wd,G,{1:[{type:'prepared',mode:'launch',strikes:[{payload:'sat',city:H.cities[0].id}]}]});
  ok('defeat detected',G.over==='lose',G.over);}
// --- AI plans are always valid (2 actions, distinct types) over many turns
{const {G,wd}=world({diff:2});let bad=0;for(let t=0;t<60&&!G.over;t++){for(const p of wd.alive()){wd.aiPlan(p);const ty=p.actions.map(a=>a.type).filter(x=>x!=='skip');
   if(p.actions.length!==2||new Set(ty).size!==ty.length)bad++;}G.pendingForHuman=[];wd.resolveTurn();}ok('AI plans valid',bad===0,bad);}
// --- save / restore round-trip
{const {w,G,wd}=world();for(let t=0;t<5;t++){for(const p of wd.alive())wd.aiPlan(p);G.pendingForHuman=[];wd.resolveTurn();}
  const s=w.eval('serialize()');const pops=G.players.map(p=>wd.popOf(p));const turn0=G.turn;w.eval('restore('+JSON.stringify(s)+')');const G2=wd.G;
  ok('restore keeps state',G2.turn===turn0&&JSON.stringify(G2.players.map(p=>wd.popOf(p)))===JSON.stringify(pops)&&G2.players[0].tech instanceof w.Set);}

console.log(`rules: ${pass} passed, ${fail} failed`);if(fails.length)console.log(' - '+fails.join('\n - '));process.exit(fail?1:0);
