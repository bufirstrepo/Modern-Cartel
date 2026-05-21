# Drug Wars Global

A modernized worldwide multiplayer port of the classic 1984 Drug Wars game. 13 cities, 6 neighborhoods each, 20 drugs, 30 weapons across 6 tiers (including nuclear), steroid self-use system with organ damage, 4-tier heat system, and a master-server architecture with Trade Hall, War Zone, and Friend Room modes.

## Run & Operate

### Python game (primary)
- `cd drugwars && python -m pytest tests/ -v` — run full test suite (144 tests)
- `cd drugwars && python main.py` — launch the game (Stage 4+ only)
- Python 3.12, pygame-ce, platformdirs, pytest

### Node.js workspace (supporting infrastructure)
- `pnpm --filter @workspace/api-server run dev` — run the API server (port 5000)
- `pnpm run typecheck` — full typecheck across all packages
- `pnpm --filter @workspace/api-spec run codegen` — regenerate API hooks and Zod schemas

## Stack

- **Language:** Python 3.12
- **Rendering:** pygame-ce (Stage 4+)
- **Save system:** platformdirs (cross-platform save dirs)
- **Testing:** pytest + pytest-cov
- **Node workspace:** pnpm, Node.js 24, TypeScript 5.9, Express 5 (API server for future master server)

## Where things live

```
drugwars/
├── models.py           # All dataclasses (Weapon, Drug, City, RunState, PlayerProfile, ...)
├── data_loader.py      # Loads all 5 JSON files → typed dataclass instances + GameData container
├── game_state.py       # GameState: owns RunState + PlayerProfile, all mutation methods
├── main.py             # Entry point (Stage 4)
├── scene_manager.py    # Scene routing (Stage 4)
├── asset_loader.py     # Pygame image loader + colored-rect fallback (Stage 4)
├── server_client.py    # Master server connection + offline fallback (Stage Final)
├── data/               # 5 canonical JSON files (source of truth — do not edit in code)
│   ├── constants.json  # All tunable balance values
│   ├── cities.json     # 13 cities × 6 neighborhoods + travel routes
│   ├── weapons.json    # 30 weapons across 6 tiers
│   ├── drugs.json      # 20 drugs × 13 cities = 260 base prices
│   └── events.json     # 48 random/triggered event definitions
├── systems/            # Pure Python — zero pygame imports
│   ├── economy.py      # Pricing formula, bank interest, loan shark interest
│   ├── travel.py       # Travel cost formula, risk multiplier, intra-city events
│   ├── combat.py       # Hit roll, jam check, damage roll, escape roll
│   ├── heat.py         # 4-tier heat tracking and decay rules
│   ├── steroids.py     # Cycle mechanics, organ damage, buff/debuff
│   ├── labs.py         # Lab production + destruction (Stage 2 next)
│   ├── loan_shark.py   # Debt, interest, hit squads (Stage 2 next)
│   ├── corpse_loot.py  # War Zone dead body persistence (Stage 2 next)
│   └── server_sync.py  # T3 market sync + offline fallback (Stage Final)
├── scenes/             # All pygame interaction lives here (Stage 5+)
│   ├── menu.py
│   ├── character_select.py
│   ├── game.py         # Main city/neighborhood view
│   ├── travel.py
│   ├── encounter.py
│   ├── bank.py
│   ├── clinic.py
│   ├── lab.py
│   ├── game_over.py
│   └── server_lobby.py
├── assets/             # User-generated images (see ASSETS.md). Colored-rect fallback until populated.
└── tests/
    ├── test_data_loader.py   # Stage 1: 53 tests
    └── test_systems.py       # Stage 2: 91 tests
```

## Architecture decisions

- **Pure-Python rule:** `game_state.py` and everything in `systems/` MUST NOT import pygame. This keeps all game logic unit-testable without a display.
- **GameState is the only mutation point:** Scenes and systems never touch RunState/PlayerProfile fields directly — all changes go through `GameState` methods.
- **All balance values live in data/constants.json:** No magic numbers in code. Every tunable is a named constant pulled from the JSON.
- **Events are raw dicts:** The 48 events are heterogeneous enough that no single dataclass fits all subtypes. Systems parse the fields they need.
- **Asset loader has a colored-rect fallback:** Game runs end-to-end before any images exist. Images drop into `assets/` and replace fallback rectangles automatically.

## Product

- 13 real cities × 6 neighborhoods, worldwide drug arbitrage gameplay
- 20 tradeable drugs with 260 distinct base prices
- 30 weapons (Tier 1 melee → Tier 6 nuclear)
- 4-tier heat system (Local / FBI / Military / International)
- Steroid self-use system with cycle buffs and organ damage
- Lab manufacturing (regional specialties, destructible)
- Online multiplayer: Trade Hall, War Zone, Friend Room, Offline modes
- War Zone nukes trigger server wipe events

## Build stages

- ✅ **Stage 1: Foundation** — models, data loader, 53 tests passing
- ✅ **Stage 2: Core Systems** — economy, travel, combat, heat, steroids, 91 tests passing
- ✅ **Stage 3: GameState + Save/Load** — labs, loan_shark, corpse_loot, full save/load round-trip tests, 66 tests passing (210 total)
- ✅ **Stage 4: AssetLoader + Pygame Skeleton** — asset_loader.py (image load + colored-rect fallback, cache), scene_manager.py (headless-capable game loop, all 10 scenes registered), main.py (SDL dummy guard), 10 scene stubs satisfying Scene contract, 34 tests passing (244 total)
- ✅ **Stage 5: Scenes** — full buy/sell market loop (GameScene), portrait grid (CharacterSelectScene), route listing with costs (TravelScene), numeric-input bank (BankScene), city-aware clinic/hospital (ClinicScene), polished menu (MenuScene); 42 tests passing (286 total)
- ✅ **Stage Final: Master Server** — `server_sync.py` (T3 logic + cache I/O), `server_client.py` (HTTP + offline fallback, stdlib urllib), API server routes (`/api/market/t3`, `/api/market/trade`, `/api/profile/register`, `/api/zones`), GameState wired (`sync_t3()`, `_report_trade()`, `t3_cache`), GameScene passes `t3_cache` to `calculate_price`; 335 tests passing (49 new Stage Final tests)

## User preferences

- Python + Pygame stack per DESIGN.md §2 (not a web port)
- Design is locked in DESIGN.md v2.2 — do not invent mechanics
- User generates all images manually — code never calls image generation APIs
- Build one stage at a time with tests at each checkpoint

## Gotchas

- Run tests from `drugwars/` directory: `cd drugwars && python -m pytest tests/ -v`
- `game_state.py` and `systems/` must never import pygame — enforce with grep check
- All balance numbers come from `data/constants.json` — never hardcode them
- The 5 data JSON files are the user's balance tuning surface — do not modify them in code
- Kabul has no bank and no healing — it's a death zone (DESIGN.md §4.1)
- London MDMA/cocaine premiums are already baked into drugs.json base prices
- Travel routes are asymmetrically keyed in cities.json — use `GameData.route_key()` for lookups

## Pointers

- `DESIGN.md` — complete game design, 22 sections, all mechanics locked
- `ASSETS.md` — 239-asset image manifest, user generates images manually
- See the `pnpm-workspace` skill for Node.js workspace structure
