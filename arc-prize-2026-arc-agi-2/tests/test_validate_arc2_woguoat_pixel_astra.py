from src.validate_arc2_woguoat_pixel_astra_candidate import validate


def test_woguoat_pixel_astra_candidate_validates():
    report = validate()

    assert report["ok"]
    assert report["compiled_writefile_cells"] == [
        3,
        4,
        5,
        6,
        7,
        9,
        10,
        11,
    ]
