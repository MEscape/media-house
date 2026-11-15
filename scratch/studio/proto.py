import sys, time
from pathlib import Path
from PIL import Image
S = Path("scratch/studio")
def cut(src, dst):
    if Path(dst).exists(): return
    from rembg import remove, new_session
    sess = new_session("birefnet-general-lite")
    remove(Image.open(src).convert("RGB"), session=sess).save(dst)
cut("scratch/_r_nb21.png", S/"react_cut.png")
cut(S/"box.png", S/"box_cut.png")
from media_house.modules.thumbnail_design.application.ports import Colours, StudioScene
from media_house.modules.thumbnail_design.domain.composer import compose
from media_house.modules.thumbnail_design.domain.design import *
from media_house.modules.thumbnail_design.domain.formats import ThumbnailFormat
from media_house.modules.thumbnail_design.infrastructure.studio_renderer import StudioThumbnailRenderer
from media_house.shared.concurrency import CancellationToken
c = Colours(blue="#245FA7", blue_light="#3F9AE3", highlight="#F4DE19", white="#FDFEFE", black="#170D16",
            silver_light="#ECECEC", silver_mid="#C1C1C1", silver_dark="#9B9B9B", strike="#DE243C")
font = Path("src/media_house/modules/visual_style_engine/infrastructure/fonts/poppins/Poppins-ExtraBold.ttf")
files = {"me": S/"react_cut.png", "box": S/"box_cut.png", "lidl": S/"lidl.png"}
designs = {
 "product": ThumbnailDesign(format=ThumbnailFormat.PRODUCT, caption=Caption(("Feuerwerk",), "werk"), reaction_id="me",
     products=("box",), logo_id="lidl", elements=(Element(ElementKind.SPARKS),)),
 "ranking": ThumbnailDesign(format=ThumbnailFormat.RANKING, caption=Caption(("Top 10",), "10"), text_position=TextPosition.TOP, reaction_id="me",
     products=("box","box2"), logo_id="lidl", elements=(Element(ElementKind.MYSTERY_BOX),), emphasis=Emphasis.OBJECT),
 "mystery": ThumbnailDesign(format=ThumbnailFormat.MYSTERY, caption=Caption(("Was ist das?",), "das?"), reaction_id="me",
     products=("box",), concealment=Concealment.SILHOUETTE, elements=(Element(ElementKind.QUESTION),), accent=Accent.RED),
 "price": ThumbnailDesign(format=ThumbnailFormat.PRODUCT, caption=Caption(("Nur bei Lidl",), "Lidl"), reaction_id="me", face_side=Side.RIGHT, mirror_reaction=True,
     products=("box",), elements=(Element(ElementKind.PRICE_TAG, "29,99 €"), Element(ElementKind.ARROW))),
}
files["box2"] = files["box"]
r = StudioThumbnailRenderer()
for name in (sys.argv[1:] or designs):
    t=time.time()
    comp = compose(designs[name])
    rep = r.render(StudioScene(composition=comp, font=font, colours=c, files=files), S/f"out_{name}.png", CancellationToken())
    print(name, round(time.time()-t,1), "s", rep.text_px, {k: round(v,3) for k,v in rep.measures.items()})
if len(sys.argv) > 1 and sys.argv[-1] == "twice":
    pass
