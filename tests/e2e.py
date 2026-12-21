"""End-to-end browser tests (Chrome via Playwright): `python3 tests/e2e.py`
Plays through every action and attack type with animations on, checks mobile layout, a full game to the end screen,
and fails on any page error, console error or animation (FX) error. Screenshots go to tests/out/."""
import asyncio, os, sys, json
from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
URL = 'file://' + os.path.abspath(os.path.join(HERE, '..', 'index.html'))
OUT = os.path.join(HERE, 'out'); os.makedirs(OUT, exist_ok=True)
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
results = []
def check(name, cond, detail=''):
    results.append((name, bool(cond), detail)); print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else f'  :: {detail}'), flush=True)

async def newpage(b, **kw):
    pg = await b.new_page(**kw); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: pg.errs.append('console: ' + m.text) if m.type == 'error' else None)
    await pg.goto(URL); await pg.wait_for_timeout(400); return pg

async def start(pg, diff=1, opp=4):
    await pg.click(f'[data-d="{diff}"]'); await pg.click(f'[data-o="{opp}"]'); await pg.click('#tStart'); await pg.wait_for_timeout(250)

SANDBOX = "()=>{const G=window.__wd.G;G.players.forEach(p=>{for(let j=0;j<5;j++)if(j!==p.num)p.cease[j]=999;});}"
def WAR(a, b): return f"()=>{{const G=window.__wd.G;G.players[{a}].cease[{b}]=0;G.players[{b}].cease[{a}]=0;}}"
TECH = "()=>{const H=window.__wd.G.players[0];['rocket2','rocket3','rocket4','warhead2','warhead3','warhead4','bioload2','plane2','sub','ship','space','specialLoad','soldier2','soldier3','spy2'].forEach(t=>H.tech.add(t));}"
# make AIs passive (only resources) so scenario results are deterministic
PASSIVE = "()=>{window.aiPlan=p=>{p.actions=[{type:'resources'},{type:'skip'}];};}"

async def finish_turn(pg, timeout=90000):
    await pg.click('#confirm')
    await pg.wait_for_function("()=>!window.__wd.UI.busy", timeout=timeout)
    await pg.wait_for_timeout(150)

async def pick_target(pg, nth=0):
    await pg.click('#pickT'); await pg.wait_for_timeout(120)
    t = pg.locator('.city.targetable').nth(nth)
    await t.click(); await pg.wait_for_timeout(120)

async def city_pop(pg, cid): return await pg.evaluate(f"()=>{{const G=window.__wd.G;return G.players[Math.floor({cid}/5)].cities[{cid}%5].pop;}}")
async def chosen_city(pg): return await pg.evaluate("()=>{const d=window.__wd.UI.draft;return d.city!=null?d.city:(d.strikes&&d.strikes.length?d.strikes[d.strikes.length-1].city:null)}")
async def skip_second(pg): await pg.click('#tube1' if await pg.evaluate("()=>!!window.__wd.G.queue[0]") else '#tube0')

async def desktop_suite(b):
    pg = await newpage(b, viewport={'width': 1280, 'height': 900})
    # --- title screen
    check('title: 3 difficulties', await pg.locator('[data-d]').count() == 3)
    check('title: 5 colours', await pg.locator('[data-c]').count() == 5)
    check('title: 1-4 rivals', await pg.locator('[data-o]').count() == 4)
    await pg.click('#tHelp'); check('help opens', await pg.locator('.help').count() == 1); await pg.click('#hClose')
    await pg.click('[data-c="2"]'); await start(pg, 1, 4)
    st = await pg.evaluate("()=>({n:window.__wd.G.players.length,col:window.__wd.G.players[0].cname,leaders:document.querySelectorAll('.leader .portrait').length,cities:document.querySelectorAll('.city').length,stock:document.querySelectorAll('.stile').length,icons:document.querySelectorAll('svg.ic').length})")
    check('game starts with 5 nations', st['n'] == 5, st); check('chosen colour applied', st['col'] == 'GREEN', st)
    check('4 leader portraits', st['leaders'] == 4, st); check('25 cities on map', st['cities'] == 25, st)
    check('weapon stock panel (28 slots)', st['stock'] == 28, st); check('icons rendered', st['icons'] > 80, st)
    await pg.screenshot(path=f'{OUT}/desktop_start.png')
    await pg.evaluate(SANDBOX); await pg.evaluate(PASSIVE); await pg.evaluate("()=>{window.__wd.UI.speed=4;window.__wd.G.players[0].money=900;}")
    # --- every menu opens with header + accept/cancel
    for a in ['resources', 'production', 'research', 'media', 'direct', 'prepared', 'defense', 'propaganda', 'diplomacy']:
        await pg.click(f'.abtn[data-a="{a}"]'); ok = await pg.locator('.menu .mh').count() == 1 and await pg.locator('#mAccept').count() == 1
        check(f'menu {a} opens', ok); await pg.click('#mCancel')
    # --- turn: resources + mass media
    m0, r0, inc = await pg.evaluate("()=>{const H=window.__wd.human();return [H.money,H.religion,Math.round(window.__wd.popOf(H)/11)]}")
    await pg.click('.abtn[data-a="resources"]'); await pg.click('#mAccept'); await pg.click('.abtn[data-a="media"]'); await pg.click('#mAccept')
    check('tubes filled', await pg.locator('.tube.full').count() == 2)
    await finish_turn(pg)
    m1, r1 = await pg.evaluate("()=>{const H=window.__wd.human();return [H.money,H.religion]}")
    check('resources adds income', m1 == m0 + inc, [m0, inc, m1]); check('mass media raises propaganda', r1 > r0, [r0, r1])
    # --- production (+3 soldiers) + research
    s0 = await pg.evaluate("()=>window.__wd.human().stock.sol1")
    await pg.click('.abtn[data-a="production"]')
    for _ in range(3): await pg.click('[data-p="sol1"]')
    await pg.click('#mAccept')
    await pg.click('.abtn[data-a="research"]'); await pg.click('.tbox[data-t="rocket2"]'); await pg.click('#mAccept')
    await finish_turn(pg)
    s1, inv = await pg.evaluate("()=>{const H=window.__wd.human();return [H.stock.sol1,H.tech.has('rocket2')]}")
    check('production delivers weapons', s1 == min(4, s0 + 3), [s0, s1]); check('research invents tech', inv)
    # --- tube cancel + skip
    await pg.click('.abtn[data-a="resources"]'); await pg.click('#mAccept'); await pg.click('#tube0')
    check('clicking a filled tube cancels it', await pg.evaluate("()=>window.__wd.G.queue[0]===null"))
    await pg.click('#tube0'); check('clicking an empty tube = skip', await pg.evaluate("()=>window.__wd.G.queue[0].type==='skip'")); await pg.click('#tube0')
    # --- direct attack with tank
    await pg.evaluate(WAR(0, 1)); await pg.evaluate(TECH); await pg.evaluate("()=>{const H=window.__wd.human();H.stock.sol3=2;H.stock.spy2=2;}")
    await pg.click('.abtn[data-a="direct"]'); await pg.click('.wcard[data-w="sol3"]'); await pick_target(pg)
    cid = await chosen_city(pg); p0 = await city_pop(pg, cid); await pg.click('#mAccept'); await skip_second(pg)
    await finish_turn(pg); p1 = await city_pop(pg, cid)
    check('tank attack kills citizens', p1 < p0, [p0, p1])
    # --- spy
    await pg.evaluate("()=>{window.__wd.G.players[1].money=300;}"); m0 = await pg.evaluate("()=>window.__wd.human().money")
    await pg.click('.abtn[data-a="direct"]'); await pg.click('.wcard[data-w="spy2"]'); await pick_target(pg); await pg.click('#mAccept'); await skip_second(pg)
    await finish_turn(pg); m1 = await pg.evaluate("()=>window.__wd.human().money")
    check('spy steals money', m1 > m0, [m0, m1])
    # --- prepared attacks for every carrier type (prepare turn + launch turn, animations on)
    carriers = [('roc2', 'war2', 1), ('plane2', 'war4', 1), ('sub', 'bio2', 1), ('ship', 'war3', 3), ('space', 'sat', 1)]
    for car, pay, n in carriers:
        await pg.evaluate(f"()=>{{const H=window.__wd.human();H.stock['{car}']=1;H.stock['{pay}']=3;H.money=900;window.__wd.G.players.forEach(p=>{{if(!p.human)p.cities.forEach(c=>c.pop=Math.max(c.pop,90));}});}}")
        await pg.click('.abtn[data-a="prepared"]'); await pg.click(f'.wcard[data-w="{car}"]'); await pg.click('#mAccept'); await skip_second(pg)
        await finish_turn(pg)
        ready = await pg.evaluate("()=>window.__wd.human().pre.status")
        site = await pg.evaluate("()=>document.querySelectorAll('#map use[href^=\"#spr_s_\"]').length")
        check(f'{car}: prepared & site visible on map', ready == 'ready' and site >= 1, [ready, site])
        await pg.click('.abtn[data-a="prepared"]')
        cids = []
        for k in range(n):
            await pg.click(f'.wcard[data-w="{pay}"]'); await pick_target(pg)
            cids.append(await chosen_city(pg))
        before = [await city_pop(pg, c) for c in cids]
        await pg.click('#mAccept'); await skip_second(pg); await finish_turn(pg)
        after = [await city_pop(pg, c) for c in cids]
        check(f'{car}+{pay}: {n} strike(s) hit', all(a < bb for a, bb in zip(after, before)), [before, after])
        if pay == 'sat': check('satellite wipes out the city', after[0] == 0, after)
        if pay == 'bio2':
            owner = cids[0] // 5
            bio = await pg.evaluate(f"()=>window.__wd.G.players[{owner}].bio.actions.length")
            check('bioload contaminates the enemy for a turn', bio >= 1, bio)
        if car == 'ship': await pg.screenshot(path=f'{OUT}/after_carrier.png')
    # --- interception: enemy runs ANTI ROCKET defense
    await pg.evaluate("()=>{const o=window.aiPlan;window.aiPlan=p=>{p.actions=p.num===1?[{type:'defense',wid:'antiRocket'},{type:'resources'}]:[{type:'resources'},{type:'skip'}];};const A=window.__wd.G.players[1];A.stock.antiRocket=4;A.cities.forEach(c=>c.pop=Math.max(c.pop,100));}")
    blocked = 0
    for _ in range(2):
        await pg.evaluate("()=>{const H=window.__wd.human();H.pre={status:'ready',carrier:'roc2'};H.stock.war2=2;}")
        await pg.click('.abtn[data-a="prepared"]'); await pg.click('.wcard[data-w="war2"]'); await pick_target(pg); cid = await chosen_city(pg)
        p0 = await city_pop(pg, cid); await pg.click('#mAccept'); await skip_second(pg); await finish_turn(pg)
        if await city_pop(pg, cid) == p0: blocked += 1
    log = await pg.evaluate("()=>window.__wd.G.log.map(l=>l.s).join('|')")
    check('anti-rocket defense intercepts (log + animation ran)', blocked >= 1 and 'intercepted' in log, blocked)
    await pg.evaluate(PASSIVE)
    # --- defense menu shows threat intel
    await pg.evaluate("()=>{window.__wd.G.players[2].pre={status:'ready',carrier:'roc3'};window.__wd.G.players[0].stock.antiRocket=1;}")
    await pg.click('.abtn[data-a="defense"]'); txt = await pg.inner_text('.menu')
    check('defense menu warns about enemy preparation', 'ROCKET (50 MEG)' in txt, txt[:120])
    await pg.click('.wcard[data-w="antiRocket"]'); await pg.click('#mAccept'); await skip_second(pg); await finish_turn(pg)
    await pg.evaluate("()=>{window.__wd.G.players[2].pre={status:'inactive'};}")
    # --- propaganda
    await pg.evaluate("()=>{const H=window.__wd.human();H.religion=95;window.__wd.G.players[1].religion=10;}")
    h0 = await pg.evaluate("()=>window.__wd.popOf(window.__wd.human())")
    await pg.click('.abtn[data-a="propaganda"]'); await pick_target(pg); await pg.click('#mAccept'); await skip_second(pg); await finish_turn(pg)
    h1 = await pg.evaluate("()=>window.__wd.popOf(window.__wd.human())")
    check('propaganda gains citizens', h1 > h0, [h0, h1])
    # --- diplomacy via portrait click
    await pg.evaluate("()=>{const G=window.__wd.G;G.players[3].cease[0]=0;G.players[0].cease[3]=0;G.players[3].regard[0]=95;G.players[0].offered=[0,0,0,0,0];G.players[0].money=900;}")
    await pg.locator('.leader').nth(2).click(); await pg.wait_for_timeout(150)
    check('portrait click opens diplomacy', await pg.locator('.menu .mh', has_text='DIPLOMACY').count() == 1)
    await pg.click('[data-o="2"]'); await pg.click('#mAccept'); await skip_second(pg); await finish_turn(pg)
    msgs = await pg.inner_text('#msgBox')
    check('diplomacy answered (accepted/rejected)', 'ACCEPTED' in msgs or 'REJECTED' in msgs, msgs[:160])
    # --- incoming AI proposal popup
    await pg.evaluate("()=>{const G=window.__wd.G;G.players[4].cease[0]=0;G.players[0].cease[4]=0;G.pendingForHuman.push({from:4,option:1});window.beginPlanning();}")
    check('AI proposal popup shown', await pg.locator('#dAcc').count() == 1)
    m0 = await pg.evaluate("()=>window.__wd.human().money"); await pg.click('#dAcc')
    cf, m1 = await pg.evaluate("()=>[window.__wd.G.players[4].cease[0],window.__wd.human().money]")
    check('accepting proposal gives ceasefire + money', cf == 6 and m1 == m0 + 50, [cf, m0, m1])
    # --- biohazard disables an action button
    await pg.evaluate("()=>{const H=window.__wd.human();H.bio.actions=['production'];window.renderHUD();}")
    await pg.click('.abtn[data-a="production"]')
    check('contaminated action cannot be opened', await pg.locator('.menu').count() == 0)
    await pg.evaluate("()=>{window.__wd.human().bio.actions=[];window.renderHUD();}")
    # --- intel / report tabs + stock click
    await pg.click('.tab[data-t="log"]'); check('battle report tab', await pg.is_visible('#log'))
    await pg.click('.tab[data-t="intel"]'); check('intelligence tab', await pg.is_visible('#intel'))
    await pg.click('.stile[data-w="sol1"]'); check('stock slot opens production', await pg.locator('.menu .mh', has_text='PRODUCTION').count() == 1); await pg.click('#mCancel')
    # --- toggles
    await pg.click('#bSound'); check('sound toggle', 'mute' in await pg.inner_html('#bSound')); await pg.click('#bSound')
    await pg.evaluate("()=>{window.__wd.UI.speed=1;}")
    for _ in range(3): await pg.click('#bSpeed')
    check('speed toggle cycles', 'SKIP' in await pg.inner_text('#bSpeed'))
    await pg.screenshot(path=f'{OUT}/desktop_midgame.png')
    fxerr = await pg.evaluate("()=>window.__wd.FX.err||[]")
    check('no animation (FX) errors', not fxerr, fxerr[:3])
    check('no page/console errors (desktop)', not pg.errs, pg.errs[:5])
    await pg.close()

async def full_game(b, diff):
    pg = await newpage(b, viewport={'width': 1100, 'height': 800})
    await start(pg, diff, 2); await pg.evaluate("()=>{window.__wd.UI.speed=99;}")
    for t in range(250):
        if await pg.evaluate("()=>!!window.__wd.G.over"): break
        while await pg.locator('#dRej').count(): await pg.click('#dRej')
        await pg.evaluate("()=>{const H=window.__wd.human();H.desire=H.desire&&Object.keys(H.desire).length?H.desire:Object.fromEntries(Object.keys(H.stock).map(k=>[k,2]));H.primary=1;H.secondary=2;window.__wd.aiPlan(H);const q=H.actions.slice();if(q.reduce((s,a)=>s+(a.cost||0),0)>H.money)q[1]={type:'resources'};if(q[0].type===q[1].type)q[1]={type:'skip'};window.__wd.G.queue=q;window.renderHUD();}")
        t0 = await pg.evaluate("()=>window.__wd.G.turn")
        await pg.click('#confirm'); await pg.wait_for_function("()=>!window.__wd.UI.busy", timeout=60000)
        if not await pg.evaluate(f"()=>window.__wd.G.turn>{t0}||!!window.__wd.G.over"):
            check('turn advanced in full game', False, t0); break
    over = await pg.evaluate("()=>window.__wd.G.over")
    check(f'full game (difficulty {diff}) reaches an ending', over in ('win', 'lose'), [over, t])
    check(f'end screen shown (difficulty {diff})', await pg.locator('#eNew').count() == 1)
    await pg.screenshot(path=f'{OUT}/end_{diff}.png')
    await pg.click('#eNew'); check('new game from end screen', await pg.locator('#tStart').count() == 1)
    check(f'no errors in full game {diff}', not pg.errs, pg.errs[:5]); await pg.close()

async def mobile_suite(b, w, h, name):
    pg = await newpage(b, viewport={'width': w, 'height': h}, device_scale_factor=2, is_mobile=True, has_touch=True)
    await pg.tap('[data-o="3"]'); await pg.tap('#tStart'); await pg.wait_for_timeout(300)
    lay = await pg.evaluate("()=>({mob:document.body.classList.contains('mob'),sw:document.documentElement.scrollWidth,cw:document.documentElement.clientWidth,map:document.getElementById('map').getBoundingClientRect().width})")
    check(f'{name}: mobile layout on', lay['mob'], lay); check(f'{name}: no sideways scrolling', lay['sw'] <= lay['cw'] + 1, lay)
    check(f'{name}: map spans the width', lay['map'] >= w * 0.9, lay)
    await pg.evaluate(SANDBOX); await pg.evaluate(WAR(0, 1)); await pg.evaluate(PASSIVE); await pg.evaluate("()=>{window.__wd.UI.speed=4;window.__wd.human().stock.sol1=2;}")
    await pg.tap('.abtn[data-a="direct"]')
    box = await pg.evaluate("()=>{const r=document.querySelector('.menu').getBoundingClientRect();return [r.width,r.height]}")
    check(f'{name}: menus are full-screen', box[0] >= w - 2 and box[1] >= h - 2, box)
    await pg.tap('.wcard[data-w="sol1"]'); await pg.tap('#pickT'); await pg.wait_for_timeout(500)
    await pg.locator('.city.targetable').first.tap(); await pg.wait_for_timeout(200)
    check(f'{name}: tap-to-target works', await pg.evaluate("()=>window.__wd.UI.draft.city!=null"))
    await pg.tap('#mAccept'); await pg.tap('.abtn[data-a="resources"]'); await pg.tap('#mAccept')
    await pg.tap('#confirm'); await pg.wait_for_function("()=>!window.__wd.UI.busy", timeout=60000)
    check(f'{name}: turn resolves', await pg.evaluate("()=>window.__wd.G.turn") == 2)
    await pg.screenshot(path=f'{OUT}/{name}.png', full_page=True)
    check(f'{name}: no errors', not pg.errs, pg.errs[:5]); await pg.close()

async def sizes(b):
    for w, h in [(1920, 1080), (1024, 768), (800, 600)]:
        pg = await newpage(b, viewport={'width': w, 'height': h})
        mob = await pg.evaluate("()=>document.body.classList.contains('mob')")
        check(f'{w}x{h}: desktop console layout', not mob); await pg.close()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
        await desktop_suite(b)
        for d in (0, 1, 2): await full_game(b, d)
        await mobile_suite(b, 390, 844, 'phone_portrait'); await mobile_suite(b, 844, 390, 'phone_landscape'); await mobile_suite(b, 768, 1024, 'tablet_portrait')
        await sizes(b)
        await b.close()
    bad = [r for r in results if not r[1]]
    print(f'\ne2e: {len(results)-len(bad)} passed, {len(bad)} failed')
    sys.exit(1 if bad else 0)
asyncio.run(main())
