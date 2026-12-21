# World Dominion II

A turn-based world-domination strategy game for the browser, modelled closely on the classic Flash game **World Domination II** (YoudaGames, 2007). You lead one of up to five nations, choose **two actions per turn** from nine command menus, and try to wipe out the population of every rival nation with rockets, bioloads, spies, propaganda and diplomacy.

**Play:** open `index.html` in any modern browser. It is a single self-contained file with no server and no downloads. You can also enable GitHub Pages for this repository and open the published page.

![Desktop](docs/desktop.jpg)

<img src="docs/mobile.jpg" width="260" alt="Mobile layout">

## Features

- **Original game structure**: a command-console UI with the main panel (9 actions), an info panel, leader portraits with mood bars, the main screen with pop-up menus, first and second action tubes, CONFIRM, and a weapon stock panel.
- **Original rules and numbers**: income, starting money and population per difficulty, the 8-branch technology tree, weapon costs and kill ranges, 2-turn prepared attacks, interception odds, spy theft, propaganda, ceasefire diplomacy and the AI's action-scoring logic.
- **Realistic graphics**:
  - Procedurally painted satellite-style terrain with relief shading, forests, farmland, rivers, lakes and snow.
  - Aerial city sprites that grow with population and turn to ruins.
  - Rendered 3D-style leader portraits.
  - Particle battle effects: missiles with smoke trails, fireballs, mushroom clouds, toxic gas, interceptions, landing craft and firefights.
  - Drifting clouds and sun glints on the sea.
- **Illustrated icon set** across the whole interface.
- **Mobile and tablet layout**: on small screens the console reflows into a touch-friendly column with full-screen menus and tap-to-target.
- Synthesised sound effects, animation speed control (1x, 2x, 4x, skip), help screen, and Easy, Normal and Hard difficulty with 1–4 rival leaders.

## How to play

Each turn, pick two different actions, then press **CONFIRM**. All nations act at the same time.

| Action | What it does |
|---|---|
| Resources | Earn money (population ÷ 11 on Normal). This is your main income. |
| Production | Buy weapons (max 4 of each in stock). |
| Technology | Invent better rockets, warheads, bioloads, infantry, spies, aircraft and special carriers. |
| Mass Media | Raise your propaganda power (it decays every turn). |
| Direct Attack | Land soldiers, SEALs, tanks or special units, or send a spy to steal money, weapons and technology. |
| Prepared Attack | Takes 2 turns. Prepare a carrier (rocket, plane, submarine, aircraft carrier, space rocket), then launch it with a payload. |
| Defense | Activate Anti Rocket or Anti Air for this turn (stops about 8 in 9 matching attacks). |
| Propaganda | Make citizens of an enemy city defect to you. |
| Diplomacy | Offer or demand money for a 3, 6 or 10-turn ceasefire. |

You win when every rival nation's population is zero, and you lose when yours is.

## Project layout

```
index.html              the game (built, self-contained)
src/index.src.html      game source: HTML, CSS and JS
src/assets.js           generated art (data URIs), inlined at build time
tools/gen_portraits.py  renders the leader portraits (numpy)
tools/gen_assets.py     renders terrain, cities, sprites, clouds and smoke (numpy, OpenCV, cairo)
tools/build.py          inlines assets.js into the source and writes index.html
tests/rules.js          rule unit tests (jsdom)
tests/sim.js            60 full AI-vs-AI games across all difficulties
tests/ui.js             25 turns driven through the DOM
tests/e2e.py            browser end-to-end tests (Playwright and Chrome): every action and carrier, full games, mobile, tablet and desktop
```

### Build

```sh
python3 tools/build.py            # rebuild index.html after editing src/index.src.html
npm run assets                    # regenerate all art (needs numpy, opencv-python, scipy, pillow, cairocffi)
```

### Test

```sh
npm install                       # jsdom
npm test                          # rules + simulation + DOM tests
python3 tests/e2e.py              # browser tests (pip install playwright; set CHROME=/path/to/chrome)
```

## Credits

This is a fan-made tribute and is not affiliated with YoudaGames. It uses no original artwork, music or code. All graphics are generated procedurally by the scripts in `tools/`, and all leaders and nations are fictional. The game rules and numbers were modelled on the original's behaviour as documented by the open-source [WorldDomination2](https://github.com/Rifat-Rashid/WorldDomination2) reconstruction (Apache-2.0).
