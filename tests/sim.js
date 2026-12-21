const {JSDOM}=require('jsdom');const fs=require('fs');
const html=fs.readFileSync(require('path').join(__dirname,'..','index.html'),'utf8');
function mk(noboot){const errs=[];const dom=new JSDOM(html,{runScripts:'dangerously',pretendToBeVisual:true,
  beforeParse(w){if(noboot)w.__NOBOOT=true;w.confirm=()=>true;w.onerror=(m)=>errs.push(m);}});return {w:dom.window,errs};}
// ---- logic sims
const stats={win:0,lose:0,timeout:0,turns:[],errors:[]};
for(let g=0;g<60;g++){const {w,errs}=mk(true);const wd=w.__wd;
  const diff=g%3,opp=1+(g%4);
  wd.newGame({diff,opponents:opp,color:['RED','#d6392b']});
  const G=wd.G;const H=G.players[0];
  // give human an AI brain
  H.desire={};for(const k of Object.keys(H.stock))H.desire[k]=2;H.primary=1;H.secondary=1;
  let t=0;
  try{for(;t<300&&!G.over;t++){
    for(const p of wd.alive())wd.aiPlan(p);
    // human auto answers pending
    G.pendingForHuman=[];
    wd.resolveTurn();
    for(const p of G.players){if(!isFinite(p.money)||p.cities.some(c=>!isFinite(c.pop)||c.pop<0)||!isFinite(p.religion))throw new Error('bad num '+JSON.stringify({m:p.money,r:p.religion,c:p.cities.map(c=>c.pop)}));}
  }}catch(e){stats.errors.push(e.stack.split('\n').slice(0,3).join(' | '));}
  if(errs.length)stats.errors.push(errs.join(';'));
  if(G.over==='win')stats.win++;else if(G.over==='lose')stats.lose++;else stats.timeout++;stats.turns.push(t);
}
stats.avgTurns=stats.turns.reduce((a,b)=>a+b,0)/stats.turns.length;delete stats.turns;
console.log(JSON.stringify(stats,null,1));const simFailed=stats.errors.length>0||stats.timeout>0;
// action distribution + weapon use for one game
{const {w}=mk(true);const wd=w.__wd;wd.newGame({diff:1,opponents:4,color:['RED','#d6392b']});const G=wd.G;const cnt={};const ev={};
 for(let t=0;t<40&&!G.over;t++){for(const p of wd.alive()){if(p.human)continue;wd.aiPlan(p);p.actions.forEach(a=>{const k=a.type+(a.mode?':'+a.mode:'');cnt[k]=(cnt[k]||0)+1;});}
   G.players[0].actions=[{type:'resources'},{type:'media'}];wd.resolveTurn();G.events.forEach(e=>ev[e.k]=(ev[e.k]||0)+1);}
 console.log('AI actions 40 turns:',cnt);console.log('events:',ev);
 console.log('pops:',G.players.map(p=>wd.popOf(p)),'money',G.players.map(p=>p.money),'tech',G.players.map(p=>p.tech.size));
 console.log(G.log.slice(-12).map(l=>l.t+': '+l.s).join('\n'));}
if(simFailed){console.error('SIM FAILED');process.exit(1);}else console.log('sim: OK');
