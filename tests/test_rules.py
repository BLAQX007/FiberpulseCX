import pytest

from app.rules import diagnose


def test_power_off_goes_to_ont_hardware():
    d = diagnose("off", "off", "off", "off")
    assert d["owner"] == "ont_hardware"
    assert d["severity"] == "P4"


def test_single_loss_of_signal_goes_to_frogfoot_physical_p2():
    d = diagnose("green_solid", "off", "red_solid", "off", affected_customers=1)
    assert d["owner"] == "frogfoot_physical"
    assert d["severity"] == "P2"


def test_multiple_loss_of_signal_is_area_outage_p1():
    d = diagnose("green_solid", "off", "red_blink", "off", affected_customers=5)
    assert d["owner"] == "frogfoot_physical"
    assert d["severity"] == "P1"


def test_pon_blinking_without_los_goes_to_registration():
    d = diagnose("green_solid", "green_blink", "off", "off", affected_customers=1)
    assert d["owner"] == "frogfoot_registration"
    assert d["severity"] == "P3"


def test_pon_blinking_for_many_customers_is_p1():
    d = diagnose("green_solid", "green_blink", "off", "off", affected_customers=3)
    assert d["severity"] == "P1"


def test_fibre_fine_but_no_lan_goes_to_customer_site():
    d = diagnose("green_solid", "green_solid", "off", "off")
    assert d["owner"] == "customer_site"
    assert d["isp_referral"] is None


def test_all_healthy_goes_to_isp_with_referral():
    d = diagnose("green_solid", "green_solid", "off", "green_solid", isp_id="vox", isp_name="Vox")
    assert d["owner"] == "isp"
    assert d["isp_referral"] == "Vox"
    assert "Vox" in d["next_step"]


def test_unknown_light_goes_to_senior_agent():
    d = diagnose("green_solid", "unknown", "off", "green_solid")
    assert d["owner"] == "senior"


def test_invalid_state_raises():
    with pytest.raises(ValueError):
        diagnose("bogus", "off", "off", "off")


def test_every_result_has_checks_and_next_step():
    cases = [
        ("off", "off", "off", "off"),
        ("green_solid", "off", "red_solid", "off"),
        ("green_solid", "green_blink", "off", "off"),
        ("green_solid", "green_solid", "off", "off"),
        ("green_solid", "green_solid", "off", "green_solid"),
        ("unknown", "unknown", "unknown", "unknown"),
    ]
    for case in cases:
        d = diagnose(*case)
        assert d["checks"], case
        assert d["next_step"], case
        assert "{isp}" not in d["next_step"], case
