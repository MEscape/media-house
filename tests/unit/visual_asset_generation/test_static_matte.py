"""The static-camera matte: what moves in front of a locked-off scene is the person."""

import numpy as np

from media_house.modules.visual_asset_generation.infrastructure.static_matte import (
    clean_plate,
    person_mask,
)

H, W = 270, 480


def _scene() -> np.ndarray:
    rng = np.random.default_rng(3)
    base = np.full((H, W, 3), 90, np.uint8)
    base[:, W // 2 :] = 150  # a lit half
    return np.clip(base + rng.integers(-3, 4, base.shape), 0, 255).astype(np.uint8)


def _with_person(x: int) -> tuple[np.ndarray, np.ndarray]:
    frame = _scene().copy()
    frame[60:220, x : x + 80] = (20, 20, 20)
    matte = np.zeros((H, W), np.uint8)
    matte[60:220, x : x + 80] = 255
    return frame, matte


def test_the_clean_plate_is_the_scene_without_the_person() -> None:
    frames, mattes = zip(*(_with_person(x) for x in (20, 120, 220, 320)), strict=True)

    plate = clean_plate(list(frames), list(mattes))

    assert abs(int(plate[100, 60, 0]) - 90) <= 6  # where the person stood in the first sample


def test_what_differs_from_the_plate_near_the_person_is_masked_whole() -> None:
    frames, mattes = zip(*(_with_person(x) for x in (20, 120, 220, 320)), strict=True)
    plate = clean_plate(list(frames), list(mattes))
    reach = np.full((H, W), 255, np.uint8)
    frame, _ = _with_person(150)

    mask = person_mask(frame, plate, reach)

    assert mask[140, 190] == 255  # inside the person (a dark hoodie filled, no holes)
    assert mask[140, 20] == 0 and mask[20, 400] == 0  # the scene around stays unmasked


def test_a_change_far_from_where_the_person_has_been_is_not_the_person() -> None:
    frames, mattes = zip(*(_with_person(x) for x in (20, 120)), strict=True)
    plate = clean_plate(list(frames), list(mattes))
    reach = np.zeros((H, W), np.uint8)
    reach[:, :250] = 255
    frame, _ = _with_person(20)
    frame[100:160, 400:460] = (255, 0, 255)  # a PC light flickers on the far side

    assert person_mask(frame, plate, reach)[130, 430] == 0
