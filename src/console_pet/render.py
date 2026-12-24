"""Terminal rendering with truecolor half-blocks (pokemon-colorscripts style)."""
from __future__ import annotations
import sys
from .sprites import _rgb

RESET = "\x1b[0m"

def render_terminal(grid, scale: int = 1) -> str:
    lines = []
    h = len(grid); w = len(grid[0])
    for y in range(0, h, 2):
        parts = []
        for x in range(w):
            top = grid[y][x]
            bot = grid[y + 1][x] if y + 1 < h else None
            for _ in range(scale):
                if top is None and bot is None:
                    parts.append(RESET + " ")
                elif top is None:
                    r, g, b = _rgb(bot)
                    parts.append(f"{RESET}\x1b[38;2;{r};{g};{b}m▄")
                elif bot is None:
                    r, g, b = _rgb(top)
                    parts.append(f"{RESET}\x1b[38;2;{r};{g};{b}m▀")
                else:
                    tr, tg, tb = _rgb(top); br, bg_, bb = _rgb(bot)
                    parts.append(f"\x1b[38;2;{tr};{tg};{tb}m\x1b[48;2;{br};{bg_};{bb}m▀")
        parts.append(RESET)
        lines.append("".join(parts))
    return "\n".join(lines)

def print_sprite(grid, scale: int = 1, indent: str = ""):
    art = render_terminal(grid, scale)
    sys.stdout.write("\n".join(indent + l for l in art.split("\n")) + "\n")
