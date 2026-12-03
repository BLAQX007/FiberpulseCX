"""Customer reply templates (phone, chat/WhatsApp, email) and CRM/NOC ticket notes."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    SAST = ZoneInfo("Africa/Johannesburg")
except ZoneInfoNotFoundError:
    # No time zone database on this machine (common on Windows without tzdata).
    # South Africa has no daylight saving, so a fixed UTC+2 offset is correct.
    SAST = timezone(timedelta(hours=2))

MOOD_OPENERS = {
    "calm": "Thanks for your patience while we look into this.",
    "frustrated": (
        "I'm really sorry this has been so frustrating. Being without internet is hard, "
        "and I want to get it sorted for you."
    ),
    "wfh": (
        "I'm sorry this is landing on your working day. I know how much a stable connection "
        "matters right now, so I'll make sure this is clearly noted on your case."
    ),
}

MOOD_LABELS = {
    "calm": "Calm",
    "frustrated": "Frustrated",
    "wfh": "Working from home, affected",
}

LIGHT_LABELS = {
    "off": "off",
    "green_solid": "solid green",
    "green_blink": "blinking green",
    "red_solid": "solid red",
    "red_blink": "blinking red",
    "unknown": "unclear",
}


def _customer_steps(diag, limit=3):
    """Customer-safe wording for the first few checks that have it."""
    return [c["say"] for c in diag["checks"] if c.get("say")][:limit]


def _checks_block(steps):
    if not steps:
        return ""
    numbered = "\n".join(f"{i}. {step}" for i, step in enumerate(steps, 1))
    return f"Could we try these quick steps while I have you?\n{numbered}"


def _ref_line(ticket_ref):
    return f"Your reference number is {ticket_ref}." if ticket_ref else ""


def build_replies(case, diag, isp):
    """Return ready-to-send drafts for each channel, adapted to the customer's mood."""
    name = case.customer_name.strip()
    greeting = f"Hi {name}," if name else "Hi there,"
    opener = MOOD_OPENERS[case.mood]
    steps = _customer_steps(diag)
    ref = _ref_line(case.ticket_ref.strip())
    agent = case.agent_name.strip()

    phone = "\n\n".join(
        part
        for part in [
            opener,
            diag["next_step"],
            _checks_block(steps),
            ref,
            "Is there anything else I can help you with today?",
        ]
        if part
    )

    chat = "\n\n".join(
        part
        for part in [greeting, opener, diag["next_step"], _checks_block(steps), ref]
        if part
    )

    subject = "Your fibre connection"
    if case.ticket_ref.strip():
        subject += f" - ref {case.ticket_ref.strip()}"

    signoff = f"Kind regards,\n{agent}\nFrogfoot Customer Support" if agent else "Kind regards,\nFrogfoot Customer Support"
    email_body = "\n\n".join(
        part
        for part in [greeting, opener, diag["next_step"], _checks_block(steps), ref, signoff]
        if part
    )

    return {
        "phone": {"body": phone},
        "chat": {"body": chat},
        "email": {"subject": subject, "body": email_body},
    }


def build_note(case, diag, isp, settings):
    """Plain-text ticket note the agent can paste straight into the CRM or NOC fault log."""
    now = datetime.now(SAST).strftime("%Y-%m-%d %H:%M SAST")
    by_id = {c["id"]: c["text"] for c in diag["checks"]}
    done = [by_id[i] for i in case.checks_done if i in by_id]
    not_done = [c["text"] for c in diag["checks"] if c["id"] not in case.checks_done]

    lines = [
        f"FIBREPULSE CX NOTE - {now}",
        f"Suburb: {case.suburb.strip() or 'not given'}",
        f"Customer: {case.customer_name.strip() or 'not given'}",
        f"Ticket ref: {case.ticket_ref.strip() or 'not given'}",
        f"ONT serial: {case.ont_serial.strip() or 'not given'}",
        (
            "ONT lights: "
            f"Power {LIGHT_LABELS[case.power]}, "
            f"PON {LIGHT_LABELS[case.pon]}, "
            f"LOS {LIGHT_LABELS[case.los]}, "
            f"LAN {LIGHT_LABELS[case.lan]}"
        ),
        f"Customers affected: {case.affected_customers}",
        f"ISP: {isp['name']}",
        f"Customer mood: {MOOD_LABELS[case.mood]}",
        f"Diagnosis: {diag['fault']}",
        f"Severity: {diag['severity']} - {diag['sla']['label']} (target: {diag['sla']['target']})",
        f"Route to: {diag['owner_label']}",
        "Checks completed:",
    ]
    lines += [f"- {text}" for text in done] or ["- None"]
    lines.append("Checks not completed:")
    lines += [f"- {text}" for text in not_done] or ["- None"]
    lines.append(f"Customer told: {diag['next_step']}")
    lines.append(f"Logged by: {case.agent_name.strip() or 'not given'}")
    return "\n".join(lines)
