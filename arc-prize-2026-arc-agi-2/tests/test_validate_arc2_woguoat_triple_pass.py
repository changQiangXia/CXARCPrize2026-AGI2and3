from src.validate_arc2_woguoat_triple_pass_candidate import validate


def test_woguoat_exact_control_validates():
    report = validate()

    assert report["ok"]
    assert report["notebook_sha256"] == (
        "97b69e53f6642f8f045380f40180773618c879b05dee7f4932822d06efcba3fb"
    )
    assert report["public_score"] == 31.94
