# 迷宫底层结构（structure.py）

课程大作业第 5 题「迷宫生成与寻路算法（DFS/BFS）演示」——**底层结构模块**。

本模块只负责数据结构与迷宫生成，不含寻路算法，不含图形界面，供组内算法组和可视化组直接调用。

## 提供的两个类

| 类 | 作用 |
| --- | --- |
| `Grid` | 二维网格容器：读写、边界检查、邻居查询、统计、序列化 |
| `MazeBase` | 继承 `Grid`，增加随机迷宫生成（DFS 回溯，完美迷宫） |

约定：`0` = 通路，`1` = 墙。

## 快速开始

```bash
python structure.py
```

会生成一个 21×21 迷宫并打印字符画。

## 接口说明

### Grid

| 方法 / 属性 | 说明 |
| --- | --- |
| `Grid(rows, cols, fill=1)` | 创建网格，`fill` 为初始填充值 |
| `grid.rows` / `grid.cols` / `grid.size` | 行数、列数、`(rows, cols)` |
| `grid[r][c]` | 直接按行列取格子 |
| `grid.get(r, c)` / `grid.set(r, c, v)` | 带越界检查的读写 |
| `grid.in_bounds(r, c)` | 坐标是否在网格内 |
| `grid.is_wall(r, c)` / `grid.is_path(r, c)` | 判断墙 / 通路 |
| `grid.neighbors(r, c, diagonal=False, only_path=True)` | 返回相邻格坐标列表，默认只含通路格 |
| `grid.fill(v)` | 全图填充，返回自身 |
| `grid.to_list()` | 返回深拷贝的二维列表 |
| `grid.copy()` | 复制一个网格 |
| `Grid.from_list(data)` | 由二维列表构造网格 |
| `grid.count(v)` / `grid.stats()` | 统计某值的数量 / 整体统计 |
| `grid.to_text()` | 转成字符画字符串 |

### MazeBase

| 方法 / 属性 | 说明 |
| --- | --- |
| `MazeBase(rows=21, cols=21, seed=None)` | 自动把尺寸修正为不小于 5 的奇数 |
| `maze.generate(start_r=1, start_c=1, seed=None)` | 生成迷宫，返回自身 |
| `maze.start` / `maze.goal` | 起点、终点坐标 |
| `maze.seed` | 随机种子，传入相同种子可复现同一个迷宫 |

## 给算法组（BFS / DFS）

```python
from structure import MazeBase

maze = MazeBase(21, 21, seed=42).generate()
grid = maze.to_list()          # 直接拿去遍历
start, goal = maze.start, maze.goal

for r, c in maze.neighbors(*start):
    ...
```

## 给可视化组（tkinter）

```python
from structure import MazeBase

maze = MazeBase(21, 21).generate()
for r in range(maze.rows):
    for c in range(maze.cols):
        if maze.is_wall(r, c):
            ...  # 画墙
        else:
            ...  # 画通路
```

## 设计说明

- 生成算法为 DFS 回溯：从起点出发，每次随机选一个未访问的隔格打通中间墙，走不动就回退。
- 迷宫尺寸强制为奇数，因为偶数尺寸会出现最后一行 / 最后一列无法打通的情况。
- 生成结果是完美迷宫：任意两个通路格之间有且只有一条路径，不存在环和孤立区域。
- 起点若传入偶数坐标，会自动吸附到最近的内部奇数格，避免生成残缺迷宫。

## 文件

```
structure.py   底层数据结构模块
README.md      本说明
.gitignore     Git 忽略规则
```