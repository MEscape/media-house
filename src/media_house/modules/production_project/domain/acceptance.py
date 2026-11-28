"""How much of a model-written script the owner kept: the measure behind "cost per accepted result".

Compared sentence by sentence (spoken, usable sentences) between the last model-written version
and the current script: unchanged = kept, close (similarity >= 0.6) = edited, gone = dropped, new
= added. Derived from the script versions on demand; nothing extra is stored.
"""

from dataclasses import dataclass
from difflib import SequenceMatcher

from media_house.modules.production_project.domain.project import Project
from media_house.modules.production_project.domain.script import Script, parse_script

_GENERATED = "Erzeugt ("
_EDITED_FROM = 0.6


@dataclass(frozen=True, slots=True)
class Acceptance:
    #: The model that wrote the compared version (``provider:model``).
    generator: str
    model_version: int
    model_sentences: int
    kept: int
    edited: int
    dropped: int
    added: int

    @property
    def kept_share(self) -> float:
        """Share of the model's sentences that survived unchanged."""
        return self.kept / self.model_sentences if self.model_sentences else 0.0


def _sentences(script: Script) -> list[str]:
    return [s.text.strip() for s in script.sentences if s.usable and s.text.strip()]


def compare(generator: str, version: int, model: Script, current: Script) -> Acceptance:
    before = _sentences(model)
    after = _sentences(current)
    unmatched = list(after)
    kept = edited = dropped = 0
    for sentence in before:
        if sentence in unmatched:
            unmatched.remove(sentence)
            kept += 1
            continue
        best, ratio = None, 0.0
        for candidate in unmatched:
            r = SequenceMatcher(None, sentence, candidate).ratio()
            if r > ratio:
                best, ratio = candidate, r
        if best is not None and ratio >= _EDITED_FROM:
            unmatched.remove(best)
            edited += 1
        else:
            dropped += 1
    return Acceptance(generator, version, len(before), kept, edited, dropped, len(unmatched))


def acceptance_of(project: Project) -> Acceptance | None:
    """The owner's acceptance of the latest model-written script, ``None`` without one."""
    version = next(
        (
            v
            for v in reversed(project.script_versions)
            if v.label.startswith(_GENERATED) and "deterministic" not in v.label
        ),
        None,
    )
    if version is None or not project.script:
        return None
    generator = version.label[len(_GENERATED) :].rstrip(")")
    return compare(
        generator, version.version, parse_script(version.text), parse_script(project.script)
    )
