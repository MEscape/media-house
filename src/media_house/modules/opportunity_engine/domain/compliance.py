"""Compliance rules as data, applied while curating (and again on rendered frames, later).

A candidate that breaks a hard rule is rejected with a reason; a rule that only asks for a tag or a
hold time becomes a *constraint* the placement must honour. Rules come from the brief
(``compliance/<brief>.json``): which catalog flags are forbidden, which constraints a flag carries,
which transitions are allowed.
"""

from dataclasses import dataclass, field

from media_house.modules.opportunity_engine.domain.model import CatalogEntry


@dataclass(frozen=True, slots=True)
class ComplianceRules:
    brief: str = ""
    forbidden_flags: frozenset[str] = frozenset()
    #: flag -> the constraint a placed item must satisfy (``tag:Symbolbild``).
    flag_constraints: dict[str, str] = field(default_factory=dict)
    #: catalog flag -> minimum hold in seconds.
    hold_min_s: dict[str, float] = field(default_factory=dict)
    #: When non-empty, a transition entry must be in this set.
    transition_allow: frozenset[str] = frozenset()
    #: Flags that only hold where the content is paper (a flyer, a note).
    paper_only_flag: str = "paper_content_only"
    #: Numbers that are not verified may not reach the final render.
    block_unverified_numbers: bool = True


@dataclass(frozen=True, slots=True)
class Check:
    allowed: bool
    constraints: tuple[str, ...] = ()
    hold_min: float = 0.0
    reason: str = ""


def check_entry(
    entry: CatalogEntry,
    rules: ComplianceRules,
    *,
    content_is_paper: bool = False,
) -> Check:
    bad = [f for f in entry.compliance_flags if f in rules.forbidden_flags]
    if bad:
        return Check(False, reason=f"forbidden by the brief: {', '.join(bad)}")
    if (
        "transition_set" in entry.compliance_flags
        and rules.transition_allow
        and entry.id not in rules.transition_allow
    ):
        return Check(False, reason="transition is not in the allowed set")
    if rules.paper_only_flag in entry.compliance_flags and not content_is_paper:
        return Check(False, reason="paper style, but the content here is not paper")
    constraints = tuple(
        rules.flag_constraints[f] for f in entry.compliance_flags if f in rules.flag_constraints
    )
    hold = max((rules.hold_min_s.get(f, 0.0) for f in entry.compliance_flags), default=0.0)
    return Check(True, constraints=constraints, hold_min=hold)
