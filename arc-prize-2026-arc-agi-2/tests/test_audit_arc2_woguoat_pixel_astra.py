from src.audit_arc2_woguoat_pixel_astra_composite import audit


def test_woguoat_pixel_astra_replay():
    report = audit()

    assert report["ok"]
    assert report["pixel_plus_astra"]["delta_points"] > 1.6
    assert report["pixel_plus_astra"]["lost"] == []
