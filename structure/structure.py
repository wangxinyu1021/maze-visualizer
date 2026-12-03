# -*- coding: utf-8 -*-
"""
structure.py —— 迷宫底层数据结构

组内分工：底层结构
提供：
    Grid      二维网格容器（读写 / 边界检查 / 邻居查询 / 统计 / 序列化）
    MazeBase  在 Grid 之上增加随机迷宫生成（DFS 回溯，完美迷宫）

不含寻路算法（BFS/DFS 由算法组实现），不含界面（可视化组实现）。
只依赖 Python 标准库。
"""
import random

WALL = 1        # 墙
PATH = 0        # 通路
DIRS4 = ((1, 0), (-1, 0), (0, 1), (0, -1))   # 下 上 右 左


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


if __name__ == "__main__":
    # seed=None：每次运行生成不同的迷宫；想要固定迷宫改成 MazeBase(21, 21, seed=42)
    maze = MazeBase(21, 21)
    maze.generate()
    print("迷宫 %d x %d" % (maze.rows, maze.cols))
    print(maze.to_text())
    print("统计:", maze.stats())
    print("起点:", maze.start, " 终点:", maze.goal)