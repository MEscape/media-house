"""Module registration: the gate is pure functions; nothing to register."""

from media_house.core.modules import Container


class StyleGateModule:
    name: str = "style_gate"

    def register(self, container: Container) -> None:
        return None
