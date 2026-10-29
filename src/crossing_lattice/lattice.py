"""Integer axial geometry and induced triangular-lattice adjacency.

Adapted from QudeAnalog adjacency and footprint helpers; see UPSTREAM.md.
Changed: standalone validation and geometry, with no species or gadget definitions.
"""

from collections.abc import Mapping

from .graph import Graph, require_unit_weight

Coord = tuple[int, int]
RING = ((1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1))


def _coordinate(value: object) -> Coord:
    if (
        not isinstance(value, (tuple, list))
        or len(value) != 2
        or any(type(v) is not int for v in value)
    ):
        raise ValueError("coordinates must be integer (q, r) pairs")
    return tuple(value)


def validate_coordinates(coordinates: Mapping[str, Coord]) -> dict[str, Coord]:
    if not isinstance(coordinates, Mapping):
        raise ValueError("coordinates must map atom IDs to integer pairs")
    normalized: dict[str, Coord] = {}
    occupied: set[Coord] = set()
    for atom, value in coordinates.items():
        if not isinstance(atom, str) or not atom:
            raise ValueError("atom IDs must be nonempty strings")
        point = _coordinate(value)
        if point in occupied:
            raise ValueError("duplicate atom coordinate")
        occupied.add(point)
        normalized[atom] = point
    return dict(sorted(normalized.items()))


def rotate(point: Coord, turns: int = 1) -> Coord:
    """Rotate counterclockwise by integer multiples of 60 degrees."""
    q, r = _coordinate(point)
    if type(turns) is not int:
        raise ValueError("rotation turns must be an integer")
    for _ in range(turns % 6):
        q, r = -r, q + r
    return q, r


def translate(point: Coord, offset: Coord) -> Coord:
    q, r = _coordinate(point)
    dq, dr = _coordinate(offset)
    return q + dq, r + dr


def induced_graph(coordinates: Mapping[str, Coord]) -> Graph:
    """Derive every physical edge using the six lattice-neighbor steps."""
    sites = validate_coordinates(coordinates)
    by_site = {point: atom for atom, point in sites.items()}
    edges = set()
    for atom, (q, r) in sites.items():
        for dq, dr in RING:
            neighbor = by_site.get((q + dq, r + dr))
            if neighbor is not None and atom < neighbor:
                edges.add((atom, neighbor))
    return Graph(tuple(sites), tuple(edges))


def parse_layout(payload: object) -> dict[str, Coord]:
    if not isinstance(payload, dict) or set(payload) - {"schema_version", "atoms"}:
        raise ValueError("layout must contain atoms and optional schema_version")
    version = payload.get("schema_version", 1)
    if type(version) is not int or version != 1:
        raise ValueError("schema_version must be 1")
    if not isinstance(payload.get("atoms"), list):
        raise ValueError("layout.atoms must be an array")
    sites = {}
    for atom in payload["atoms"]:
        if not isinstance(atom, dict) or set(atom) - {"id", "q", "r", "weight"}:
            raise ValueError("atoms must contain id, q, r and optional unit weight")
        atom_id = atom.get("id")
        if not isinstance(atom_id, str) or not atom_id:
            raise ValueError("atom IDs must be nonempty strings")
        if atom_id in sites:
            raise ValueError("duplicate atom ID")
        require_unit_weight(atom.get("weight", 1))
        sites[atom_id] = (atom.get("q"), atom.get("r"))
    return validate_coordinates(sites)


def layout_to_dict(coordinates: Mapping[str, Coord]) -> dict:
    return {
        "schema_version": 1,
        "atoms": [
            {"id": atom, "q": q, "r": r, "weight": 1}
            for atom, (q, r) in validate_coordinates(coordinates).items()
        ],
    }
