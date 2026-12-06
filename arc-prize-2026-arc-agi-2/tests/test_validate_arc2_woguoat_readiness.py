from src.validate_arc2_woguoat_pixel_astra_readiness import validate


def test_woguoat_pixel_astra_readiness():
    report = validate()

    assert not report["ready_for_user_matched_dev_review"]
    assert report["decision"] == "held_seed2_failed_replication"
    assert report["stress_seed2_decision"] == "kill_seed2_no_replication"
    assert report["private_paired_delta_points"] == 2.5
    assert report["authorization"] == {
        "kernel_push_authorized": False,
        "remote_dev_authorized": False,
        "competition_submission_authorized": False,
    }
