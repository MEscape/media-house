"""Screenshot the Thumbnail Studio page with the demo home's real data (offscreen)."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSize
app_qt = QApplication(sys.argv)
from media_house.presentation.styling.theme import ThemeManager
from media_house.shared.configuration.settings import Theme
ThemeManager(app_qt, Theme.DARK)
from media_house.bootstrap.application import Application, StartupOptions
from media_house.shared.configuration import load_dotenv_file
from media_house.modules.media_library.application.contracts import MediaLibrary
from media_house.modules.thumbnail_design.application.contracts import ThumbnailStudioService, ReactionLibrary, ThumbnailExporter
from media_house.modules.control_center.application.creative_studio import CreativeStudio
from media_house.modules.control_center.presentation.viewmodels.studio_viewmodel import StudioViewModel, ReactionsViewModel
from media_house.modules.control_center.presentation.views.studio_view import CreateView, ReactionsView, ThumbnailStudioPage
from media_house.presentation.qt.dispatcher import UiDispatcher
from media_house.presentation.qt.job_bridge import UiJobRunner
from media_house.presentation.qt.status import StatusReporter
sys.path.insert(0, "tests/support"); sys.path.insert(0, ".")
from tests.support.fakes import ImmediateJobScheduler
core = Application.start(StartupOptions(env={**load_dotenv_file(Path(".env")), **os.environ}, home=Path("scratch/studio/home"), shared_installs=True))
c = core.container
studio = CreativeStudio(library=c.resolve(MediaLibrary), studio=c.resolve(ThumbnailStudioService), reactions=c.resolve(ReactionLibrary), exporter=c.resolve(ThumbnailExporter))
jobs = UiJobRunner(ImmediateJobScheduler(), UiDispatcher(), on_unhandled_error=print)
cvm, rvm = StudioViewModel(studio, jobs, StatusReporter()), ReactionsViewModel(studio, jobs)
create, react = CreateView(cvm), ReactionsView(rvm)
rvm.rows_changed.connect(cvm.reactions_changed.emit)
page = ThumbnailStudioPage(create, react, __import__("PySide6.QtWidgets").QtWidgets.QLabel("classic"))
page.resize(QSize(1600, 960)); page.show()
cvm.load(); rvm.load()
for _ in range(5): app_qt.processEvents()
create.title.setText("Golden Empire: das neue FEUERWERK bei Lidl"); create.title.editingFinished.emit()
pics = {create.product_pick.itemText(i): create.product_pick.itemData(i) for i in range(create.product_pick.count())}
box = next(v for k, v in pics.items() if k.startswith("box_cut"))
create.product_pick.setCurrentIndex(create.product_pick.findData(box)); create.add_product.click()
create.logo.setCurrentIndex(create.logo.findData(next(v for k, v in pics.items() if k.startswith("logo_lidl"))))
create.price.setText("29,99 €")
create.generate.click()
for _ in range(20): app_qt.processEvents()
page.grab().save("scratch/studio/_ui_create.png")
page.tabs.setCurrentIndex(1)
for _ in range(10): app_qt.processEvents()
react.grid.setCurrentRow(0)
for _ in range(5): app_qt.processEvents()
page.grab().save("scratch/studio/_ui_reactions.png")
print("error:", create.error.text())
core.shutdown()
