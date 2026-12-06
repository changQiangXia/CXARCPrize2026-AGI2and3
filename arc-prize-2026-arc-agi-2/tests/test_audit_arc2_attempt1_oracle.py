from src.audit_arc2_attempt1_oracle import audit


def test_attempt1_oracle_audit_counts_and_targets():
    report = audit()

    assert report["counts"] == {
        "nonprotected_outputs": 171,
        "attempt1_exact": 37,
        "attempt2_exact": 12,
        "either_incumbent_exact": 44,
        "neither_incumbent_exact": 127,
        "attempt1_wrong": 134,
        "attempt1_wrong_top4_oracle": 18,
        "attempt1_wrong_both_wrong_top4_oracle": 11,
    }
    assert report["top2_supermajority_net_new_hits"] == [
        "7ed72f31_0",
        "800d221b_0",
        "b5ca7ac4_0",
    ]
    assert len(report["remaining_lower_rank_targets"]) == 8
