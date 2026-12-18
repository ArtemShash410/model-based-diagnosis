# Diagnose This: Hitting Set Trees

Programming Assignment 3. Artem Shashurin (s1123089)

Model-based diagnosis finds out which components of a system can explain its faulty behaviour. A **conflict set** is a set of components that cannot all be healthy, given the observations. A **hitting set** contains at least one component of every conflict set, so it is a possible diagnosis. It is **minimal** if no proper subset of it is also a hitting set.

This project finds the hitting sets of faulty logic circuits with Reiter's **hitting set tree (HS-tree)**, with and without pruning. It also compares how five **label heuristics** and two expansion orders affect the size of the tree.

## Project structure

| File | Contents |
|------|----------|
| `hittingsets.py` | The HS-tree (`HSTreeNode` and `HSTree`), the heuristics, a brute-force reference and `run_hitting_set_algorithm()`, which returns the hitting sets and the minimal hitting sets. |
| `main.py` | Reads a circuit and prints its conflict sets, hitting sets and minimal hitting sets. |
| `conflictsets.py` | The `ConflictSetRetriever` class, which reads a circuit file and finds its minimal conflict sets with z3. |
| `guesscomponentsgame.py` | A game in which you guess the conflict sets yourself and get a score. |
| `circuitplotter.py` | Draws the circuits for the game. |
| `circuits/` | The seven circuit files. |

`hittingsets.py` is the implementation for this assignment. The other files were provided.

## Installation

Requires Python 3 with z3-solver and schemdraw.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

The package is called `z3-solver`. The package called `z3` is a different project and does not work here.

## Usage

```bash
python main.py
```

The settings are at the top of `main.py`:

```python
document = "circuit1.txt"  # circuit1.txt to circuit7.txt
game = False               # True to guess the conflict sets first
```

Output for circuit 1 (the order inside the conflict sets can differ):

```
Actual conflict sets: [['X2', 'X1'], ['O1', 'X1', 'A2']]
Hitting sets: [['X1'], ['A2', 'X2'], ['O1', 'X2'], ['X1', 'X2']]
Minimal hitting sets: [['X1'], ['A2', 'X2'], ['O1', 'X2']]
```

To choose the heuristic and the expansion order (`"bfs"` or `"dfs"`), pass them in `main.py`. The default is `"smallest"` with `"bfs"`:

```python
run_hitting_set_algorithm(conflict_sets, heuristic="largest", strategy="dfs")
```

| Heuristic | Conflict set that becomes the label |
|-----------|-------------------------------------|
| `"first"` | The first one in the given order (baseline) |
| `"smallest"` | The one with the fewest components |
| `"largest"` | The one with the most components |
| `"most_shared"` | The one whose components occur, on average, in the most conflict sets that are not hit yet |
| `"random"` | A random one, with a fixed seed |

To print a tree and its size:

```python
from hittingsets import HSTree

tree = HSTree([["X1", "X2"], ["A2", "O1", "X1"]], heuristic="smallest").build()
print(tree.to_text())
print(tree.statistics())
```

## How it works

### Tree representation
Every node stores its path set h(n), the set of components on the path from the root to that node. It also stores its label, which is a conflict set, and one child for every component in the label.

### Building the tree
1. Put the root, with an empty path set, on the frontier.
2. Take the next node n from the frontier. The frontier is a queue for breadth-first search (BFS) and a stack for depth-first search (DFS).
3. **Closing rule:** if a hitting set that was already found is a subset of h(n), close n.
4. Collect the conflict sets that are disjoint from h(n). If there are none, h(n) is a hitting set and n becomes a leaf.
5. Otherwise, let the heuristic choose one of them as the label, and create a child with path set h(n) ∪ {c} for every component c in it.
6. **Reuse rule:** if a node with the same path set already exists, the new child is not expanded.
7. Repeat from step 2 until the frontier is empty.

### Hitting sets and minimal hitting sets
`find_all_hitting_sets()` builds the tree without the two pruning rules and returns the path sets of all hitting set leaves. A branch stops as soon as every conflict set is hit, so larger sets that contain a hitting set are not all listed. `find_minimal_hitting_sets()` builds the pruned tree and removes any set that is not minimal. That last filter is needed for DFS.

### Complexity measure
The main complexity measure is the number of **nodes created**. `HSTree.statistics()` also gives the nodes expanded, the conflict set checks, the non-minimal leaves and the build time.

## Results

For every circuit, heuristic and expansion order, the minimal hitting sets matched the brute-force reference.

**Conflict sets and hitting sets** (default settings)

| Circuit | Gates | Conflict set sizes | Hitting sets (unpruned) | Minimal hitting sets | z3 time |
|--------:|------:|--------------------|------------------------:|---------------------:|--------:|
| 1 | 5 | 2, 3 | 4 | 3 | 49 ms |
| 2 | 4 | 2, 3 | 4 | 3 | 21 ms |
| 3 | 2 | 1, 1 | 1 | 1 | 2 ms |
| 4 | 5 | 4, 4 | 7 | 4 | 33 ms |
| 5 | 5 | 5 | 5 | 5 | 33 ms |
| 6 | 7 | 6, 6 | 11 | 6 | 186 ms |
| 7 | 11 | 1, 3, 8 | 17 | 15 | 5,460 ms |

**Nodes created in the pruned BFS tree**

| Circuit | First | Smallest | Largest | Most shared | Random |
|--------:|------:|---------:|--------:|------------:|-------:|
| 1 | 6 | 6 | 8 | 6 | 8 |
| 2 | 6 | 6 | 8 | 6 | 8 |
| 3 | 3 | 3 | 3 | 3 | 3 |
| 4 | 9 | 9 | 9 | 9 | 9 |
| 5 | 6 | 6 | 6 | 6 | 6 |
| 6 | 13 | 13 | 13 | 13 | 13 |
| 7 | 21 | 21 | 52 | 23 | 37 |

**Totals over the seven circuits**

| Heuristic | Nodes created | Checks (BFS) | Checks (DFS) | Checks (unpruned) | Non-minimal leaves (DFS) | Non-minimal leaves (unpruned) |
|-----------|--------------:|-------------:|-------------:|------------------:|-------------------------:|------------------------------:|
| First | 64 | 117 | 132 | 143 | 7 | 12 |
| Smallest | 64 | 117 | 132 | 143 | 7 | 12 |
| Largest | 99 | 199 | 235 | 244 | 15 | 19 |
| Most shared | 66 | 123 | 138 | 149 | 7 | 12 |
| Random | 84 | 169 | 192 | 199 | 11 | 14 |

### Key findings
- The heuristic never changed the minimal hitting sets. It only changed the size of the tree and which non-minimal sets were listed.
- Smallest never needed more nodes than another heuristic. The difference was largest on circuit 7, with 21 nodes against 52 for largest. Smallest starts there with a conflict set of one component, and largest with one of eight.
- First gives the same tree as smallest on these circuits, because the conflict sets are already sorted by size.
- Pruning did not make the trees smaller on these circuits, but it saved 15% to 18% of the conflict set checks.
- With BFS every leaf of the pruned tree is minimal. DFS needed the final filter and 12% to 18% more checks.
- With m conflict sets of at most k components, the tree has O(k^m) nodes.
- Finding the conflict sets takes far longer than building the tree: z3 is called for all 2^n − 1 subsets of the n gates, which took 5.5 s on circuit 7, against 0.02 ms for the tree.

See `Diagnose_This_Report.pdf` in the parent folder for the full report.

## References
- de Moura, L., & Bjørner, N. (2008). Z3: An efficient SMT solver. In *Tools and Algorithms for the Construction and Analysis of Systems* (Lecture Notes in Computer Science, Vol. 4963, pp. 337–340). Springer. https://doi.org/10.1007/978-3-540-78800-3_24
- Greiner, R., Smith, B. A., & Wilkerson, R. W. (1989). A correction to the algorithm in Reiter's theory of diagnosis. *Artificial Intelligence, 41*(1), 79–88. https://doi.org/10.1016/0004-3702(89)90079-9
- Karp, R. M. (1972). Reducibility among combinatorial problems. In R. E. Miller & J. W. Thatcher (Eds.), *Complexity of Computer Computations* (pp. 85–103). Plenum Press. https://doi.org/10.1007/978-1-4684-2001-2_9
- Reiter, R. (1987). A theory of diagnosis from first principles. *Artificial Intelligence, 32*(1), 57–95. https://doi.org/10.1016/0004-3702(87)90062-2
