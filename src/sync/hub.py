"""Syncthing hub-and-spoke plan for non-Git folders.

Device IDs and folder paths come from configuration. This module holds no
host-specific values.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field


@dataclass(frozen=True)
class FolderSpec:
    """A non-Git folder that Syncthing shares.

    `hot` marks the always-hot set that mobile spokes also receive.
    """

    folder_id: str
    path: str
    hot: bool = False


@dataclass(frozen=True)
class Topology:
    """Hub-and-spoke layout. Spokes sync only with the hub, never with each other."""

    hub: str
    spokes: tuple[str, ...]
    mobile: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        if self.hub in self.spokes:
            raise ValueError(f"hub {self.hub!r} cannot also be a spoke")
        if not self.mobile <= set(self.spokes):
            raise ValueError("mobile devices must be spokes")


def plan_devices(
    topology: Topology, folders: Sequence[FolderSpec]
) -> dict[str, list[dict[str, object]]]:
    """Return the Syncthing folder list each device should carry.

    The hub carries every folder shared with every spoke. A mobile spoke
    carries only hot folders. Every spoke lists only the hub as its peer.
    """
    plan: dict[str, list[dict[str, object]]] = {
        topology.hub: [
            {"id": f.folder_id, "path": f.path, "devices": list(topology.spokes)}
            for f in folders
        ]
    }
    for spoke in topology.spokes:
        selected = [f for f in folders if spoke not in topology.mobile or f.hot]
        plan[spoke] = [
            {"id": f.folder_id, "path": f.path, "devices": [topology.hub]}
            for f in selected
        ]
    return plan
