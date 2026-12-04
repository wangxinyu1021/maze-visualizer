# -*- coding: utf-8 -*-
"""
迷宫寻路演示（DFS / BFS 逐格动画版）

本文件由 4 个文件合并而成（4 个原文件只读，未做任何修改）：
    1. structure.py                —— Grid（二维网格容器）+ MazeBase（DFS 回溯生成完美迷宫）
    2. 迷宫寻路dfs（深度）.py      —— 深度优先搜索思路（原文使用 10x10 测试矩阵）
    3. 迷宫寻路bfs（广度）.py      —— 广度优先搜索思路（原文使用 10x10 测试矩阵）
    4. ui.py                       —— 界面骨架（工具栏 / 画布 / 状态栏）

合并后：
    * 迷宫统一由 structure.MazeBase 生成（21 x 21），起点 (1, 1)，终点为右下角内部格
      （structure 中的 goal = (rows-2, cols-2) = (19, 19)，即界面右下角最后一块）；
    * 寻路算法直接读取该迷宫，不再使用脚本里的 10x10 测试数据；
    * 界面支持：随机生成、手动编辑（左键画墙 / 右键擦墙，可再次点击退出）、一键清空重建、
      DFS / BFS 逐格动画、速度滑钮、探索 / 死路分色、跟随进度的状态提示；
    * 最终路径统一为同一种颜色，并随时间缓慢渐变（不再逐格交替变色）；
    * 手动模式下起点、终点固定，不可被涂改；开始寻路后所有控件置灰，防止重复点击。

运行环境：Python 3（标准库 tkinter），无需第三方依赖。
运行方式：python 迷宫寻路演示.py
"""

import colorsys
import random
from collections import deque
import tkinter as tk
from tkinter import ttk

WALL = 1        # 墙
PATH = 0        # 通路
DIRS4 = ((1, 0), (-1, 0), (0, 1), (0, -1))       # 下 上 右 左（structure 中的顺序）
SEARCH_ORDER = ((-1, 0), (0, 1), (1, 0), (0, -1))  # 上 右 下 左（与两个测试脚本一致）


# ======================================================================
# 一、基础结构（来自 structure.py，接口保持不变）
# ======================================================================
class Grid:
    """二维网格容器，0 = 通路，1 = 墙。"""

    def __init__(self, rows, cols, fill=WALL):
        if rows <= 0 or cols <= 0:
            raise ValueError("行数和列数必须是正整数")
        self._rows = int(rows)
        self._cols = int(cols)
        self._data = [[fill] * self._cols for _ in range(self._rows)]

    # ---------- 基本属性 ----------
    @property
    def rows(self):
        return self._rows

    @property
    def cols(self):
        return self._cols

    @property
    def size(self):
        return self._rows, self._cols

    def __len__(self):
        return self._rows

    def __iter__(self):
        return iter(self._data)

    def __getitem__(self, r):
        """支持 grid[r][c] 直接取格子。"""
        return self._data[r]

    def __repr__(self):
        return "Grid(%d, %d)" % (self._rows, self._cols)

    # ---------- 边界与读写 ----------
    def in_bounds(self, r, c):
        return 0 <= r < self._rows and 0 <= c < self._cols

    def get(self, r, c):
        if not self.in_bounds(r, c):
            raise IndexError("坐标越界: (%d, %d)" % (r, c))
        return self._data[r][c]

    def set(self, r, c, value):
        if not self.in_bounds(r, c):
            raise IndexError("坐标越界: (%d, %d)" % (r, c))
        self._data[r][c] = value

    def is_wall(self, r, c):
        return self.get(r, c) == WALL

    def is_path(self, r, c):
        return self.get(r, c) == PATH

    # ---------- 邻居 ----------
    def neighbors(self, r, c, diagonal=False, only_path=True):
        """返回相邻格坐标列表，默认只返回可走的通路格。"""
        steps = DIRS4
        if diagonal:
            steps = DIRS4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))
        result = []
        for dr, dc in steps:
            nr, nc = r + dr, c + dc
            if not self.in_bounds(nr, nc):
                continue
            if only_path and self._data[nr][nc] != PATH:
                continue
            result.append((nr, nc))
        return result

    # ---------- 填充与转换 ----------
    def fill(self, value):
        for r in range(self._rows):
            for c in range(self._cols):
                self._data[r][c] = value
        return self

    def to_list(self):
        """返回深拷贝的二维列表，交给算法或界面使用。"""
        return [row[:] for row in self._data]

    def copy(self):
        g = Grid(self._rows, self._cols)
        g._data = self.to_list()
        return g

    @classmethod
    def from_list(cls, data):
        """由二维列表构造 Grid，用于从文件或网络读入。"""
        rows = len(data)
        cols = len(data[0]) if rows else 0
        g = cls(rows, cols)
        g._data = [list(row) for row in data]
        return g

    # ---------- 统计与展示 ----------
    def count(self, value):
        return sum(row.count(value) for row in self._data)

    def stats(self):
        total = self._rows * self._cols
        paths = self.count(PATH)
        return {"rows": self._rows, "cols": self._cols, "total": total,
                "paths": paths, "walls": total - paths}

    def to_text(self, wall="#", path=" "):
        return "\n".join(
            "".join(wall if v == WALL else path for v in row) for row in self._data
        )


class MazeBase(Grid):
    """在 Grid 之上增加迷宫生成：DFS 回溯，得到完美迷宫（无环、全连通）。"""

    def __init__(self, rows=21, cols=21, seed=None):
        # 偶数尺寸会剩最后一行/列打不通，统一修正成奇数
        rows = max(5, int(rows))
        cols = max(5, int(cols))
        rows = rows if rows % 2 else rows + 1
        cols = cols if cols % 2 else cols + 1
        super().__init__(rows, cols, WALL)
        self.seed = seed
        self.start = (1, 1)
        self.goal = (rows - 2, cols - 2)

    def generate(self, start_r=1, start_c=1, seed=None):
        """生成迷宫，返回自身，方便链式调用。"""
        sr = min(max(1, start_r | 1), self.rows - 2)   # 吸附到内部奇数格
        sc = min(max(1, start_c | 1), self.cols - 2)
        self.seed = seed if seed is not None else self.seed
        rng = random.Random(self.seed)

        self.fill(WALL)
        self.start = (sr, sc)
        self.set(sr, sc, PATH)

        stack = [(sr, sc)]
        while stack:
            r, c = stack[-1]
            dirs = list(DIRS4)
            rng.shuffle(dirs)               # 打乱副本，不影响类属性
            moved = False
            for dr, dc in dirs:
                nr, nc = r + dr * 2, c + dc * 2
                if (0 < nr < self.rows - 1 and 0 < nc < self.cols - 1
                        and self.get(nr, nc) == WALL):
                    self.set(r + dr, c + dc, PATH)   # 打通中间的墙
                    self.set(nr, nc, PATH)
                    stack.append((nr, nc))
                    moved = True
                    break
            if not moved:
                stack.pop()
        return self


# ======================================================================
# 二、寻路算法（改写自两个 10x10 测试脚本，改用 Grid 接口）
#     两个生成器把搜索过程“一格一格”吐给界面，界面负责上色和动画。
# ======================================================================
def _walkable(maze, r, c):
    return maze.in_bounds(r, c) and not maze.is_wall(r, c)


def dfs_search(maze, start, goal):
    """
    深度优先搜索（对应 迷宫寻路dfs（深度）.py 的思路）。

    事件：
        ("enter", 格子, 来源格)   进入一个新格子
        ("leave", 格子, 返回格)   四周走不通，回退（该格即死路）
        ("done", 路径列表)        找到终点
        ("fail", None)            栈空，无解
    """
    stack = [start]
    visited = {start}
    yield ("enter", start, None)

    while stack:
        cur = stack[-1]
        if cur == goal:
            yield ("done", list(stack))
            return

        nxt = None
        for dr, dc in SEARCH_ORDER:
            nb = (cur[0] + dr, cur[1] + dc)
            if nb not in visited and _walkable(maze, nb[0], nb[1]):
                nxt = nb
                break

        if nxt is not None:
            visited.add(nxt)
            stack.append(nxt)
            yield ("enter", nxt, cur)
        else:
            stack.pop()
            if stack:
                yield ("leave", cur, stack[-1])

    yield ("fail", None)


def bfs_search(maze, start, goal):
    """
    广度优先搜索（对应 迷宫寻路bfs（广度）.py 的思路）。

    事件：
        ("discover", 格子, 来源格)  新格子入队
        ("done", 路径列表)          找到终点（BFS 的路径一定最短）
        ("fail", None)              队列空，无解
    """
    queue = deque([start])
    visited = {start}
    parent = {start: None}
    yield ("discover", start, None)

    while queue:
        cur = queue.popleft()
        if cur == goal:
            path = []
            node = goal
            while node is not None:
                path.append(node)
                node = parent[node]
            path.reverse()
            yield ("done", path)
            return

        for dr, dc in SEARCH_ORDER:
            nb = (cur[0] + dr, cur[1] + dc)
            if nb not in visited and _walkable(maze, nb[0], nb[1]):
                visited.add(nb)
                parent[nb] = cur
                queue.append(nb)
                yield ("discover", nb, cur)

    yield ("fail", None)


# ======================================================================
# 三、界面（在 ui.py 基础上扩展）
# ======================================================================
# 格子配色：全部使用与白色对比明显的颜色，避免看不清
C_WALL = "#000000"          # 墙：黑色
C_OPEN = "#FFFFFF"          # 未探索通路：白色
C_GRID = "#C9C9C9"          # 网格线：浅灰
C_VISITED = "#8CCBFF"       # 已探索：浅蓝
C_DEAD = "#FF6D00"          # 死路：橙色
C_START = "#2E7D32"         # 起点：深绿
C_GOAL = "#C62828"          # 终点：深红

# 最终路径：所有格子同一种颜色，颜色随时间缓慢来回渐变。
# 色相只在 0.45~0.92（青→蓝→紫→品红）之间变化，避开橙黄和正红，
# 既不会和“死路”橙色混淆，也不会和终点红色混在一起。
PATH_HUE_MIN = 0.45
PATH_HUE_MAX = 0.92
PATH_HUE_START = 0.58
PATH_HUE_STEP = 0.0035      # 每 120ms 变化一点，一个来回约 30 秒
PATH_ANIM_MS = 120

C_HEAD = "#000000"          # 当前探索位置箭头

# 状态文字颜色
C_READY = "#111111"
C_MANUAL = "#0D47A1"
C_RUNNING = "#8A4B00"
C_DONE = "#1B5E20"
C_FAIL = "#B00020"
MANUAL_STATUS = "手动设置（起点左上、终点右下固定；再次点击“手动编辑模式”退出）"

# 按钮配色（凸显边框 + 置灰效果）
BTN_BG = "#FFFFFF"
BTN_FG = "#111111"
BTN_HOVER = "#E8F2FF"
BTN_ON_BG = "#D9D9D9"       # 手动模式选中时的灰色
BTN_ON_FG = "#333333"
BTN_OFF_BG = "#E3E3E3"
BTN_OFF_FG = "#8F8F8F"

FONT = ("Microsoft YaHei UI", 10)
FONT_SMALL = ("Microsoft YaHei UI", 9)
FONT_STATUS = ("Microsoft YaHei UI", 10)


class MazeApp:
    """把迷宫、算法和界面串起来的应用类。"""

    def __init__(self, root):
        self.root = root
        self.rows = 21
        self.cols = 21

        # 迷宫：直接使用 structure.MazeBase 生成
        self.maze = MazeBase(self.rows, self.cols)
        self.maze.generate()
        self.start = self.maze.start        # (1, 1)
        self.goal = self.maze.goal          # (19, 19) 即右下角内部格

        # 运行状态
        self.manual = False                 # 是否处于手动编辑模式
        self.running = False                # 是否正在播放寻路动画
        self.explored = 0                   # 已探索格数
        self.layer = {}                     # (r, c) -> "visited" / "dead" / "path"
        self.path_cells = []                # 找到的路径
        self.path_color = "#3949AB"         # 当前路径统一颜色
        self.head = None                    # 当前动画位置
        self.head_dir = None                # 当前移动方向 (dr, dc)
        self._generator = None
        self._search_job = None
        self._path_job = None
        self._path_hue = PATH_HUE_START
        self._path_dir = 1
        self._last_cell = None
        self._cells = {}
        self._head_items = []
        self._cell_w = 1.0
        self._cell_h = 1.0
        self._current_algo = "DFS"

        self._build_ui()
        self._draw_all()
        self._set_status("准备就绪", C_READY)
        self._update_stats()

    # ------------------------------------------------------------------
    # 界面搭建
    # ------------------------------------------------------------------
    def _button(self, parent, text, command):
        btn = tk.Button(parent, text=text, command=command, font=FONT,
                        bg=BTN_BG, fg=BTN_FG,
                        activebackground=BTN_HOVER, activeforeground=BTN_FG,
                        relief="solid", bd=1,
                        highlightthickness=0,
                        padx=10, pady=3, takefocus=0, cursor="hand2")
        btn.bind("<Enter>", lambda e, b=btn: self._hover(b, True))
        btn.bind("<Leave>", lambda e, b=btn: self._hover(b, False))
        return btn

    def _build_ui(self):
        self.root.title("迷宫寻路演示")
        self.root.geometry("1200x787")
        self.root.minsize(1000, 700)
        self.root.configure(bg="white")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # --- 控制栏 1：尺寸 / 随机生成 / 手动编辑 / 一键清除 ---
        self.toolbar1 = tk.Frame(self.root, bg="white")
        self.toolbar1.pack(fill="x", padx=12, pady=(10, 4))

        tk.Label(self.toolbar1, text="[ 尺寸：21 x 21 ]", font=FONT,
                 bg="white", fg="#111111").pack(side="left")

        self.btn_random = self._button(self.toolbar1, "[ 随机生成迷宫 ]", self.new_maze)
        self.btn_random.pack(side="left", padx=(12, 4))

        self.btn_manual = self._button(self.toolbar1, "[ 手动编辑模式 ]", self.toggle_manual)
        self.btn_manual.pack(side="left", padx=4)

        self.btn_clear_all = self._button(self.toolbar1, "[ 一键清除 ]", self.clear_all)
        self.btn_clear_all.pack(side="left", padx=4)

        # 手动模式提示（默认隐藏）
        self.hint_label = tk.Label(
            self.toolbar1, bg="white", fg=C_MANUAL, font=FONT_SMALL,
            text="手动模式：左键画墙 / 右键擦墙")

        # --- 迷宫展示区 ---
        self.maze_frame = tk.Frame(self.root, bg="white",
                                   highlightbackground="#111111", highlightthickness=1)
        self.maze_frame.pack(fill="both", expand=True, padx=30, pady=(4, 6))

        self.canvas = tk.Canvas(self.maze_frame, bg="white", highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True, padx=10, pady=10)

        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Button-1>", lambda e: self._paint(e, WALL))
        self.canvas.bind("<B1-Motion>", lambda e: self._paint(e, WALL))
        self.canvas.bind("<ButtonRelease-1>", lambda e: self._reset_drag())
        self.canvas.bind("<Button-3>", lambda e: self._paint(e, PATH))
        self.canvas.bind("<B3-Motion>", lambda e: self._paint(e, PATH))
        self.canvas.bind("<ButtonRelease-3>", lambda e: self._reset_drag())

        # --- 控制栏 2：算法 / 开始寻路 / 清除路线 / 速度 ---
        self.toolbar2 = tk.Frame(self.root, bg="white")
        self.toolbar2.pack(fill="x", padx=12, pady=4)

        tk.Label(self.toolbar2, text="[ 算法：", font=FONT,
                 bg="white", fg="#111111").pack(side="left")

        self.algo_combo = ttk.Combobox(
            self.toolbar2, values=["深度优先搜索(DFS)", "广度优先搜索(BFS)"],
            width=18, state="readonly", font=FONT)
        self.algo_combo.current(0)
        self.algo_combo.pack(side="left", padx=(2, 0))
        self.algo_combo.bind("<<ComboboxSelected>>", self._on_algo_change)

        tk.Label(self.toolbar2, text=" ]", font=FONT,
                 bg="white", fg="#111111").pack(side="left", padx=(2, 12))

        self.btn_start = self._button(self.toolbar2, "[ 开始寻路 ]", self.start_search)
        self.btn_start.pack(side="left", padx=4)

        self.btn_clear = self._button(self.toolbar2, "[ 清除路线 ]", self.clear_route)
        self.btn_clear.pack(side="left", padx=4)

        # 速度滑钮
        tk.Label(self.toolbar2, text="    [ 速度：", font=FONT,
                 bg="white", fg="#111111").pack(side="left")
        self.speed_var = tk.IntVar(value=6)
        self.speed_scale = tk.Scale(
            self.toolbar2, from_=1, to=10, orient="horizontal", showvalue=0,
            length=140, width=10, sliderlength=18,
            bg="white", troughcolor="#DDDDDD", highlightthickness=0, bd=0,
            activebackground="#5B9BD5", variable=self.speed_var,
            command=self._on_speed_change)
        self.speed_scale.pack(side="left", padx=(4, 0))
        self.speed_value_label = tk.Label(self.toolbar2, text="×6", font=FONT_SMALL,
                                          bg="white", fg="#111111")
        self.speed_value_label.pack(side="left", padx=(4, 0))
        tk.Label(self.toolbar2, text=" ]", font=FONT,
                 bg="white", fg="#111111").pack(side="left")

        # --- 底部状态提示 ---
        self.status_bar = tk.Frame(self.root, bg="white")
        self.status_bar.pack(fill="x", padx=14, pady=(0, 10))

        self.status_label = tk.Label(self.status_bar, text="状态提示：准备就绪",
                                     font=FONT_STATUS, bg="white", fg=C_READY,
                                     anchor="w")
        self.status_label.pack(side="left")

        self.stats_label = tk.Label(self.status_bar, text="", font=FONT_SMALL,
                                    bg="white", fg="#444444", anchor="e")
        self.stats_label.pack(side="right")

    # ------------------------------------------------------------------
    # 绘制
    # ------------------------------------------------------------------
    def _on_canvas_configure(self, event=None):
        self._draw_all()

    def _draw_all(self):
        """整张迷宫重画（窗口缩放、重置时调用）。"""
        cv = self.canvas
        cv.delete("all")
        self._cells = {}
        self._head_items = []

        w = cv.winfo_width()
        h = cv.winfo_height()
        if w <= 1 or h <= 1:
            return

        self._cell_w = (w - 1) / self.cols
        self._cell_h = (h - 1) / self.rows

        for r in range(self.rows):
            for c in range(self.cols):
                x1 = c * self._cell_w
                y1 = r * self._cell_h
                x2 = x1 + self._cell_w
                y2 = y1 + self._cell_h
                fill, outline = self._style(r, c)
                self._cells[(r, c)] = cv.create_rectangle(
                    x1, y1, x2, y2, fill=fill, outline=outline, width=1)

        # 最外圈再包一次
        cv.create_rectangle(0, 0, w - 1, h - 1, outline="#111111", width=1)

        # 起点、终点文字
        font_size = max(8, min(13, int(min(self._cell_w, self._cell_h) * 0.38)))
        mark_font = ("Microsoft YaHei UI", font_size, "bold")
        sr, sc = self.start
        gr, gc = self.goal
        cv.create_text((sc + 0.5) * self._cell_w, (sr + 0.5) * self._cell_h,
                       text="起", fill="#FFFFFF", font=mark_font)
        cv.create_text((gc + 0.5) * self._cell_w, (gr + 0.5) * self._cell_h,
                       text="终", fill="#FFFFFF", font=mark_font)

        self._draw_head()

    def _style(self, r, c):
        """返回某格当前的（填充色, 边框色）。"""
        if (r, c) == self.start:
            return C_START, C_GRID
        if (r, c) == self.goal:
            return C_GOAL, C_GRID
        if self.maze.is_wall(r, c):
            return C_WALL, C_WALL

        state = self.layer.get((r, c))
        if state == "visited":
            return C_VISITED, C_GRID
        if state == "dead":
            return C_DEAD, C_GRID
        if state == "path":
            return self.path_color, "#FFFFFF"
        return C_OPEN, C_GRID

    def _paint_cell(self, r, c):
        item = self._cells.get((r, c))
        if item is None:
            return
        fill, outline = self._style(r, c)
        self.canvas.itemconfigure(item, fill=fill, outline=outline)

    def _draw_head(self):
        """画（或清除）当前探索位置的箭头标记。"""
        for item in self._head_items:
            self.canvas.delete(item)
        self._head_items = []

        if self.head is None or not self._cells:
            return

        r, c = self.head
        cx = (c + 0.5) * self._cell_w
        cy = (r + 0.5) * self._cell_h
        s = min(self._cell_w, self._cell_h)
        rad = s * 0.30

        # 白色圆底，保证在任何底色上都看得清
        self._head_items.append(self.canvas.create_oval(
            cx - rad, cy - rad, cx + rad, cy + rad,
            fill="#FFFFFF", outline="#000000", width=2))

        d = self.head_dir
        if d is None or (d[0] == 0 and d[1] == 0):
            # 起点：只画一个小黑点
            self._head_items.append(self.canvas.create_oval(
                cx - rad * 0.35, cy - rad * 0.35, cx + rad * 0.35, cy + rad * 0.35,
                fill=C_HEAD, outline=""))
            return

        # 方向 (dr, dc) 转成屏幕向量 (dx, dy)
        vx, vy = float(d[1]), float(d[0])
        norm = (vx * vx + vy * vy) ** 0.5
        vx, vy = vx / norm, vy / norm
        px, py = -vy, vx

        tip_x = cx + vx * s * 0.42
        tip_y = cy + vy * s * 0.42
        base_x = cx - vx * s * 0.08
        base_y = cy - vy * s * 0.08
        half = s * 0.17
        self._head_items.append(self.canvas.create_polygon(
            tip_x, tip_y,
            base_x + px * half, base_y + py * half,
            base_x - px * half, base_y - py * half,
            fill=C_HEAD, outline="#FFFFFF", width=1))

    # ------------------------------------------------------------------
    # 状态与统计
    # ------------------------------------------------------------------
    def _set_status(self, text, color=C_READY):
        self.status_label.configure(text="状态提示：" + text, fg=color)

    def _update_stats(self):
        if not self.path_cells:
            steps = "—"
        else:
            steps = "%d 步" % (len(self.path_cells) - 1)
        self.stats_label.configure(
            text="已探索：%d 格    ｜    路径：%s" % (self.explored, steps))

    def _reset_layer(self):
        self.layer.clear()
        self.path_cells = []
        self.explored = 0
        self.head = None
        self.head_dir = None

    # ------------------------------------------------------------------
    # 按钮 / 模式
    # ------------------------------------------------------------------
    def _hover(self, btn, inside):
        if str(btn.cget("state")) != "normal":
            return
        if btn is self.btn_manual and self.manual:
            btn.configure(bg="#C9C9C9" if inside else BTN_ON_BG)
            return
        btn.configure(bg=BTN_HOVER if inside else BTN_BG)

    def _enable_button(self, btn, enabled):
        if enabled:
            btn.configure(state="normal", bg=BTN_BG, fg=BTN_FG,
                          activebackground=BTN_HOVER, activeforeground=BTN_FG,
                          cursor="hand2")
        else:
            btn.configure(state="disabled", bg=BTN_OFF_BG, fg=BTN_OFF_FG,
                          disabledforeground=BTN_OFF_FG, cursor="arrow")

    def _set_busy(self, busy):
        """开始寻路后：所有按钮和下拉框置灰，防止重复点击；结束后恢复。"""
        for btn in (self.btn_random, self.btn_manual, self.btn_clear_all,
                    self.btn_start, self.btn_clear):
            self._enable_button(btn, not busy)
        self.algo_combo.configure(state="disabled" if busy else "readonly")
        if not busy:
            self._refresh_manual_button()

    def _refresh_manual_button(self):
        """手动模式下按钮保持可点击，但显示为灰色；再次点击即可退出。"""
        if self.running:
            return
        if self.manual:
            self.btn_manual.configure(state="normal", bg=BTN_ON_BG, fg=BTN_ON_FG,
                                      activebackground="#C9C9C9",
                                      activeforeground=BTN_ON_FG,
                                      cursor="hand2")
        else:
            self.btn_manual.configure(state="normal", bg=BTN_BG, fg=BTN_FG,
                                      activebackground=BTN_HOVER,
                                      activeforeground=BTN_FG,
                                      cursor="hand2")

    def _set_manual(self, on):
        self.manual = on
        if on:
            self.canvas.configure(cursor="crosshair")
            if self.hint_label.winfo_manager() != "pack":
                self.hint_label.pack(side="right", padx=(10, 0))
        else:
            self.canvas.configure(cursor="")
            self.hint_label.pack_forget()
        self._refresh_manual_button()

    # ------------------------------------------------------------------
    # 按钮动作
    # ------------------------------------------------------------------
    def new_maze(self):
        """随机生成迷宫：同时退出手动模式，手动按钮恢复正常。"""
        if self.running:
            return
        self._stop_path_animation()
        if self.manual:
            self._set_manual(False)
        self.maze.generate()
        self.start, self.goal = self.maze.start, self.maze.goal
        self._reset_layer()
        self._draw_all()
        self._set_status("准备就绪", C_READY)
        self._update_stats()

    def toggle_manual(self):
        """手动编辑按钮：第一次按下进入（按钮变灰），再按一次退出（恢复白色）。"""
        if self.running:
            return
        if self.manual:
            self._set_manual(False)
            self._set_status("准备就绪", C_READY)
        else:
            self.enter_manual()

    def enter_manual(self):
        """进入手动编辑模式：按钮变灰、给出绘制提示。"""
        if self.running:
            return
        self._stop_path_animation()
        self._reset_layer()
        self._set_manual(True)
        self._draw_all()
        self._set_status(MANUAL_STATUS, C_MANUAL)
        self._update_stats()

    def clear_all(self):
        """一键清除：把迷宫内部清空成空白网格，并进入手动编辑，方便从 0 画迷宫。"""
        if self.running:
            return
        self._stop_path_animation()
        self._reset_layer()
        for r in range(self.rows):
            for c in range(self.cols):
                edge = r in (0, self.rows - 1) or c in (0, self.cols - 1)
                self.maze.set(r, c, WALL if edge else PATH)
        self.maze.set(self.start[0], self.start[1], PATH)
        self.maze.set(self.goal[0], self.goal[1], PATH)
        self._set_manual(True)
        self._draw_all()
        self._set_status(MANUAL_STATUS, C_MANUAL)
        self._update_stats()

    def clear_route(self):
        """清除探索痕迹和路径，保留迷宫本身。"""
        if self.running:
            return
        self._stop_path_animation()
        self._reset_layer()
        self._draw_all()
        if self.manual:
            self._set_status(MANUAL_STATUS, C_MANUAL)
        else:
            self._set_status("准备就绪", C_READY)
        self._update_stats()

    def _on_algo_change(self, event=None):
        if self.running:
            return
        self._stop_path_animation()
        self._reset_layer()
        self._draw_all()
        if self.manual:
            self._set_status(MANUAL_STATUS, C_MANUAL)
        else:
            self._set_status("准备就绪", C_READY)
        self._update_stats()

    def _on_speed_change(self, value):
        try:
            speed = int(float(value))
        except (TypeError, ValueError):
            speed = 6
        self.speed_value_label.configure(text="×%d" % speed)

    # ------------------------------------------------------------------
    # 手动绘制
    # ------------------------------------------------------------------
    def _cell_at(self, x, y):
        if self._cell_w <= 1 or self._cell_h <= 1:
            return None, None
        c = int(x // self._cell_w)
        r = int(y // self._cell_h)
        if 0 <= r < self.rows and 0 <= c < self.cols:
            return r, c
        return None, None

    def _reset_drag(self):
        self._last_cell = None

    def _paint(self, event, value):
        if not self.manual or self.running:
            return
        r, c = self._cell_at(event.x, event.y)
        if r is None:
            return
        # 外圈必须保持为墙，保证迷宫封闭
        if r in (0, self.rows - 1) or c in (0, self.cols - 1):
            return
        # 起点、终点固定，不允许涂改
        if (r, c) in (self.start, self.goal):
            return
        if (r, c) == self._last_cell:
            return
        self._last_cell = (r, c)
        if self.maze.get(r, c) == value:
            return
        self.maze.set(r, c, value)
        self.layer.pop((r, c), None)
        self._paint_cell(r, c)

    # ------------------------------------------------------------------
    # 寻路动画
    # ------------------------------------------------------------------
    def start_search(self):
        self.clear_route()
        if self.running:
            return
        if self.manual:
            self._set_manual(False)
        self._stop_path_animation()
        self._reset_layer()

        if self.algo_combo.get().startswith("深度"):
            self._generator = dfs_search(self.maze, self.start, self.goal)
            self._current_algo = "DFS"
        else:
            self._generator = bfs_search(self.maze, self.start, self.goal)
            self._current_algo = "BFS"

        self.running = True
        self._set_busy(True)
        self._set_status("正在探索中…（已探索 0 格）", C_RUNNING)
        self._update_stats()
        self._draw_head()
        self._search_job = self.root.after(60, self._tick)

    def _dir_from(self, prev, cur):
        if prev is None:
            return None
        return (cur[0] - prev[0], cur[1] - prev[1])

    def _tick(self):
        self._search_job = None
        if not self.running:
            return

        try:
            event = next(self._generator)
        except StopIteration:
            event = ("fail", None)

        kind = event[0]

        if kind in ("enter", "discover"):
            cell, prev = event[1], event[2]
            self.explored += 1
            self.layer[cell] = "visited"
            self._paint_cell(*cell)
            self.head = cell
            self.head_dir = self._dir_from(prev, cell)
            self._draw_head()
            self._set_status("正在探索中…（已探索 %d 格）" % self.explored, C_RUNNING)
            self._update_stats()

        elif kind == "leave":
            cell, parent = event[1], event[2]
            self.layer[cell] = "dead"
            self._paint_cell(*cell)
            self.head = parent
            self.head_dir = self._dir_from(cell, parent)
            self._draw_head()

        elif kind == "done":
            self._finish(True, event[1])
            return

        elif kind == "fail":
            self._finish(False, None)
            return

        delay = max(1, int(round(160.0 / max(1, self.speed_var.get()))))
        self._search_job = self.root.after(delay, self._tick)

    def _finish(self, found, path):
        self.running = False
        self._set_busy(False)
        self.head = None
        self.head_dir = None

        if not found:
            self._draw_head()
            self._set_status("探索失败：起点与终点不连通（迷宫无解）", C_FAIL)
            self._update_stats()
            return

        self.path_cells = list(path)
        for cell in self.path_cells:
            self.layer[cell] = "path"
        self._draw_head()

        steps = len(self.path_cells) - 1
        if self._current_algo == "DFS":
            self._set_status(
                "探索完成（DFS 不保证最短路径）：共 %d 步 / %d 格" % (steps, len(self.path_cells)),
                C_DONE)
        else:
            self._set_status(
                "探索完成（BFS 保证最短路径）：最短路径 %d 步 / %d 格" % (steps, len(self.path_cells)),
                C_DONE)
        self._update_stats()
        self._start_path_animation()

    def _hue_color(self):
        """按当前色相生成路径统一颜色（只取 0.45~1.0，避开橙黄色）。"""
        r, g, b = colorsys.hsv_to_rgb(self._path_hue, 0.85, 0.80)
        return "#%02X%02X%02X" % (int(r * 255), int(g * 255), int(b * 255))

    def _start_path_animation(self):
        """路径统一上色，并启动缓慢的颜色渐变。"""
        if not self.path_cells:
            return
        self._path_hue = PATH_HUE_START
        self._path_dir = 1
        self.path_color = self._hue_color()
        for cell in self.path_cells:
            self._paint_cell(*cell)
        self._path_job = self.root.after(PATH_ANIM_MS, self._path_tick)

    def _path_tick(self):
        self._path_job = None
        if not self.path_cells:
            return
        self._path_hue += self._path_dir * PATH_HUE_STEP
        if self._path_hue >= PATH_HUE_MAX:
            self._path_hue = PATH_HUE_MAX
            self._path_dir = -1
        elif self._path_hue <= PATH_HUE_MIN:
            self._path_hue = PATH_HUE_MIN
            self._path_dir = 1
        self.path_color = self._hue_color()
        for cell in self.path_cells:
            self._paint_cell(*cell)
        self._path_job = self.root.after(PATH_ANIM_MS, self._path_tick)

    def _stop_path_animation(self):
        if self._path_job is not None:
            try:
                self.root.after_cancel(self._path_job)
            except tk.TclError:
                pass
            self._path_job = None

    # ------------------------------------------------------------------
    def _on_close(self):
        self._stop_path_animation()
        if self._search_job is not None:
            try:
                self.root.after_cancel(self._search_job)
            except tk.TclError:
                pass
            self._search_job = None
        self.root.destroy()


# ======================================================================
# 四、程序入口
# ======================================================================
def main():
    root = tk.Tk()
    MazeApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
