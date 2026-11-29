# Tabiya ♟️

A full chess engine, bot, and GUI — built from scratch in Python.

**تعبية (tabiya)** — an Arabic term (originally "battle formation") adopted into chess to describe a
standard, well-studied opening position: the point where memorized theory ends and real,
original play begins. That's the spirit of this project — everything here (move generation,
rules, the bot, the UI) was built piece by piece, from first principles, rather than wrapped
around an existing chess library.

## Features

- **Full legal move generation** — every piece, with proper king-safety filtering (no moving
  into or staying in check).
- **All the special rules**: castling (both sides, correctly revoked if the king/rook moves *or*
  if the rook gets captured), en passant, and pawn promotion (with an in-game piece picker).
- **Game-ending detection**: checkmate, stalemate, and the 50-move rule.
- **Multi-step undo/redo**, fully correct through castling and en passant.
- **A chess bot** — minimax search with alpha-beta pruning, MVV-LVA move ordering, and a
  PeSTO-style tapered evaluation (separate midgame/endgame piece-square tables, blended by a
  live game-phase estimate so the bot's positional priorities shift naturally as pieces come off
  the board).
- **A complete pygame UI** — start menu (2-player or vs. bot), move highlighting, a live
  evaluation bar, pause menu, and dedicated end-of-game screens for checkmate, stalemate, and
  draws.

## Setup

```bash
# 1. Create a virtual environment
python -m venv .venv

# 2. Activate it
.venv\Scripts\activate.bat     # Command Prompt
.venv\Scripts\Activate.ps1     # PowerShell
source .venv/bin/activate      # macOS/Linux

# 3. Install dependencies
pip install pygame
```

## Running the game

```bash
python -m Game_loop.main
```

## Building the Windows executable

Install the build dependency into the existing virtual environment, then run the build script:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\build_windows.ps1
```

The standalone executable is written to `dist\Tabiya.exe`. It bundles Python, Pygame, and all
image assets, so it can be copied to another Windows machine without installing Python.

## Controls

| Input | Action |
|---|---|
| Left click | Select a piece / make a move |
| ← / → | Undo / redo the last move |
| `P`, `Esc`, or `Pause` | Pause / resume |

## Project structure

```
Chess/
├── Engine/
│   ├── chess_engine.py      # Board state, move generation/validation, rules, evaluation
│   ├── chess_bot.py         # Minimax + alpha-beta search, the bot itself
│   └── resources.py         # Raw piece-square table data
├── Front_end/
│   ├── Assets/              # Pieces imgaes to be shown on board
│   └── board.py             # Pygame rendering + mouse-to-square translation
├── Game_loop/
│   └── main.py              # Game loop, menu, and the Manager tying it all together
└── Assets/                  # Background art
└── Readme.md
└── To_do.md
```

## How the bot works, briefly

The bot searches with **minimax + alpha-beta pruning** (default depth 5, tunable), ordering
moves so captures are considered before quiet moves — meaningfully improving how much of the
tree pruning can skip. Each position is scored with a **tapered evaluation**: material +
positional (piece-square table) bonuses are computed separately for a "middlegame" and
"endgame" version of the board, then blended based on how much material remains — so, for
example, king safety near the edges matters in the middlegame but activity matters more once
the board has emptied out. Search happens on a cloned copy of the live game state (`Engine.clone()`),
so the bot can freely explore and backtrack without any risk of corrupting the actual game in
progress.

## Known limitations (planned for future versions)

- **Draw detection is partial** — the 50-move rule works; draw by repetition and by insufficient
  material are not yet implemented (the UI already has screens ready for both, waiting on the
  engine-side detection).
- **No quiescence search yet** — the bot occasionally misjudges a tactical exchange that happens
  to fall right on its search horizon. A known, well-understood limitation of fixed-depth
  minimax; a natural next step.
- **Board representation is a plain 2D Python list**, not bitboards — plenty fast for
  hobby-strength play at the depths currently used, but not built for raw performance yet (see
  roadmap).

## Roadmap

- **v2.0** — Board representation moves to NumPy arrays.
- **v3.0** — Full switch to bitboards.
- **v4.0** — Engine core rewritten in C/C++.
- *(sometime along the way)* — UI rewritten in HTML/CSS/JS, moving off pygame.

## Acknowledgments

The piece-square tables used for evaluation are the tuned values from **PeSTO's Evaluation
Function** (originally from the Rofchade project), a well-known open reference used across many
hobby chess engines.

Some menu background images were sourced from [wallhaven.cc](https://wallhaven.cc) and belong
to their original creators. No copyright is claimed over them. If you are the owner of one of
these images and would like it removed, please contact [📧](husnaindevofficial@gmail.com) and it will be
taken down promptly.
