"""The brochure show's design system: one set of tokens every layer is drawn with.

Face cam, brochure, product cut-out and info card share ONE glow (colour, radius, strength),
ONE shadow, ONE corner radius family and ONE motion vocabulary, so the parts read as one
design. A retailer or channel changes the look by changing these tokens (from the visual style
engine's palette), never by special-casing a layer.

Rectangles are pixels of the delivery frame (x, y, w, h).
"""

from dataclasses import dataclass

type Rect = tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class Look:
    width: int = 1920
    height: int = 1080

    # --- layout ---------------------------------------------------------------------------
    #: Face cam in the brochure layouts (bottom left) and in the host layout (large).
    cam: Rect = (48.0, 404.0, 496.0, 624.0)
    cam_host: Rect = (96.0, 176.0, 680.0, 864.0)
    #: Where the brochure lives: beside the small cam, and beside the large cam.
    stage: Rect = (560.0, 40.0, 1320.0, 1000.0)
    stage_host: Rect = (880.0, 90.0, 960.0, 900.0)
    #: Product focus: the cut-out's box, and the info card under or beside it.
    hero: Rect = (760.0, 90.0, 760.0, 700.0)
    card: Rect = (1528.0, 300.0, 360.0, 380.0)
    #: Retailer logo (x, y, size) top left; the brochure/page chip sits beside it.
    brand: tuple[float, float, float] = (56.0, 40.0, 104.0)

    # --- one glow, one shadow, one radius family ------------------------------------------
    glow_rgb: tuple[int, int, int] = (255, 196, 92)
    glow_radius: float = 26.0
    glow_strength: float = 0.55
    shadow_radius: float = 34.0
    shadow_offset: float = 18.0
    shadow_strength: float = 0.6
    radius: float = 26.0
    #: Thin rim on the face cam frame (same colour as the glow).
    rim: float = 3.0

    # --- colour ---------------------------------------------------------------------------
    accent_rgb: tuple[int, int, int] = (227, 6, 19)
    ink_rgb: tuple[int, int, int] = (255, 255, 255)
    panel_rgb: tuple[int, int, int] = (16, 17, 22)
    #: Background plate: brightness, blur and vignette (the plate stays behind everything).
    plate_brightness: float = 0.55
    plate_blur: float = 6.0
    vignette: float = 0.55

    # --- motion ---------------------------------------------------------------------------
    move: float = 0.95
    slide: float = 0.8
    layout_change: float = 0.75
    focus_in: float = 0.55
    focus_out: float = 0.45
    focus_blur: float = 14.0
    focus_dim: float = 0.45
    #: Floating: amplitude (pixels at the whole-sheet view) and periods (seconds).
    float_px: float = 6.0
    float_periods: tuple[float, float] = (7.3, 5.1)
    #: How much of the brochure stage the product's focus box may fill.
    fill: float = 0.78
    max_zoom: float = 4.2

    #: Bump when the drawn picture changes for the same plan (cache identity).
    version: int = 2

    @classmethod
    def portrait(cls) -> "Look":
        """The same design for a 9:16 Short: face cam on top (faces carry a Short), the
        brochure below it, product focus over the brochure, brand and chip at the very top."""
        return cls(
            width=1080,
            height=1920,
            cam=(60.0, 150.0, 960.0, 720.0),
            cam_host=(60.0, 150.0, 960.0, 1180.0),
            stage=(40.0, 930.0, 1000.0, 950.0),
            stage_host=(190.0, 1390.0, 700.0, 480.0),
            hero=(70.0, 960.0, 620.0, 640.0),
            # below the caption band (y 0.62-0.72 of the frame): a caption line or its emoji never
            # lands on the name or the price
            card=(690.0, 1394.0, 340.0, 380.0),
            brand=(40.0, 34.0, 88.0),
            float_px=4.0,
            max_zoom=2.4,  # the brochure keeps about one size: no big push-ins between products
        )

    def tokens(self) -> dict[str, object]:
        """Everything that changes the picture (part of the render fingerprint)."""
        return {k: getattr(self, k) for k in self.__dataclass_fields__}
