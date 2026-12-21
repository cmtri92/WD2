const {JSDOM}=require('jsdom');const fs=require('fs');
const html=fs.readFileSync(require('path').join(__dirname,'..','index.html'),'utf8');
const errs=[];const dom=new JSDOM(html,{runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){w.confirm=()=>true;w.onerror=(m,s,l,c,e)=>errs.push(m+' '+(e&&e.stack));
  w.addEventListener('error',e=>errs.push(String(e.error&&e.error.stack)));}});
const w=dom.window,d=w.document;const wd=w.__wd;
(async()=>{
 const click=sel=>{const e=typeof sel==='string'?d.querySelector(sel):sel;if(!e)throw new Error('missing '+sel);e.dispatchEvent(new w.MouseEvent('click',{bubbles:true}));};
 wd.UI.headless=true;
 click('[data-d="1"]');click('[data-o="3"]');click('#tStart');
 const G=()=>wd.G;
 console.log('players',G().players.length,'leaders',d.querySelectorAll('.leader').length,'cities svg',d.querySelectorAll('.city').length);
 for(let turn=0;turn<25&&!G().over;turn++){
   const p=wd.human();
   // answer pending
   while(d.querySelector('#dAcc')){click(Math.random()<.5&&!d.querySelector('#dAcc').disabled?'#dAcc':'#dRej');}
   const tries=['resources','production','research','media','direct','prepared','defense','propaganda','diplomacy'].sort(()=>Math.random()-.5);
   let n=0;
   for(const a of tries){if(n>=2)break;
     click(`.abtn[data-a="${a}"]`);if(!d.querySelector('.menu'))continue;
     // configure
     if(a==='production'){const b=[...d.querySelectorAll('[data-p]')].filter(x=>!x.disabled);for(let i=0;i<3&&b.length;i++){const bb=[...d.querySelectorAll('[data-p]')].filter(x=>!x.disabled);if(bb.length)click(bb[Math.floor(Math.random()*bb.length)]);}}
     if(a==='research'){const b=d.querySelector('.tbox.av');if(b)click(b);}
     if(a==='direct'||a==='defense'||(a==='prepared')){const c=d.querySelector('.wcard:not(.dis)');if(c)click(c);}
     if(a==='diplomacy'){const c=d.querySelector('[data-o]:not(.dis)');if(c)click(c);}
     const pt=d.querySelector('#pickT');
     if(pt&&!pt.disabled){click(pt);const t=d.querySelector('.city.targetable');if(t)click(t);}
     const acc=d.querySelector('#mAccept');if(acc&&!acc.disabled){click(acc);n++;}else click('#mCancel');
   }
   while(n<2){click('#tube'+(wd.G.queue[0]?1:0));n++;}
   await wd.G&&null;
   click('#confirm');
   await new Promise(r=>setTimeout(r,30));
   if(d.querySelector('#dAcc'))click('#dRej');
   console.log('T'+G().turn,'money',p.money,'pop',wd.popOf(p),'queue',G().queue.map(q=>q&&q.type).join(','),'msgs',G().lastMsgs.length,'| '+(G().lastMsgs[0]||{}).s);
 }
 console.log('errors:',errs.length?errs.slice(0,5):'none','over:',G().over);process.exit(errs.length?1:0);
})();
