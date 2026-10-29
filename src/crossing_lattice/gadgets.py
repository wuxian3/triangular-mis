"""Certified unit-weight core graphs and their fixed triangular-lattice cell arms.

Geometry comes from the packaged verification records. No solver, upstream
package, or network access is needed to load it. Returned coordinates and paths
are immutable so a caller cannot change another compilation's geometry.
"""

import hashlib
import json
from collections.abc import Mapping
from functools import cache
from importlib.resources import files
from types import MappingProxyType

from .graph import Graph
from .lattice import Coord

KINDS = ("X25", "CE9")
PINS = ("p1", "p2", "p3", "p4")
DEFAULT_PROFILE = "compact"
PROFILES = ("compact", "baseline")
_PROFILE_RECORDS = MappingProxyType(
    {
        "compact": ("crossing-grid-v2", "cells-compact.json"),
        "baseline": ("crossing-grid-v1", "cells.json"),
    }
)


def _check_profile(profile: str) -> str:
    if not isinstance(profile, str) or profile not in PROFILES:
        raise ValueError(f"unknown layout profile: {profile!r}")
    return profile


def _check_kind(kind: str) -> None:
    if not isinstance(kind, str) or kind not in KINDS:
        raise ValueError(f"unknown gadget kind: {kind!r}")


@cache
def _data_bytes(profile: str) -> bytes:
    return files("crossing_lattice").joinpath("data", _PROFILE_RECORDS[profile][1]).read_bytes()


@cache
def _data(profile: str) -> dict:
    return json.loads(_data_bytes(profile))


def _record(kind: str, profile: str) -> dict:
    _check_kind(kind)
    return _data(_check_profile(profile))["gadgets"][kind]


def core(kind: str, *, profile: str = DEFAULT_PROFILE) -> Mapping[str, Coord]:
    """Return the core's atom IDs and coordinates relative to its cell center."""
    return MappingProxyType(
        {atom: tuple(point) for atom, point in _record(kind, profile)["core_coordinates"].items()}
    )


def arms(kind: str, *, profile: str = DEFAULT_PROFILE) -> Mapping[str, tuple[Coord, ...]]:
    """Return each even-edge arm, including its core pin and outer cell port."""
    return MappingProxyType(
        {
            pin: tuple(tuple(point) for point in path)
            for pin, path in _record(kind, profile)["arms"].items()
        }
    )


def target(kind: str) -> Graph:
    """Return two P3 channels, with the CE cross-channel endpoint conflict."""
    _check_kind(kind)
    edges = (("p1", "a"), ("a", "p3"), ("p2", "b"), ("b", "p4"))
    if kind == "CE9":
        edges += (("p1", "p4"),)
    return Graph(("p1", "p2", "p3", "p4", "a", "b"), edges)


def offset(kind: str) -> int:
    """Return the core MIS offset relative to its six-vertex logical target."""
    _check_kind(kind)
    # The cell-data offset also includes its arms; those belong to the compiler's
    # logical-path ledger, so only the certified core contribution belongs here.
    return 7 if kind == "X25" else 1


def data_hash(*, profile: str = DEFAULT_PROFILE) -> str:
    """Return the SHA256 of the exact packaged cell-data bytes used here."""
    return hashlib.sha256(_data_bytes(_check_profile(profile))).hexdigest()


def turn_path(*, profile: str = DEFAULT_PROFILE) -> tuple[Coord, ...]:
    """Return the profile's induced even-edge north-to-east diagonal turn."""
    return tuple(tuple(point) for point in _data(_check_profile(profile))["turn_path"])


def radius(profile: str = DEFAULT_PROFILE) -> int:
    """Return the distance from a cell center to each outer port."""
    return _data(_check_profile(profile))["L"]


def pitch(profile: str = DEFAULT_PROFILE) -> int:
    """Return the cell-center spacing, leaving one atom between adjacent ports."""
    return _data(_check_profile(profile))["pitch"]


def profile_algorithm(profile: str) -> str:
    """Identify the mapping algorithm tied to this exact geometry profile."""
    return _PROFILE_RECORDS[_check_profile(profile)][0]


def algorithm_profile(algorithm: str) -> str:
    """Resolve saved v1/v2 records without consulting the current default."""
    if isinstance(algorithm, str):
        for profile, (identifier, _) in _PROFILE_RECORDS.items():
            if algorithm == identifier:
                return profile
    raise ValueError(f"unsupported mapping algorithm: {algorithm!r}")


RADIUS = radius()
PITCH = pitch()
