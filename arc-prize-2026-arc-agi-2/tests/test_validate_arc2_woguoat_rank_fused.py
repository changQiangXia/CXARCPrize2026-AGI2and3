from src.validate_arc2_woguoat_rank_fused_candidate import validate


def test_woguoat_rank_fused_candidate_validates():
    report = validate()

    assert report["ok"]
    assert report["changed_cells"] == [4, 9]
    assert report["compiled_writefile_cells"] == [3, 4, 5, 6, 7]
