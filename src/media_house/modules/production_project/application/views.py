"""What a step needs to look at in a project, computed the same way everywhere."""

import re
from dataclasses import dataclass, replace

from media_house.modules.production_project.domain.brief import BriefModel, Fact
from media_house.modules.production_project.domain.claims import ScanContext
from media_house.modules.production_project.domain.comparisons import check_comparisons
from media_house.modules.production_project.domain.compliance import (
    Finding,
    LintContext,
    RuleKind,
    RuleSet,
    Stage,
    TimelineFacts,
    apply_overrides,
    compile_rules,
    lint_script,
    qc_timeline,
)
from media_house.modules.production_project.domain.craft import CraftReport, evaluate_script
from media_house.modules.production_project.domain.fact_gate import fact_risks
from media_house.modules.production_project.domain.facts import ProductRow, products
from media_house.modules.production_project.domain.grounding import BLOCKER, check_grounding
from media_house.modules.production_project.domain.numbers import fold
from media_house.modules.production_project.domain.profiles import (
    StoryProfile,
    profile_from_json,
    suggest_profile,
)
from media_house.modules.production_project.domain.project import Project
from media_house.modules.production_project.domain.script import Script, parse_script
from media_house.modules.production_project.domain.script_tools import (
    DEFAULT_WPM,
    SceneLength,
    estimate_lengths,
    resolve_script,
    total_seconds,
)
from media_house.modules.production_project.domain.slots import fill_values
from media_house.modules.production_project.domain.values import Severity
from media_house.modules.style_memory.application.contracts import Guidance

_COUNT_WORDS = {2: "zwei", 3: "drei", 4: "vier", 5: "fünf", 6: "sechs", 7: "sieben"}


@dataclass(frozen=True, slots=True)
class StyleFacts:
    """The slice of the creator's style the checks need."""

    wpm: float
    target_minutes: tuple[float, float]
    forbidden_techniques: tuple[str, ...]


def brief_of(project: Project) -> BriefModel | None:
    return project.brief


def rules_of(project: Project) -> RuleSet:
    return compile_rules(project.brief) if project.brief else RuleSet(())


def timeline_findings(
    project: Project, facts: TimelineFacts, guidance: Guidance
) -> tuple[Finding, ...]:
    """The timeline against the brief and the style (one place, so the gate and the context
    experiment judge a timeline the same way)."""
    brief = project.brief
    if brief is None:
        return ()
    flagged = (
        {e.asset_id or e.file for e in project.manifest.flagged()} if project.manifest else set()
    )
    profile = guidance.profile
    return qc_timeline(
        facts,
        rules_of(project),
        allowed_transitions=profile.allowed_transitions,
        forbidden_transitions=profile.forbidden_transitions,
        overlay_limit=profile.overlay_limit(project.settings.format),
        flagged_assets=flagged,
        forbidden_words=(),
        brief=brief,
    )


def rows_of(project: Project) -> tuple[ProductRow, ...]:
    return products(project.facts)


def scan_context(project: Project, style: StyleFacts) -> ScanContext:
    rules = rules_of(project)
    rows = rows_of(project)
    return ScanContext(
        client=project.settings.client,
        product_names=tuple(r.name for r in rows),
        scope_word=_COUNT_WORDS.get(len(rows), ""),
        extra_competitors=frozenset(c.casefold() for c in project.settings.competitors),
        forbidden_techniques=style.forbidden_techniques,
        no_comparison=rules.has(RuleKind.COMPETITOR) or not rules.rules,
        no_negative=rules.has(RuleKind.NEGATIVE) or not rules.rules,
        no_third_party_brands=rules.has(RuleKind.THIRD_PARTY_BRAND) or not rules.rules,
    )


def parsed_script(project: Project) -> Script:
    return parse_script(project.script) if project.script else Script(())


def spoken_script(project: Project) -> Script:
    """The script as it will be spoken: slots and facts put in, approved gates opened."""
    return resolve_script(
        parsed_script(project),
        slots=fill_values(project.slots),
        facts=project.facts,
        approvals=project.approvals,
    )


def lengths_of(project: Project, style: StyleFacts) -> tuple[SceneLength, ...]:
    return estimate_lengths(
        spoken_script(project), wpm=style.wpm or DEFAULT_WPM, off_blocks=project.off_blocks
    )


@dataclass(frozen=True, slots=True)
class ScriptReport:
    findings: tuple[Finding, ...]
    lengths: tuple[SceneLength, ...]
    seconds: float
    #: How the script sounds and holds attention (rules in ``domain/craft.py``); advisory.
    craft: CraftReport | None = None


def brief_evidence_facts(text: str) -> tuple[Fact, ...]:
    """Prices, dates and counted numbers that stand in the brief's own words, as facts for the
    number lint only: a number the brief says is not an invented one, even where the reader
    made no fact of it. (The per-product check in ``grounding`` does not use these.)"""
    out: list[Fact] = []
    seen: set[str] = set()
    for m in re.finditer(r"(\d{1,4}(?:[.,]\d{1,2})?)\s?(?:€|euro\b)", text, re.IGNORECASE):
        key = f"brief_price_{m.group(1)}"
        if key not in seen:
            seen.add(key)
            out.append(Fact(key, "Preis im Briefing", m.group(1), "€", None))
    for m in re.finditer(r"(?<!\d)(\d{1,2})\.\s?(\d{1,2})\.(?!\d)", text):
        day, month = int(m.group(1)), int(m.group(2))
        if 1 <= day <= 31 and 1 <= month <= 12 and f"d{day}.{month}" not in seen:
            seen.add(f"d{day}.{month}")
            out.append(
                Fact(
                    f"brief_date_{day}_{month}",
                    "Datum im Briefing",
                    f"2026-{month:02d}-{day:02d}",
                    "",
                    None,
                    kind="date",
                )
            )
    for m in re.finditer(
        r"(\d{1,4}(?:[.,]\d+)?)\s?(schuss|schüsse|stück|prozent|%)", text, re.IGNORECASE
    ):
        key = f"brief_count_{m.group(1)}"
        if key not in seen:
            seen.add(key)
            out.append(Fact(key, "Zahl im Briefing", m.group(1), "", None))
    return tuple(out)


def style_with_brief_target(project: Project, style: StyleFacts) -> StyleFacts:
    """The style as the checks and prompts use it.

    Length is NOT a goal (owner decision 2026-11-15: "length is not important"): neither the
    brief's nor the format's target minutes reach the prompt, the lint or the craft score, so a
    script is never stretched or cut to fit. The estimated length is still measured and shown.
    """
    return replace(style, target_minutes=(0.0, 0.0))


def profile_of(project: Project) -> StoryProfile:
    """The story profile in force: the stored one, else what the brief suggests."""
    return (
        profile_from_json(project.story_profile)
        or suggest_profile(
            project.brief_text, ideas=project.ideas, format_hint=project.settings.format
        ).profile
    )


def grounding_findings(spoken: Script, project: Project) -> tuple[Finding, ...]:
    """What the script says against the brief and the panel, per product (domain/grounding)."""
    return tuple(
        Finding(
            f"grounding.{i.kind}:{i.scene_id}:{fold(i.quote)[:40].replace(' ', '-')}",
            f"grounding.{i.kind}",
            Stage.SCRIPT,
            Severity.BLOCKER if i.severity == BLOCKER else Severity.WARNING,
            i.scene_id,
            i.quote,
            i.message,
            i.fix,
        )
        for i in (
            *check_grounding(spoken, project.facts, project.brief_text),
            *check_comparisons(spoken, project.facts),
        )
    )


def fact_findings(project: Project) -> tuple[Finding, ...]:
    """The fact gate's flags (``domain.fact_gate``) as script findings: a warning per sentence
    an independent model found not covered by the brief. A person replaces or keeps it."""
    if not project.fact_checks or not project.script:
        return ()
    return tuple(
        Finding(
            f"fact.unsupported:{r.where}:{fold(r.quote)[:40].replace(' ', '-')}",
            "fact.unsupported",
            Stage.SCRIPT,
            Severity.WARNING,
            r.where,
            r.quote,
            r.why,
            r.safe_alternative,
        )
        for r in fact_risks(project.fact_checks, parsed_script(project))
    )


def craft_report(project: Project, style: StyleFacts) -> CraftReport:
    """The craft evaluation of the script as it will be spoken."""
    style = style_with_brief_target(project, style)
    return evaluate_script(
        spoken_script(project),
        wpm=style.wpm or DEFAULT_WPM,
        target_minutes=style.target_minutes,
        profile=profile_of(project),
    )


def script_report(project: Project, style: StyleFacts) -> ScriptReport:
    """The live lint of a script and its length estimate."""
    style = style_with_brief_target(project, style)
    spoken = spoken_script(project)
    lengths = lengths_of(project, style)
    seconds = total_seconds(lengths)
    ctx = LintContext(
        rules_of(project),
        (*project.facts, *brief_evidence_facts(project.brief_text)),
        scan_context(project, style),
        wpm=style.wpm or DEFAULT_WPM,
        target_minutes=style.target_minutes,
    )
    found = (
        *lint_script(spoken, ctx, estimated_seconds=seconds),
        *grounding_findings(spoken, project),
        *fact_findings(project),
    )
    craft = evaluate_script(
        spoken,
        wpm=style.wpm or DEFAULT_WPM,
        target_minutes=style.target_minutes,
        profile=profile_of(project),
    )
    return ScriptReport(apply_overrides(found, project.overrides), lengths, seconds, craft)


def fact_map(facts: tuple[Fact, ...]) -> dict[str, Fact]:
    return {f.key: f for f in facts}


def style_facts_of(guidance: Guidance) -> StyleFacts:
    """The pace, target length and forbidden devices of the creator's style for this format."""
    profile = guidance.profile
    norm = profile.pacing_of(guidance.format)
    fmt = profile.format(guidance.format)
    return StyleFacts(
        wpm=norm.words_per_minute if norm else DEFAULT_WPM,
        target_minutes=(fmt.target_minutes_min, fmt.target_minutes_max) if fmt else (0.0, 0.0),
        forbidden_techniques=profile.forbidden_transitions,
    )
