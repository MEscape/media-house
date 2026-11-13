"""Module registration: Spoken Truth owns no storage; the builder is pure."""

from media_house.core.modules import Container
from media_house.modules.spoken_truth.application.build_spoken_truth import BuildSpokenTruth
from media_house.modules.spoken_truth.application.contracts import SpokenTruthBuilder


class SpokenTruthModule:
    name: str = "spoken_truth"

    def register(self, container: Container) -> None:
        container.register_factory(SpokenTruthBuilder, lambda c: BuildSpokenTruth())
