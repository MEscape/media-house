"""Use case: recognised words (+ script) -> ``SpokenTruth``."""

from media_house.modules.spoken_truth.application.contracts import BuildSpokenTruthCommand
from media_house.modules.spoken_truth.domain.build import RawWord, build_spoken_truth
from media_house.modules.spoken_truth.domain.model import SpokenTruth
from media_house.modules.spoken_truth.domain.script import (
    parse_directions,
    parse_facts,
    parse_script,
)


class BuildSpokenTruth:
    def build(self, command: BuildSpokenTruthCommand) -> SpokenTruth:
        raw = [RawWord(w.text, w.start, w.end, w.confidence) for w in command.words]
        if not command.script_text:
            return build_spoken_truth(command.source_id, raw, cut_pause=command.cut_pause)
        scenes, tokens = parse_script(command.script_text)
        facts = parse_facts(command.script_text)
        return build_spoken_truth(
            command.source_id,
            raw,
            scenes=scenes,
            script_tokens=tokens,
            facts=facts,
            directions=parse_directions(command.script_text),
            cut_pause=command.cut_pause,
        )
