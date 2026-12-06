from src.replay_arc2_woguoat_pixel_astra_local import _valid_grid


def test_local_replay_grid_validator():
    assert _valid_grid([[1, 2], [3, 4]])
    assert not _valid_grid([[1], [2, 3]])
    assert not _valid_grid([[10]])
