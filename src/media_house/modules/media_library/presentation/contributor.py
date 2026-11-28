"""What the Media Library module adds to the shell: a page, a menu and shortcuts."""

from collections.abc import Callable

from media_house.modules.media_library.presentation import strings
from media_house.modules.media_library.presentation.viewmodels.asset_vault_viewmodel import (
    AssetVaultViewModel,
)
from media_house.modules.media_library.presentation.viewmodels.media_library_viewmodel import (
    MediaLibraryViewModel,
)
from media_house.modules.media_library.presentation.views.asset_vault_view import AssetVaultView
from media_house.modules.media_library.presentation.views.media_library_view import MediaLibraryView
from media_house.presentation.extension import ActionContribution, UiRegistry, ViewContribution


class MediaLibraryUiContributor:
    def __init__(
        self,
        viewmodel_factory: Callable[[], MediaLibraryViewModel],
        vault_factory: Callable[[], AssetVaultViewModel] | None = None,
    ) -> None:
        self._viewmodel_factory = viewmodel_factory
        self._viewmodel: MediaLibraryViewModel | None = None
        self._vault_factory = vault_factory

    def contribute(self, registry: UiRegistry) -> None:
        registry.add_view(
            ViewContribution(
                "media_library.main",
                strings.NAV_TITLE,
                self._create_view,
                group="Create",
                order=10,
                description="Find, import and inspect your media assets",
            )
        )
        if self._vault_factory is not None:
            registry.add_view(
                ViewContribution(
                    "media_library.vault",
                    "Asset-Bibliothek",
                    self._create_vault,
                    group="Create",
                    order=11,
                    description="Logos, Packshots und Plates dauerhaft für alle Projekte",
                )
            )
        registry.add_action(
            ActionContribution(
                "media_library.refresh",
                strings.ACTION_REFRESH,
                strings.MENU,
                lambda: self._vm().refresh(),
                shortcut="F5",
            ),
        )

    def _vm(self) -> MediaLibraryViewModel:
        if self._viewmodel is None:
            self._viewmodel = self._viewmodel_factory()
        return self._viewmodel

    def _create_vault(self) -> AssetVaultView:
        factory = self._vault_factory
        if factory is None:  # pragma: no cover - the page is only registered with a factory
            raise RuntimeError("asset vault page without a view model")
        viewmodel = factory()
        view = AssetVaultView(viewmodel)
        viewmodel.refresh()
        return view

    def _create_view(self) -> MediaLibraryView:
        viewmodel = self._vm()
        view = MediaLibraryView(viewmodel)
        viewmodel.refresh()
        return view
