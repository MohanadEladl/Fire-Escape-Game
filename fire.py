"""Escape the Fire: compare A*, greedy search and BFS in a burning maze."""
import heapq
import os
import random
import sys
import time
from collections import deque

import pygame

WINDOW_WIDTH, WINDOW_HEIGHT = 900, 800
GRID_SIZE = 20
CELL_SIZE = 32
TOP_BAR = 80
MARGIN_LEFT = (WINDOW_WIDTH - GRID_SIZE * CELL_SIZE) // 2
MARGIN_TOP = TOP_BAR

FPS = 30
STEP_SECONDS = 0.20         # one automatic step
FIRE_EVERY = 6              # the fire spreads every 6 steps (1.2 seconds)
FIRE_SPREAD_PROB = 0.22
WALL_PROB = 0.18
AVERAGE_MAZES = 100

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
BRICK = (205, 92, 92)
GRAY = (110, 110, 110)
LIGHT = (225, 225, 225)
BLUE = (0, 0, 200)
SEARCHED = (196, 220, 250)
GREEN = (0, 200, 0)
DARK_GREEN = (0, 130, 40)
RED = (200, 30, 30)
FIRE_COLOR = (255, 100, 0)
BUTTON_BG = (230, 230, 230)
BUTTON_BORDER = (100, 100, 100)
GOLD = (212, 175, 55)

ALGORITHMS = ("A*", "Greedy", "BFS")
START, GOAL = (0, 0), (GRID_SIZE - 1, GRID_SIZE - 1)
DIRECTIONS = ((1, 0), (-1, 0), (0, 1), (0, -1))
HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- search

def manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def neighbors(cell):
    for dx, dy in DIRECTIONS:
        x, y = cell[0] + dx, cell[1] + dy
        if 0 <= x < GRID_SIZE and 0 <= y < GRID_SIZE:
            yield (x, y)


def bfs(start, blocked):
    queue, parent, expanded = deque([start]), {start: None}, []
    while queue:
        cur = queue.popleft()
        expanded.append(cur)
        if cur == GOAL:
            break
        for nb in neighbors(cur):
            if nb not in parent and nb not in blocked:
                parent[nb] = cur
                queue.append(nb)
    return parent, expanded


def greedy(start, blocked):
    heap, parent, expanded = [(manhattan(start, GOAL), start)], {start: None}, []
    while heap:
        _, cur = heapq.heappop(heap)
        expanded.append(cur)
        if cur == GOAL:
            break
        for nb in neighbors(cur):
            if nb not in parent and nb not in blocked:
                parent[nb] = cur
                heapq.heappush(heap, (manhattan(nb, GOAL), nb))
    return parent, expanded


def a_star(start, blocked):
    h = manhattan(start, GOAL)
    heap, parent, expanded = [(h, h, start)], {start: None}, []
    g_score, closed = {start: 0}, set()
    while heap:
        _, _, cur = heapq.heappop(heap)     # equal totals: nearest to the goal first
        if cur in closed:
            continue
        closed.add(cur)
        expanded.append(cur)
        if cur == GOAL:
            break
        for nb in neighbors(cur):
            g = g_score[cur] + 1
            if nb not in blocked and g < g_score.get(nb, float("inf")):
                g_score[nb] = g
                parent[nb] = cur
                h = manhattan(nb, GOAL)
                heapq.heappush(heap, (g + h, h, nb))
    return parent, expanded


SEARCH = {"A*": a_star, "Greedy": greedy, "BFS": bfs}


def find_route(name, start, blocked):
    """Return (route or None, expanded cells, seconds). Time is the median of 5 runs."""
    times = []
    for _ in range(5):
        began = time.perf_counter()
        parent, expanded = SEARCH[name](start, blocked)
        times.append(time.perf_counter() - began)
    route = None
    if GOAL in parent:
        route, cell = [], GOAL
        while cell != start:
            route.append(cell)
            cell = parent[cell]
        route.reverse()
    return route, expanded, sorted(times)[2]


# ---------------------------------------------------------------- game rules

class Maze:
    """Walls, first fires and the fire's dice rolls, all fixed by one seed."""

    def __init__(self, seed):
        self.seed = seed
        self._rolls = {}
        rng = random.Random(seed)
        cells = [(x, y) for y in range(GRID_SIZE) for x in range(GRID_SIZE)]
        while True:
            self.walls = {c for c in cells if c[0] != c[1] and rng.random() < WALL_PROB}
            free = [c for c in cells if c not in self.walls and c not in (START, GOAL)]
            self.first_fires = set(rng.sample(free, int(GRID_SIZE ** 2 * 0.03)))
            if GOAL in bfs(START, self.walls | self.first_fires)[0]:
                return

    def rolls(self, turn):
        """The same dice for every run, so each algorithm meets the same fire."""
        if turn not in self._rolls:
            rng = random.Random(self.seed * 100003 + turn)
            self._rolls[turn] = [rng.random() for _ in range(GRID_SIZE ** 2 * 4)]
        return self._rolls[turn]


class Run:
    """One attempt at a maze, by an algorithm or by hand (name=None)."""

    def __init__(self, maze, name=None):
        self.maze, self.name = maze, name
        self.fires = set(maze.first_fires)
        self.player = START
        self.trail = [START]
        self.steps = self.ticks = self.fire_turns = 0
        self.route, self.route_index = [], 0
        self.order = []             # cells in the order they were searched
        self.first_route = self.first_searched = self.first_seconds = 0
        self.searched = self.replans = 0
        self.seconds = 0.0
        self.outcome = None         # Escaped, Blocked, Trapped or Burned
        if name:
            self.plan()
            self.first_route = len(self.route)
            self.first_searched, self.first_seconds = self.searched, self.seconds

    @property
    def blocked(self):
        return self.maze.walls | self.fires

    @property
    def remaining(self):
        return self.route[self.route_index:]

    def plan(self):
        route, expanded, seconds = find_route(self.name, self.player, self.blocked)
        self.route, self.route_index = route or [], 0
        self.order += expanded
        self.searched += len(expanded)
        self.seconds += seconds
        return route is not None

    def move(self, cell):
        self.player = cell
        self.trail.append(cell)
        self.steps += 1
        if cell in self.fires:
            self.outcome = "Burned"
        elif cell == GOAL:
            self.outcome = "Escaped"

    def tick(self):
        """Advance one 0.2 second step."""
        if self.outcome:
            return
        self.ticks += 1
        if self.name:
            if self.remaining[0] in self.fires:
                if self.name != "A*":
                    self.outcome = "Blocked"
                    return
                self.replans += 1
                if not self.plan():
                    self.outcome = "Trapped"
                    return
            self.route_index += 1
            self.move(self.route[self.route_index - 1])
        if not self.outcome and self.ticks % FIRE_EVERY == 0:
            self.spread_fire()

    def spread_fire(self):
        rolls = self.maze.rolls(self.fire_turns)
        self.fire_turns += 1
        caught = set()
        for x, y in self.fires:
            for i, (dx, dy) in enumerate(DIRECTIONS):
                cell = (x + dx, y + dy)
                if (0 <= cell[0] < GRID_SIZE and 0 <= cell[1] < GRID_SIZE
                        and cell not in self.maze.walls and cell not in (self.player, GOAL)
                        and rolls[(y * GRID_SIZE + x) * 4 + i] < FIRE_SPREAD_PROB):
                    caught.add(cell)
        self.fires |= caught
        if not self.name and GOAL not in bfs(self.player, self.blocked)[0]:
            self.outcome = "Trapped"

    def finish(self):
        while not self.outcome:
            self.tick()
        return self


def compare(maze):
    return {name: Run(maze, name).finish() for name in ALGORITHMS}


def averages(count=AVERAGE_MAZES):
    """Average each algorithm over the same set of mazes."""
    runs = {name: [] for name in ALGORITHMS}
    for seed in range(count):
        for name, run in compare(Maze(seed)).items():
            runs[name].append(run)

    def mean(name, value):
        return sum(value(r) for r in runs[name]) / count

    return {name: {
        "escaped": mean(name, lambda r: 100 * (r.outcome == "Escaped")),
        "searched": mean(name, lambda r: r.first_searched),
        "route": mean(name, lambda r: r.first_route),
        "ms": mean(name, lambda r: r.first_seconds * 1000),
    } for name in ALGORITHMS}


def takeaway(results):
    """Say in words how the opening plans differ."""
    a, g, b = (results[n] for n in ALGORITHMS)
    extra = g.first_route - a.first_route
    if extra:
        greedy_note = f"Greedy's first route was {extra} steps longer than the shortest."
    else:
        greedy_note = "Greedy also found a shortest route this time."
    return (f"To plan the first route, A* searched {a.first_searched} cells, "
            f"Greedy {g.first_searched} and BFS {b.first_searched}.", greedy_note)


# ---------------------------------------------------------------- screens

class EscapeTheFire:
    def __init__(self, seed=None):
        pygame.init()
        pygame.display.set_caption("Escape the Fire")
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 26)
        self.big_font = pygame.font.Font(None, 42)
        self.small_font = pygame.font.Font(None, 22)
        self.player_img = self.load_and_scale("Player.png", (CELL_SIZE, CELL_SIZE))
        self.back_img = self.load_and_scale("BackButton.jpeg", (36, 36))
        self.fire_img = self.load_and_scale("fire.png", (CELL_SIZE, CELL_SIZE))
        self.average_stats = None
        self.buttons = []
        self.mode = "menu"
        self.new_maze(seed)

    @staticmethod
    def load_and_scale(name, size):
        try:
            image = pygame.image.load(os.path.join(HERE, name)).convert_alpha()
            return pygame.transform.scale(image, size)
        except (pygame.error, FileNotFoundError):
            return None

    def new_maze(self, seed=None):
        self.maze = Maze(random.randrange(10 ** 9) if seed is None else seed)
        self.results = compare(self.maze)
        self.reset_run()

    def reset_run(self, name=None):
        self.run_state = Run(self.maze, name)
        self.started = bool(name)
        self.took_over = None
        self.elapsed = 0.0
        self.step_timer = STEP_SECONDS if name else 0.0
        self.end_pause = 0.0

    # ---------- actions ----------

    def play(self):
        self.new_maze()
        self.mode = "playing"

    def same_maze(self):
        self.reset_run()
        self.mode = "playing"

    def show(self, mode):
        self.mode = mode

    def show_averages(self):
        if self.average_stats is None:
            self.average_stats = averages()
        self.mode = "averages"

    @staticmethod
    def quit():
        pygame.quit()
        sys.exit()

    def move_player(self, dx, dy):
        run = self.run_state
        cell = (run.player[0] + dx, run.player[1] + dy)
        if run.outcome or cell not in neighbors(run.player) or cell in self.maze.walls:
            return
        if run.name:                    # take over from the algorithm
            self.took_over = run.name
            run.name, run.route, run.order = None, [], []
        self.started = True
        run.move(cell)

    def handle(self, event):
        if event.type == pygame.QUIT:
            self.quit()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for rect, action in self.buttons:
                if rect.collidepoint(event.pos):
                    action()
                    break
        elif event.type == pygame.KEYDOWN and self.mode == "playing":
            move = {pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1),
                    pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0)}.get(event.key)
            if move:
                self.move_player(*move)

    def update(self, dt):
        if self.mode != "playing" or not self.started:
            return
        if self.run_state.outcome:
            self.end_pause += dt
            if self.end_pause > 0.8:
                self.mode = "result"
            return
        self.elapsed += dt
        self.step_timer += dt
        while self.step_timer >= STEP_SECONDS and not self.run_state.outcome:
            self.step_timer -= STEP_SECONDS
            self.run_state.tick()
        if self.run_state.name and self.run_state.outcome:
            self.elapsed = self.run_state.ticks * STEP_SECONDS

    # ---------- drawing helpers ----------

    def text(self, value, x, y, color=BLACK, font=None, align="left"):
        image = (font or self.font).render(value, True, color)
        if align == "center":
            x -= image.get_width() // 2
        elif align == "right":
            x -= image.get_width()
        self.screen.blit(image, (x, y))

    def button(self, label, x, y, w, h, action, selected=False, icon=None):
        rect = pygame.Rect(x, y, w, h)
        pygame.draw.rect(self.screen, BUTTON_BG, rect, border_radius=6)
        pygame.draw.rect(self.screen, BUTTON_BORDER, rect, 2, border_radius=6)
        if selected:
            pygame.draw.rect(self.screen, GOLD, rect, 3, border_radius=6)
        image = self.font.render(label, True, BLACK)
        spot = image.get_rect(center=rect.center)
        if icon:
            self.screen.blit(icon, (x + 8, y + (h - icon.get_height()) // 2))
            spot.x += 18
        self.screen.blit(image, spot)
        self.buttons.append((rect, action))

    # ---------- playing ----------

    def draw_ui_top(self):
        pygame.draw.rect(self.screen, BUTTON_BG, (0, 0, WINDOW_WIDTH, TOP_BAR))
        self.text("Escape the Fire", 20, 12, font=self.big_font)
        actions = [(n, lambda n=n: self.reset_run(n)) for n in ALGORITHMS]
        actions += [("Restart", self.play), ("Menu", lambda: self.show("menu"))]
        for i, (label, action) in enumerate(actions):
            self.button(label, 20 + i * 114, 44, 96, 34, action,
                        selected=label == self.run_state.name)
        self.text(f"Steps: {self.run_state.steps}   Time: {self.elapsed:.1f}s",
                  WINDOW_WIDTH - 20, 12, align="right")

    def draw_grid(self):
        run = self.run_state
        shown = int(len(run.order) * min(1, self.elapsed / 0.6))
        searched = set(run.order[:shown])
        for y in range(GRID_SIZE):
            for x in range(GRID_SIZE):
                cell = (x, y)
                rect = pygame.Rect(MARGIN_LEFT + x * CELL_SIZE, MARGIN_TOP + y * CELL_SIZE,
                                   CELL_SIZE, CELL_SIZE)
                color = BRICK if cell in self.maze.walls else SEARCHED if cell in searched else WHITE
                pygame.draw.rect(self.screen, color, rect)
                if cell in run.fires:
                    if self.fire_img:
                        self.screen.blit(self.fire_img, rect)
                    else:
                        pygame.draw.rect(self.screen, FIRE_COLOR, rect)
                if cell == GOAL:
                    pygame.draw.rect(self.screen, GREEN, rect.inflate(-6, -6))
                if cell == run.player:
                    if self.player_img:
                        self.screen.blit(self.player_img, rect)
                    else:
                        pygame.draw.rect(self.screen, BLUE, rect.inflate(-6, -6))
                pygame.draw.rect(self.screen, BLACK, rect, 1)
        self.draw_path_arrows()

    def draw_path_arrows(self):
        prev, size = self.run_state.player, CELL_SIZE // 3
        for cell in self.run_state.remaining:
            dx, dy = cell[0] - prev[0], cell[1] - prev[1]
            cx = MARGIN_LEFT + cell[0] * CELL_SIZE + CELL_SIZE // 2
            cy = MARGIN_TOP + cell[1] * CELL_SIZE + CELL_SIZE // 2
            pygame.draw.polygon(self.screen, BLACK, [
                (cx + dx * size, cy + dy * size),
                (cx - dx * size + dy * size, cy - dy * size + dx * size),
                (cx - dx * size - dy * size, cy - dy * size - dx * size)])
            prev = cell

    def draw_live_stats(self):
        """First plan of each algorithm, under the maze."""
        for i, name in enumerate(ALGORITHMS):
            run, x = self.results[name], MARGIN_LEFT + i * 218
            rect = pygame.Rect(x, 730, 204, 60)
            pygame.draw.rect(self.screen, (246, 246, 246), rect, border_radius=6)
            chosen = name == self.run_state.name
            pygame.draw.rect(self.screen, GOLD if chosen else BUTTON_BORDER, rect,
                             3 if chosen else 1, border_radius=6)
            self.text(name, x + 12, 738)
            self.text(f"Route {run.first_route}   Searched {run.first_searched}", x + 12, 764,
                      GRAY, self.small_font)

    # ---------- comparison ----------

    def draw_overlay(self, title):
        dim = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        self.screen.blit(dim, (0, 0))
        self.buttons = []
        panel = pygame.Rect(30, 24, WINDOW_WIDTH - 60, WINDOW_HEIGHT - 48)
        pygame.draw.rect(self.screen, (250, 250, 250), panel, border_radius=10)
        pygame.draw.rect(self.screen, (40, 40, 40), panel, 2, border_radius=10)
        self.text(title, 50, 38, font=self.big_font)

    def draw_overlay_buttons(self, averages_shown=False):
        swap = (("This maze", lambda: self.show("result")) if averages_shown
                else (f"{AVERAGE_MAZES} mazes", self.show_averages))
        actions = [("Same maze", self.same_maze), ("Restart", self.play), swap,
                   ("Menu", lambda: self.show("menu"))]
        for i, (label, action) in enumerate(actions):
            self.button(label, 138 + i * 160, 718, 144, 44, action)

    def draw_mini_maze(self, run, left, top, size=10):
        searched = set(run.order)
        for y in range(GRID_SIZE):
            for x in range(GRID_SIZE):
                cell = (x, y)
                color = (GREEN if cell == GOAL else BRICK if cell in self.maze.walls
                         else FIRE_COLOR if cell in run.fires
                         else SEARCHED if cell in searched else WHITE)
                pygame.draw.rect(self.screen, color, (left + x * size, top + y * size, size, size))
        pygame.draw.rect(self.screen, BLACK, (left - 1, top - 1, size * GRID_SIZE + 2,
                                              size * GRID_SIZE + 2), 1)
        points = [(left + x * size + size // 2, top + y * size + size // 2) for x, y in run.trail]
        if len(points) > 1:
            pygame.draw.lines(self.screen, BLACK, False, points, 3)
        if run.outcome != "Escaped":
            x, y = points[-1]
            for a, b in (((-6, -6), (6, 6)), ((-6, 6), (6, -6))):
                pygame.draw.line(self.screen, RED, (x + a[0], y + a[1]), (x + b[0], y + b[1]), 4)

    def your_result(self):
        run = self.run_state
        who = run.name or "You"
        if self.took_over:
            who = f"{self.took_over}, then you"
        ending = {"Escaped": "escaped", "Blocked": "stopped: fire blocked the route",
                  "Trapped": "trapped: no route left", "Burned": "stepped into the fire"}[run.outcome]
        color = DARK_GREEN if run.outcome == "Escaped" else RED
        return f"{who}: {ending} after {run.steps} steps ({self.elapsed:.1f}s)", color

    def draw_result(self):
        self.draw_overlay("End of Level - Comparison")
        line, color = self.your_result()
        self.text(line, 50, 76, color)
        for i, (color, label) in enumerate(((SEARCHED, "Searched"), (BLACK, "Path taken"),
                                            (FIRE_COLOR, "Fire"), (BRICK, "Wall"),
                                            (RED, "Stopped here"))):
            y = 160 + i * 28
            pygame.draw.rect(self.screen, color, (50, y, 14, 14))
            pygame.draw.rect(self.screen, GRAY, (50, y, 14, 14), 1)
            self.text(label, 72, y, GRAY, self.small_font)
        runs = [self.results[n] for n in ALGORITHMS]
        for i, run in enumerate(runs):
            self.text(run.name, 210 + i * 220, 112)
            self.draw_mini_maze(run, 210 + i * 220, 138)

        def escaped(run, value):
            return value if run.outcome == "Escaped" else None

        # label, value to rank (lower is better, None is not ranked), text to show
        rows = [
            ("Result", lambda r: None,
             lambda r: "Escaped" if r.outcome == "Escaped" else f"{r.outcome} at step {r.steps}"),
            ("First route", lambda r: r.first_route, lambda r: f"{r.first_route} steps"),
            ("Path taken", lambda r: escaped(r, r.steps), lambda r: f"{r.steps} steps"),
            ("Escape time", lambda r: escaped(r, r.ticks),
             lambda r: f"{r.ticks * STEP_SECONDS:.1f} s" if r.outcome == "Escaped" else "-"),
            ("Cells searched", lambda r: r.first_searched, lambda r: str(r.first_searched)),
            ("Search time", lambda r: r.first_seconds, lambda r: f"{r.first_seconds * 1000:.2f} ms"),
            ("Replans", lambda r: None, lambda r: f"{r.replans} (+{r.searched - r.first_searched} cells)" if r.replans else "0"),
        ]
        for j, (label, rank, show) in enumerate(rows):
            y = 358 + j * 36
            pygame.draw.line(self.screen, LIGHT, (50, y - 8), (850, y - 8))
            self.text(label, 50, y, GRAY)
            ranked = [rank(r) for r in runs]
            known = [v for v in ranked if v is not None]
            best = min(known) if len(set(known)) > 1 else None
            for i, run in enumerate(runs):
                color = BLACK
                if label == "Result":
                    color = DARK_GREEN if run.outcome == "Escaped" else RED
                elif best is not None and ranked[i] == best:
                    color = DARK_GREEN
                    width = self.font.size(show(run))[0]
                    pygame.draw.rect(self.screen, (214, 242, 220),
                                     (204 + i * 220, y - 5, width + 12, 27), border_radius=5)
                self.text(show(run), 210 + i * 220, y, color)
        for i, sentence in enumerate(takeaway(self.results)):
            self.text(sentence, 50, 622 + i * 26)
        self.text("Green marks the best value. All three met the same maze and the same fire dice.",
                  50, 682, GRAY, self.small_font)
        self.draw_overlay_buttons()

    def draw_averages(self):
        self.draw_overlay(f"Average of {AVERAGE_MAZES} Mazes")
        self.text("All three ran the same mazes. Only A* replans around fire, so it escapes more often.", 50, 76, GRAY)
        charts = [("escaped", "Escaped the fire", "{:.0f}%", max),
                  ("searched", "Cells searched for the first route (fewer is better)", "{:.0f}", min),
                  ("route", "Length of the first route (shorter is better)", "{:.1f} steps", min),
                  ("ms", "Time to find the first route (less is better)", "{:.2f} ms", min)]
        for j, (key, title, pattern, pick) in enumerate(charts):
            top = 116 + j * 146
            self.text(title, 50, top)
            values = [self.average_stats[n][key] for n in ALGORITHMS]
            full = 100 if key == "escaped" else max(values)
            for i, name in enumerate(ALGORITHMS):
                y = top + 30 + i * 34
                self.text(name, 50, y + 3, GRAY)
                best = pattern.format(values[i]) == pattern.format(pick(values))
                length = max(2, int(560 * values[i] / full))
                pygame.draw.rect(self.screen, (70, 170, 100) if best else (165, 175, 190),
                                 (130, y, length, 24), border_radius=4)
                self.text(pattern.format(values[i]), 140 + length, y + 3)
        self.draw_overlay_buttons(averages_shown=True)

    # ---------- menu ----------

    def draw_menu(self):
        self.text("Escape the Fire", WINDOW_WIDTH // 2, 80, font=self.big_font, align="center")
        for i, (label, action) in enumerate((("Start Game", self.play),
                                             ("Instructions", lambda: self.show("instructions")),
                                             ("Quit", self.quit))):
            self.button(label, WINDOW_WIDTH // 2 - 110, 200 + i * 66, 220, 48, action)

    def draw_instructions(self):
        self.text("Instructions", WINDOW_WIDTH // 2, 40, font=self.big_font, align="center")
        for i, line in enumerate((
                "Reach the green square before the fire cuts you off.",
                "Use the arrow keys to move, or click A*, Greedy or BFS to watch it solve the maze.",
                "Clicking an algorithm restarts the same maze, so you can compare them.",
                "The fire starts spreading when you first move. Stepping into it ends the game.",
                "A* plans a new route when fire blocks it. Greedy and BFS plan once, then stop.",
                "Blue cells are the ones the algorithm searched.",
                "At the end, compare all three on this maze or over 100 mazes.")):
            self.text(line, 80, 120 + i * 36)
        self.button("Back", 40, WINDOW_HEIGHT - 80, 140, 48, lambda: self.show("menu"),
                    icon=self.back_img)

    def draw(self):
        self.buttons = []
        self.screen.fill(WHITE)
        if self.mode == "menu":
            self.draw_menu()
        elif self.mode == "instructions":
            self.draw_instructions()
        else:
            self.draw_ui_top()
            self.draw_grid()
            self.draw_live_stats()
            if self.mode == "result":
                self.draw_result()
            elif self.mode == "averages":
                self.draw_averages()

    def run(self):
        while True:
            dt = min(self.clock.tick(FPS) / 1000, 0.1)
            for event in pygame.event.get():
                self.handle(event)
            self.update(dt)
            self.draw()
            pygame.display.flip()


if __name__ == "__main__":
    EscapeTheFire().run()
