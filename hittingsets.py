from collections import deque
from itertools import combinations
import random
import time


class HSTreeNode:
    """
    One node of the HS-tree.
    
    """

    def __init__(self, path_set, parent=None, edge_label=None):
        self.path_set = frozenset(path_set)
        self.parent = parent
        self.edge_label = edge_label
        self.label = None
        self.children = {}
        self.is_hitting_set = False
        self.is_closed = False
        self.reused_node = None

    @property
    def depth(self):
        """Depth of the node in the tree (= size of its path set)."""
        return len(self.path_set)

    def status(self):
        """Short human readable description of the node, used when printing the tree."""
        if self.is_hitting_set:
            return "HITTING SET " + format_set(self.path_set)
        if self.is_closed:
            return "closed (superset of a found hitting set)"
        if self.reused_node is not None:
            return "reused (same path set as an earlier node)"
        if self.label is not None:
            return "label " + format_set(self.label)
        return "unexpanded"


# ------------------------------------------------------------------ #
# Label selection heuristics
# ------------------------------------------------------------------ #

def first_conflict_set_heuristic(unhit_conflict_sets, rng):
    """Baseline: take the first unhit conflict set, in the order given."""
    return unhit_conflict_sets[0]


def smallest_conflict_set_heuristic(unhit_conflict_sets, rng):
    """Take the smallest unhit conflict set: it gives the fewest children (lowest branching factor)."""
    return min(unhit_conflict_sets, key=len)


def largest_conflict_set_heuristic(unhit_conflict_sets, rng):
    """Take the largest unhit conflict set: the opposite of 'smallest', used as a worst-case comparison."""
    return max(unhit_conflict_sets, key=len)


def most_shared_components_heuristic(unhit_conflict_sets, rng):
    """
    Take the conflict set whose components occur in the most unhit conflict sets
    (on average per component). Every edge out of such a node hits many conflict
    sets at once, so its subtrees end sooner. Ties go to the smaller conflict set.
    """
    component_frequency = {}
    for conflict_set in unhit_conflict_sets:
        for component in conflict_set:
            component_frequency[component] = component_frequency.get(component, 0) + 1

    def score(conflict_set):
        average_frequency = sum(component_frequency[c] for c in conflict_set) / len(conflict_set)
        return average_frequency, -len(conflict_set)

    return max(unhit_conflict_sets, key=score)


def random_conflict_set_heuristic(unhit_conflict_sets, rng):
    """Take a random unhit conflict set (seeded, so runs can be repeated)."""
    return rng.choice(unhit_conflict_sets)


HEURISTICS = {
    "first": first_conflict_set_heuristic,
    "smallest": smallest_conflict_set_heuristic,
    "largest": largest_conflict_set_heuristic,
    "most_shared": most_shared_components_heuristic,
    "random": random_conflict_set_heuristic,
}

EXPANSION_STRATEGIES = ("bfs", "dfs")

DEFAULT_HEURISTIC = "smallest"


# ------------------------------------------------------------------ #
# Helper functions
# ------------------------------------------------------------------ #

def format_set(components):
    """Format a set of components in sorted order, e.g. {A1, X1}."""
    return "{" + ", ".join(sorted(components)) + "}"


def sort_sets(sets):
    """Turn sets into sorted lists and sort them by size, then alphabetically (gives stable output)."""
    return sorted((sorted(s) for s in sets), key=lambda s: (len(s), s))


def is_hitting_set(candidate, conflict_sets):
    """True if the candidate shares at least one component with every conflict set."""
    candidate = set(candidate)
    return all(candidate & set(conflict_set) for conflict_set in conflict_sets)


def keep_minimal_sets(sets):
    """Remove duplicates and every set that is a proper superset of another set in the list."""
    unique_sets = set(frozenset(s) for s in sets)
    return [s for s in unique_sets if not any(other < s for other in unique_sets)]


def prepare_conflict_sets(conflict_sets):
    """
    Turn the conflict sets (lists of component names) into a list of frozensets,
    without duplicates and in their original order.
    """
    prepared = []
    for conflict_set in conflict_sets:
        conflict_set = frozenset(conflict_set)
        if conflict_set not in prepared:
            prepared.append(conflict_set)
    return prepared


# ------------------------------------------------------------------ #
# HS-tree construction
# ------------------------------------------------------------------ #

class HSTree:
    """
    Builds an HS-tree for a collection of conflict sets.

    """

    def __init__(self, conflict_sets, heuristic=DEFAULT_HEURISTIC, prune=True, strategy="bfs", seed=0):
        if heuristic not in HEURISTICS:
            raise ValueError(f"Unknown heuristic '{heuristic}', choose from {list(HEURISTICS)}")
        if strategy not in EXPANSION_STRATEGIES:
            raise ValueError(f"Unknown strategy '{strategy}', choose from {EXPANSION_STRATEGIES}")

        self.conflict_sets = prepare_conflict_sets(conflict_sets)
        self.heuristic_name = heuristic
        self.choose_label = HEURISTICS[heuristic]
        self.prune = prune
        self.strategy = strategy
        self.rng = random.Random(seed)

        self.root = HSTreeNode(frozenset())
        self.hitting_set_leaves = []    # nodes whose path set is a hitting set
        self.nodes_created = 1          # the root
        self.nodes_expanded = 0         # nodes that received a conflict set label
        self.nodes_closed = 0           # pruned by the closing rule
        self.nodes_reused = 0           # pruned by the reuse rule
        self.conflict_set_checks = 0    # number of (path set, conflict set) disjointness tests
        self.build_time = 0.0           # seconds

    def build(self):
        """Builds the tree and returns self, so calls can be chained."""
        start_time = time.perf_counter()

        # An empty conflict set can never be hit: there is no diagnosis at all.
        if any(len(conflict_set) == 0 for conflict_set in self.conflict_sets):
            self.build_time = time.perf_counter() - start_time
            return self

        # Path set -> first node with that path set (used by the reuse rule).
        nodes_by_path_set = {self.root.path_set: self.root}
        # Frontier of nodes still to process: a queue for BFS, a stack for DFS.
        frontier = deque([self.root])

        while frontier:
            node = frontier.popleft() if self.strategy == "bfs" else frontier.pop()

            # Closing rule: if a hitting set found earlier is a subset of h(n),
            # nothing below n can be a minimal hitting set.
            if self.prune and any(leaf.path_set <= node.path_set for leaf in self.hitting_set_leaves):
                node.is_closed = True
                self.nodes_closed += 1
                continue

            unhit_conflict_sets = self.find_unhit_conflict_sets(node.path_set)

            if not unhit_conflict_sets:
                # h(n) hits every conflict set: check-mark leaf.
                node.is_hitting_set = True
                self.hitting_set_leaves.append(node)
                continue

            node.label = self.choose_label(unhit_conflict_sets, self.rng)
            self.nodes_expanded += 1

            # Sorted, so the tree does not depend on Python's set ordering.
            # For DFS the children are pushed in reverse, so they are visited in sorted order.
            components = sorted(node.label)
            if self.strategy == "dfs":
                components.reverse()

            for component in components:
                child_path_set = node.path_set | {component}

                # Reuse rule: a node with the same path set already exists, so this
                # child would get an identical subtree. Point to it instead of expanding.
                if self.prune and child_path_set in nodes_by_path_set:
                    child = HSTreeNode(child_path_set, parent=node, edge_label=component)
                    child.reused_node = nodes_by_path_set[child_path_set]
                    node.children[component] = child
                    self.nodes_created += 1
                    self.nodes_reused += 1
                    continue

                child = HSTreeNode(child_path_set, parent=node, edge_label=component)
                node.children[component] = child
                nodes_by_path_set.setdefault(child_path_set, child)
                self.nodes_created += 1
                frontier.append(child)

        self.build_time = time.perf_counter() - start_time
        return self

    def find_unhit_conflict_sets(self, path_set):
        """Returns the conflict sets that are disjoint from the path set, in their original order."""
        self.conflict_set_checks += len(self.conflict_sets)
        return [conflict_set for conflict_set in self.conflict_sets if conflict_set.isdisjoint(path_set)]

    def found_hitting_sets(self):
        """Path sets of all hitting set leaves, without duplicates (may contain non-minimal sets)."""
        return list(set(leaf.path_set for leaf in self.hitting_set_leaves))

    def statistics(self):
        """Dictionary with the size of the tree and the effort it took to build it."""
        found = self.found_hitting_sets()
        minimal = keep_minimal_sets(found)
        return {
            "heuristic": self.heuristic_name,
            "strategy": self.strategy,
            "pruned": self.prune,
            "nodes_created": self.nodes_created,
            "nodes_expanded": self.nodes_expanded,
            "nodes_closed": self.nodes_closed,
            "nodes_reused": self.nodes_reused,
            "hitting_set_leaves": len(self.hitting_set_leaves),
            "distinct_hitting_sets": len(found),
            "non_minimal_leaves": len(found) - len(minimal),
            "conflict_set_checks": self.conflict_set_checks,
            "build_time_ms": self.build_time * 1000,
        }

    def to_text(self):
        """Text drawing of the tree, one node per line, children indented under their parent."""
        lines = []

        def add_node(node, prefix, is_last):
            edge = "root" if node.parent is None else node.edge_label
            connector = "" if node.parent is None else ("`-- " if is_last else "|-- ")
            lines.append(f"{prefix}{connector}{edge}: {node.status()}")
            child_prefix = prefix if node.parent is None else prefix + ("    " if is_last else "|   ")
            children = [node.children[c] for c in sorted(node.children)]
            for index, child in enumerate(children):
                add_node(child, child_prefix, index == len(children) - 1)

        add_node(self.root, "", True)
        return "\n".join(lines)


# ------------------------------------------------------------------ #
# Public interface
# ------------------------------------------------------------------ #

def find_all_hitting_sets(conflict_sets, heuristic=DEFAULT_HEURISTIC, strategy="bfs"):
    """
    Builds the complete (unpruned) HS-tree and returns the path sets of all of its
    hitting set leaves. 
    """
    tree = HSTree(conflict_sets, heuristic=heuristic, prune=False, strategy=strategy).build()
    return sort_sets(tree.found_hitting_sets())


def find_minimal_hitting_sets(conflict_sets, heuristic=DEFAULT_HEURISTIC, strategy="bfs"):
    """
    Builds the pruned HS-tree and returns the minimal hitting sets.

    """
    tree = HSTree(conflict_sets, heuristic=heuristic, prune=True, strategy=strategy).build()
    return sort_sets(keep_minimal_sets(tree.found_hitting_sets()))


def brute_force_minimal_hitting_sets(conflict_sets):
    """
    Try every subset of the components, from small to large, and keeps the hitting sets
    that have no smaller hitting set inside them. 
    """
    conflict_sets = prepare_conflict_sets(conflict_sets)
    if any(len(conflict_set) == 0 for conflict_set in conflict_sets):
        return []
    components = sorted(set().union(*conflict_sets))
    minimal = []
    for size in range(len(components) + 1):
        for candidate in combinations(components, size):
            candidate = frozenset(candidate)
            if any(found <= candidate for found in minimal):
                continue
            if is_hitting_set(candidate, conflict_sets):
                minimal.append(candidate)
    return sort_sets(minimal)


def run_hitting_set_algorithm(conflict_sets, heuristic=DEFAULT_HEURISTIC, strategy="bfs"):
    """
    Algorithm that handles the entire process from conflict sets to hitting sets

    """
    hitting_sets = find_all_hitting_sets(conflict_sets, heuristic, strategy)
    minimal_hitting_sets = find_minimal_hitting_sets(conflict_sets, heuristic, strategy)
    return hitting_sets, minimal_hitting_sets
