import pytest

from src.build_arc3_skyfall_direction_holdout import _checkpoint_indices


def test_dense_checkpoint_indices_include_early_states():
    assert list(
        _checkpoint_indices(
            6,
            start=1,
            stride=1,
            noop_only=False,
        )
    ) == [1, 2, 3, 4, 5]


def test_sparse_checkpoint_indices_preserve_existing_default_window():
    assert list(
        _checkpoint_indices(
            20,
            start=8,
            stride=8,
            noop_only=False,
        )
    ) == [8, 16]


def test_noop_checkpoints_scan_every_noninitial_action():
    assert list(
        _checkpoint_indices(
            5,
            start=8,
            stride=8,
            noop_only=True,
        )
    ) == [1, 2, 3, 4]


@pytest.mark.parametrize(
    ("start", "stride"),
    [(0, 1), (1, 0), (-1, 2), (2, -1)],
)
def test_checkpoint_parameters_must_be_positive(start, stride):
    with pytest.raises(ValueError):
        _checkpoint_indices(
            10,
            start=start,
            stride=stride,
            noop_only=False,
        )
