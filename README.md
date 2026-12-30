# Escape the Fire

A Pygame maze for comparing A*, greedy best-first search and BFS while fire spreads through it. Watch each algorithm run, or try to escape by hand.

![BFS, greedy search and A* running the same maze, followed by the comparison](demo.gif)

## How the algorithms compare

Averages over the same 100 mazes:

| | A* | Greedy | BFS |
|---|---|---|---|
| Escaped the fire | **63%** | 17% | 19% |
| Cells searched for the first route | 63 | **51** | 316 |
| Length of the first route | **38.0 steps** | 43.1 steps | **38.0 steps** |

- **A\*** finds a shortest route while searching far fewer cells than BFS. It is also the only one that plans again when fire blocks its way, which is why it escapes most often.
- **Greedy** searches the fewest cells, but its routes are often longer.
- **BFS** always finds a shortest route, but searches most of the maze to do it.

The game shows these results under **100 mazes**, along with search times on your computer.

## A fair comparison

After each round, the game compares all three algorithms on the maze you just played.

![Comparison of the three algorithms on one maze](comparison.png)

Every algorithm gets the same walls, the same first fires and the same random rolls for how the fire spreads.

## Play

You need Python 3.8 or newer.

```bash
git clone https://github.com/MohanadEladl/Fire-Escape-Game.git
cd Fire-Escape-Game
pip install pygame
python fire.py
```

Move with the arrow keys, or click **A\***, **Greedy** or **BFS**. Clicking an algorithm restarts the same maze, and **Restart** makes a new one.
