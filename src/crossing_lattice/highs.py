"""Optional general-purpose MIS solving through SciPy/HiGHS."""

from dataclasses import dataclass
from math import isfinite

from .graph import Graph
from .solver import Solution


@dataclass(frozen=True)
class HighsSolution(Solution):
    upper_bound: float
    mip_gap: float

    def to_dict(self) -> dict:
        return super().to_dict() | {
            "solver": "SciPy/HiGHS",
            "solver_result": {
                "status": 0,
                "objective": self.size,
                "upper_bound": self.upper_bound,
                "mip_gap": self.mip_gap,
            },
        }


def solve_mis_highs(graph: Graph, *, time_limit: float = 30) -> Solution:
    """Return a certified optimum; reject limited or invalid solver results.

    Only the graph is supplied to HiGHS, without source answers or offsets.
    SciPy is imported only when this optional backend is selected.
    """
    if isinstance(time_limit, bool) or not isfinite(time_limit) or time_limit <= 0:
        raise ValueError("time limit must be positive and finite")
    try:
        import numpy as np
        from scipy.optimize import Bounds, LinearConstraint, milp
        from scipy.sparse import coo_array
    except ImportError as error:
        raise ValueError("HiGHS requires SciPy; install triangular-mis[solve]") from error
    if not graph.nodes:
        return Solution(())
    index = {v: i for i, v in enumerate(graph.nodes)}
    rows = np.repeat(np.arange(len(graph.edges), dtype=np.int32), 2)
    columns = np.array([index[v] for edge in graph.edges for v in edge], dtype=np.int32)
    matrix = coo_array(
        (np.ones(len(columns)), (rows, columns)), shape=(len(graph.edges), len(graph.nodes))
    ).tocsc()
    result = milp(
        -np.ones(len(graph.nodes)),
        integrality=np.ones(len(graph.nodes)),
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(matrix, -np.inf, 1),
        options={"time_limit": time_limit, "mip_rel_gap": 0},
    )
    if result.status != 0 or result.x is None:
        raise ValueError(f"HiGHS did not certify an optimum: {result.message}")
    if len(result.x) != len(graph.nodes) or not np.all(np.isfinite(result.x)):
        raise ValueError("HiGHS returned an invalid witness vector")
    selected = tuple(v for v, x in zip(graph.nodes, result.x, strict=True) if x > 0.5)
    if not graph.is_independent(selected):
        raise ValueError("HiGHS returned an invalid independent set")
    values = (result.fun, result.mip_dual_bound, result.mip_gap)
    if any(value is None or not isfinite(value) for value in values):
        raise ValueError("HiGHS returned incomplete optimality evidence")
    if (
        abs(result.fun + len(selected)) > 1e-6
        or abs(result.mip_dual_bound + len(selected)) > 1e-6
        or result.mip_gap < 0
        or result.mip_gap > 1e-9
    ):
        raise ValueError("HiGHS objective and bound do not certify the selected set")
    return HighsSolution(selected, -float(result.mip_dual_bound), float(result.mip_gap))
