"""Story profile: the app proposes, the creator confirms or switches it before planning."""

from dataclasses import dataclass, replace

from media_house.modules.production_project.application.projects import ProjectCatalog
from media_house.modules.production_project.domain.profiles import (
    FORMS,
    TYPES,
    VOICES,
    StoryProfile,
    profile_from_json,
    profile_to_json,
    suggest_profile,
    valid,
)
from media_house.shared.errors import Err, NotFoundError, Ok, Result, ValidationError


@dataclass(frozen=True, slots=True)
class ProfileProposal:
    """What the panel shows: the profile in force, why, the alternatives, and whether a person
    confirmed it."""

    profile: StoryProfile
    reasons: tuple[str, ...]
    alternatives: tuple[StoryProfile, ...]
    confirmed: bool


def describe(profile: StoryProfile) -> str:
    return f"{TYPES[profile.type].label} | {VOICES[profile.voice].label} | {profile.form}"


class StoryProfiles:
    def __init__(self, projects: ProjectCatalog) -> None:
        self._projects = projects

    def suggest(self, project_id: str) -> Result[ProfileProposal, NotFoundError]:
        found = self._projects.get(project_id)
        if isinstance(found, Err):
            return found
        project = found.value
        stored = profile_from_json(project.story_profile)
        proposal = suggest_profile(
            project.brief_text, ideas=project.ideas, format_hint=project.settings.format
        )
        if stored is not None and project.profile_confirmed:
            return Ok(
                ProfileProposal(
                    stored, ("von dir bestätigt",), (proposal.profile, *proposal.alternatives), True
                )
            )
        return Ok(
            ProfileProposal(
                stored or proposal.profile,
                proposal.reasons,
                proposal.alternatives,
                False,
            )
        )

    def set(
        self, project_id: str, type_: str, voice: str, form: str
    ) -> Result[ProfileProposal, NotFoundError | ValidationError]:
        profile = StoryProfile(type_, voice, form)
        if not valid(profile):
            return Err(
                ValidationError(
                    "unknown profile",
                    user_message=(
                        f"Unbekanntes Profil. Typen: {', '.join(TYPES)}; Stimmen: "
                        f"{', '.join(VOICES)}; Formen: {', '.join(FORMS)}."
                    ),
                )
            )
        text = profile_to_json(profile)
        saved = self._projects.update(
            project_id,
            lambda p: replace(p, story_profile=text, profile_confirmed=True),
            audit=("set_profile", describe(profile)),
        )
        if isinstance(saved, Err):
            return Err(NotFoundError("no project", user_message="Dieses Projekt gibt es nicht."))
        return self.suggest(project_id)
