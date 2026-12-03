from app.messaging import build_note, build_replies
from app.rules import diagnose
from app.schemas import CaseInput

SETTINGS = {
    "sla": {"P2": {"label": "Single line loss of signal", "target": "TODO"}},
}


def _case(**overrides):
    base = dict(
        power="green_solid",
        pon="off",
        los="red_solid",
        lan="off",
        affected_customers=1,
        isp="vox",
        mood="frustrated",
        customer_name="Thandi",
        suburb="Sandton",
        ont_serial="HWTC12345678",
        ticket_ref="FP-1001",
        agent_name="Sam",
        checks_done=["power_cycle"],
    )
    base.update(overrides)
    return CaseInput(**base)


def _isp():
    return {"id": "vox", "name": "Vox"}


def test_replies_include_ticket_reference_and_mood_opener():
    case = _case()
    diag = diagnose(case.power, case.pon, case.los, case.lan)
    replies = build_replies(case, diag, _isp())
    assert "FP-1001" in replies["phone"]["body"]
    assert "really sorry" in replies["chat"]["body"]
    assert replies["email"]["subject"].endswith("FP-1001")
    assert replies["email"]["body"].startswith("Hi Thandi,")


def test_replies_use_customer_friendly_steps_only():
    case = _case()
    diag = diagnose(case.power, case.pon, case.los, case.lan)
    body = build_replies(case, diag, _isp())["phone"]["body"]
    assert "Look at the fibre cable" not in body  # agent-only wording stays out
    assert "unplug the box" in body


def test_note_lists_done_and_not_done_checks():
    case = _case()
    diag = diagnose(case.power, case.pon, case.los, case.lan)
    diag["sla"] = SETTINGS["sla"]["P2"]
    note = build_note(case, diag, _isp(), SETTINGS)
    assert "Suburb: Sandton" in note
    assert "ONT serial: HWTC12345678" in note
    assert "Checks completed:\n- Power-cycle the ONT" in note
    assert "Checks not completed:" in note
    assert "Logged by: Sam" in note
