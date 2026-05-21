# Drug Wars Global — Project Briefing for Coding Agents

**Purpose:** This document is the single onboarding page for any coding agent (Replit, Grok CLI, Claude Code, etc.) working on this project. Read this fully before writing or reviewing any code.

**For the user (Dino):** Paste this entire document into a new Replit/Grok session whenever you want it to start work or review existing work. It points to the canonical files and locks the guardrails.

-----

## 1. What This Project Is

A modernized desktop port of the classic 1984 game **Drug Wars**, built in **Python + Pygame**, packaged with **PyInstaller**. Linux first, Windows after.

The original Drug Wars was a 30-day text-based economic strategy game where you traveled NYC neighborhoods buying low and selling high. This modernization expands it to a worldwide multiplayer game with 13 cities, server-wipe nuclear endgames, and a steroid self-use system.

**Genre/tone:** Stylized economic strategy game. Neo-noir, systemic. Not realistic simulation, not satire, not educational.

-----

## 2. The Canonical Files

These are the **single source of truth**. Read them in this order. Never contradict them.

|File                 |Purpose                                                         |Lines|
|---------------------|----------------------------------------------------------------|-----|
|`DESIGN.md`          |Complete game design — mechanics, architecture, locked decisions|~1130|
|`ASSETS.md`          |Image manifest — filenames, folder structure, dimensions        |~660 |
|`data/constants.json`|All tunable balance values                                      |~110 |
|`data/cities.json`   |13 cities, neighborhoods, travel routes, healing facilities     |~370 |
|`data/weapons.json`  |30 weapons with full stats                                      |~310 |
|`data/drugs.json`    |20 drugs × 13 cities = 260 base prices                          |~290 |
|`data/events.json`   |48 random/triggered event definitions                           |~430 |

**If a question isn’t answered in these files, STOP AND ASK. Do not invent.**

-----

## 3. What the Game Looks Like (Mechanics Summary)

### The core loop

Player travels between 13 real cities buying drugs cheap in source cities and selling expensive in demand cities. The classic “buy low, sell high” of original Drug Wars, but worldwide.

### What makes it different from the 1984 game

1. **Unlimited-time runs** — no day clock; runs end on death, arrest, or server wipe
1. **Master server architecture** — players connect to a single global server with multiple modes
1. **13 cities** — NYC, LA, Miami, Mexico City, Tijuana, Medellín, London, Amsterdam, Lagos, Kabul, Manila, Bangkok, Hong Kong
1. **6 neighborhoods per city** — slum, market, port, nightlife, industrial, elite (each with price modifiers from -20% to +30%)
1. **Steroid self-use system** — the only drug in the game with a self-use mechanic (cycles, organ damage, clean vs dirty gear, peptide clinics for healing)
1. **Four-tier heat system** — Local, FBI, Military, International (all track independently, only Local decays)
1. **30-weapon ladder** — Tier 1 melee through Tier 6 nuclear (nukes trigger server wipes)
1. **Buy-back insurance** — $1M cost, respawn at $250K + $500K debt on next death
1. **Dead body loot in War Zones** — corpses persist 30 days, searchable by other players
1. **Lab manufacturing** — late-game economic upgrade, region-specific specialties

### Server modes (player picks at login)

|Mode            |What works                                                                        |Player cap        |
|----------------|----------------------------------------------------------------------------------|------------------|
|**Trade Hall**  |All economy, banking, drug trading between players. **PvP hard-disabled in code.**|Global instance   |
|**War Zone**    |Trade Hall mechanics + PvP combat + nuclear weapons + corpse loot                 |16 per zone       |
|**Friend Room** |Privately hosted Trade or War zone                                                |4-16 (host choice)|
|**Offline Mode**|Solo, no multiplayer features, full single-player                                 |1                 |

### What persists across death vs what wipes

**Persistent (PlayerProfile.json):**

- Player ID, name, portrait choice
- Total lifetime earnings (cumulative)
- Nuclear badges (server wipe wins)
- Run count
- Buy-back insurance status

**Wiped on death (RunState.json):**

- Cash, bank, debt, inventory, weapons, labs, heat, organ health, steroid cycle, reputation

**Meta starting state on new run:**

- $5,000 cash
- $5,000 debt to loan shark
- Player’s choice of Tier 1 melee weapon (bat, knife, or knuckles)
- Empty inventory
- Full organ health
- Starting city: NYC, LA, or Miami (player picks)

-----

## 4. Architecture Overview

```
drugwars/
├── main.py                    # entry point
├── game_state.py              # PURE PYTHON — no pygame
├── scene_manager.py           # scene routing
├── asset_loader.py            # image loading + colored-rect fallback
├── server_client.py           # master server connection
├── scenes/                    # all pygame interaction lives here
│   ├── menu.py
│   ├── server_lobby.py
│   ├── character_select.py
│   ├── game.py
│   ├── travel.py
│   ├── encounter.py
│   ├── lab.py
│   ├── clinic.py
│   ├── bank.py
│   └── game_over.py
├── systems/                   # PURE PYTHON — no pygame
│   ├── economy.py             # T3 pricing
│   ├── heat.py                # 4-tier tracking
│   ├── steroids.py            # cycles + organ damage
│   ├── combat.py              # hit/jam/damage rolls
│   ├── labs.py                # production + destruction
│   ├── loan_shark.py          # interest + hit squads
│   ├── corpse_loot.py         # War Zone persistence
│   ├── travel.py              # cost formula + pathfinding
│   └── server_sync.py         # T3 sync + offline fallback
├── data/                      # JSON files (already exist)
│   ├── constants.json
│   ├── cities.json
│   ├── weapons.json
│   ├── drugs.json
│   └── events.json
├── assets/                    # generated by user manually
│   └── (folder structure in ASSETS.md §3)
├── tests/
│   └── test_*.py
└── requirements.txt
```

### The pure-Python rule

**`game_state.py` and everything in `systems/` MUST NOT import pygame.** These modules are pure Python so they can be unit-tested without a display. Pygame imports live only in `main.py`, `scene_manager.py`, `asset_loader.py`, and the `scenes/` directory.

-----

## 5. Build Order (Stages With Checkpoints)

Build the project in these stages. **Do not skip ahead. Each stage must work before the next.**

### Stage 1: Foundation (Pure Python, Testable)

Build:

- Dataclasses for `PlayerProfile`, `RunState`, `Weapon`, `Drug`, `City`, `Neighborhood`, `Event` (from DESIGN.md §3 and §7.1)
- A data loader that reads all 5 JSON files and instantiates the dataclasses
- Tests that verify all 260 drug prices, all 30 weapons, all 13 cities load correctly

**Checkpoint:** Run a script that loads everything and prints “13 cities loaded, 30 weapons loaded, 260 prices loaded, 48 events loaded, all constants loaded.” No pygame needed yet.

### Stage 2: Core Systems (Pure Python, Testable)

Build:

- `systems/economy.py` — implement the pricing formula from DESIGN.md §10.1 (base × neighborhood × volatility × event × T3)
- `systems/travel.py` — implement the travel cost formula from §22.1 (base × risk_multiplier × fluctuation)
- `systems/combat.py` — implement hit roll, jam check, damage roll from §11
- `systems/heat.py` — heat tracking and decay
- `systems/steroids.py` — cycle mechanics from §6.3

Tests for every method that mutates state.

**Checkpoint:** Write a script that simulates “buy 10 units of heroin in Kabul market, travel to LA elite, sell.” Expected output: ~16× markup before risk premium, ~10× markup after. Verify combat math with a simulated encounter.

### Stage 3: GameState + Save/Load

Build:

- `game_state.py` with all methods that operate on the state (buy_drug, sell_drug, travel_to, take_damage, start_cycle, etc.)
- Save/load to JSON using `platformdirs` for cross-platform paths
- Tests for every state transition

**Checkpoint:** Save a run state, exit, load it back, verify identity.

### Stage 4: AssetLoader + Pygame Skeleton

Build:

- `asset_loader.py` with the colored-rect fallback (per DESIGN.md §2.1)
- `main.py` that opens a pygame window
- `scene_manager.py` skeleton
- One placeholder scene (just a colored rectangle)

**Checkpoint:** Run `python main.py`. A window opens. No crashes.

### Stage 5: One Scene Fully Wired

Build the simplest scene end-to-end: `MenuScene`. Should:

- Display title
- Show buttons: New Game, Continue, Settings, Quit
- New Game transitions to `CharacterSelectScene`
- Quit exits cleanly

**Checkpoint:** Menu is clickable and transitions work.

### Stage 6+: Build Remaining Scenes One at a Time

Order recommendation:

1. `CharacterSelectScene` (pick portrait, starter city, starter weapon)
1. `GameScene` (main city/neighborhood view, buy/sell)
1. `TravelScene` (with pre-travel confirmation showing exact cost per §22.1)
1. `EncounterScene` (combat, search-area action)
1. `BankScene` (deposits, withdrawals, loan shark, buy-back insurance)
1. `ClinicScene` (peptide clinic and hospital healing)
1. `LabScene`
1. `GameOverScene`
1. `ServerLobbyScene` (last — multiplayer is the most complex piece)

**Each scene gets its own checkpoint.** Don’t move on until the previous scene is verified.

### Stage Final: Master Server

The master server is a **separate piece of software** that runs on a backend (VPS, cloud instance). It tracks:

- All player profiles
- T3 market data per drug per city (updates every 5 min)
- Active War Zones and member lists
- Corpse loot
- Nuclear countdowns
- Friend Room registrations

The game client must implement **offline fallback** — if the master server is unreachable, the game runs in offline single-player mode and syncs profile data on reconnect.

-----

## 6. Hard Rules — Do Not Violate

### Do not invent mechanics

If something isn’t defined in DESIGN.md, stop and ask. Specifically:

- Don’t add weapon condition/degradation (rejected, see §11.5)
- Don’t add cutting agents, contamination tiers, or new drug subsystems
- Don’t add new currency types
- Don’t add new heat tiers
- Don’t add NPC types not in events.json

### Do not generate images

Image creation is the user’s job. Code only loads files from `assets/` by filename. **Never call an image generation API.** Never write a Stable Diffusion script. The colored-rect fallback handles missing images.

### Do not enforce visual style

ASSETS.md §0 explicitly says: code-writing sessions must not enforce visual consistency through prompts, validation, or “on-model” checks. The user has full creative authority over images. Subject descriptions in ASSETS.md are reference notes for the user, not prompts to enforce.

### Do not break the pure-Python rule

`game_state.py` and everything in `systems/` must work without pygame. This is non-negotiable — it’s what makes unit testing possible.

### Do not skip tests

Every state-mutating method needs a test. Every pure-Python systems module needs tests. Aim for >80% coverage on `game_state.py` and `systems/`.

### Do not change locked terminology

DESIGN.md §18 has a glossary. “Heat” is heat (not wanted/notoriety/suspicion). “Cycle” is a steroid usage period. “Stack” is multiple compounds. Use the exact terms.

-----

## 7. Stop and Ask If

These conditions require pausing and asking the user before proceeding:

- A requested change would contradict any locked decision in DESIGN.md
- A spec is ambiguous and you’d need to guess
- A feature implies a mechanic not defined in DESIGN.md or events.json
- You’re considering adding a dependency not in `requirements.txt` already
- You’d need to modify any of the 5 data files (these are the user’s balance tuning)
- A test is failing and the root cause is unclear

Better to slow down and ask than to ship code that contradicts the design.

-----

## 8. Code Style

- **PEP 8** throughout
- **Type hints on every function signature** (parameters and return types)
- **Docstrings on every public method** (class methods, module-level functions)
- **No magic numbers** — pull from `data/constants.json` or define as module-level constants with names
- **No global mutable state** — pass `GameState` references through methods
- **Tests** — pytest, in `tests/` directory, one test file per module

### Example of good vs bad

**Bad:**

```python
def buy(state, drug, qty):
    cost = drug.price * qty * 1.30
    state.cash -= cost
    state.inv[drug.name] += qty
```

**Good:**

```python
def buy_drug(state: RunState, drug_id: str, neighborhood: str, quantity: int) -> bool:
    """
    Attempt to buy `quantity` units of `drug_id` in the current city's `neighborhood`.

    Returns True on success, False if insufficient cash or inventory capacity.
    Mutates `state.cash` and `state.inventory` on success.
    """
    price = calculate_drug_price(state, drug_id, neighborhood)
    total_cost = price * quantity
    if state.cash < total_cost:
        return False
    if not _has_inventory_space(state, quantity):
        return False
    state.cash -= total_cost
    state.inventory[drug_id] = state.inventory.get(drug_id, 0) + quantity
    return True
```

-----

## 9. How to Review Code Written by Another Agent

If the user asks you to review code that another agent (e.g., Grok) wrote, check:

1. **Does it match the locked design?** Cross-reference every mechanic against DESIGN.md. Flag anything that contradicts.
1. **Are pure-Python modules actually pure?** `grep -r "import pygame" systems/ game_state.py` should return nothing.
1. **Are there tests?** State-mutating code without tests is a red flag.
1. **Are filenames in `assets/` references matching ASSETS.md?** No invented paths.
1. **Are numbers pulled from `data/constants.json`?** Hardcoded balance values are a smell.
1. **Did the agent invent a mechanic?** Check every system for things not in DESIGN.md.
1. **Does the code respect terminology from §18?** “Notoriety” instead of “Heat” is a sign of a sloppy agent.
1. **Are there any image-generation calls?** There must not be any.
1. **Does the asset loader have the colored-rect fallback?** If not, the game will crash on missing images.

Report findings honestly. Don’t approve broken code to keep the user happy.

-----

## 10. What’s Already Done

The user has already completed the entire design phase:

- ✅ DESIGN.md v2.2 — 22 sections, all gameplay/systems/architecture locked
- ✅ ASSETS.md v1.3 — 239-asset manifest with user-directed visual style
- ✅ data/constants.json — all balance values
- ✅ data/cities.json — 13 cities with full data
- ✅ data/weapons.json — all 30 weapons
- ✅ data/drugs.json — 260 price cells with verified arbitrage spreads
- ✅ data/events.json — 48 events defined

**The user is generating images manually** in parallel with code work. Images may not exist yet — the colored-rect fallback handles this.

The user has not yet:

- Written any production code
- Generated any images
- Set up the master server
- Created the Replit/dev environment

That’s what’s next.

-----

## 11. Summary for a Coding Agent Reading This

You are working on a Python+Pygame port of Drug Wars with worldwide multiplayer. The user has fully designed the game in DESIGN.md and 5 data files. Your job is to build the code that brings it to life, **one stage at a time, with tests at each checkpoint**, never inventing mechanics, never generating images, never enforcing visual style. If something is unclear, ask. The design is locked. Build.

-----

## 12. Version

- **v1.0** — Initial briefing. Matches DESIGN.md v2.2, ASSETS.md v1.3.