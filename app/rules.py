"""Rules that turn ONT indicator light readings into a routing decision.

The mappings follow common GPON conventions:
  Power - off means the ONT has no power.
  PON   - solid green means registered with the network. Blinking or off means not registered.
  LOS   - red (solid or blinking) means no optical signal reaches the ONT: a physical fibre fault.
  LAN   - green (solid or blinking) means an Ethernet link to the router.

ONT vendors and firmware differ. Check these mappings against the LED table
for the ONT models you support before relying on them in production.
"""

LED_STATES = ("off", "green_solid", "green_blink", "red_solid", "red_blink", "unknown")
RED_STATES = ("red_solid", "red_blink")
LINKED_STATES = ("green_solid", "green_blink")

OWNER_LABELS = {
    "frogfoot_physical": "Frogfoot NOC - log physical line fault",
    "frogfoot_registration": "Frogfoot - ONT registration / provisioning fault",
    "ont_hardware": "ONT hardware or power supply - log replacement request",
    "customer_site": "Customer site - cable between ONT and router",
    "isp": "ISP - router, PPPoE, Wi-Fi or billing",
    "senior": "Senior agent - unclear, hand over",
}

# Customer-facing sentence describing the next step. {isp} is filled in from settings.
NEXT_STEPS = {
    "frogfoot_physical": (
        "I'm logging a fault with our network team now so they can check the line to your home. "
        "I'll give you a reference number so you can follow up."
    ),
    "frogfoot_registration": (
        "Your fibre box needs to reconnect to our network properly. "
        "I'm logging a request with our network team to look at it."
    ),
    "ont_hardware": "Your fibre box may need replacing. I'm logging that request for you now.",
    "customer_site": (
        "The fibre side looks healthy. The problem is between your fibre box and your router, "
        "so let's work through that together."
    ),
    "isp": (
        "The fibre line looks healthy, so this one sits with {isp}. "
        "I'll share the details you need to reach them."
    ),
    "senior": (
        "I'm passing this to a senior colleague who will look at it more closely and get back to you."
    ),
}


def _check(cid, text, say=None):
    """A troubleshooting step. `text` is for the agent; `say` is customer-friendly wording (or None)."""
    return {"id": cid, "text": text, "say": say}


def _result(owner, fault, severity, summary, checks, isp_id, isp_name):
    return {
        "owner": owner,
        "owner_label": OWNER_LABELS[owner],
        "fault": fault,
        "severity": severity,
        "summary": summary,
        "checks": checks,
        "isp_id": isp_id,
        "isp_referral": isp_name if owner == "isp" else None,
        "next_step": NEXT_STEPS[owner].format(isp=isp_name),
    }


def diagnose(power, pon, los, lan, affected_customers=1, isp_id="other", isp_name="your internet provider"):
    """Return the routing decision for a set of light readings.

    Rules are checked in order and the first match wins:
      1. Any unreadable light            -> senior agent
      2. Power off                       -> ONT hardware / power
      3. LOS red                         -> Frogfoot NOC physical fault
      4. PON not solid green             -> Frogfoot registration / provisioning
      5. LAN not linked                  -> customer-site cable check
      6. Everything healthy              -> ISP (router, PPPoE, Wi-Fi, billing)
    """
    readings = {"power": power, "pon": pon, "los": los, "lan": lan}
    for light, state in readings.items():
        if state not in LED_STATES:
            raise ValueError(f"Unknown state for {light}: {state!r}")

    multi = affected_customers >= 2

    if "unknown" in readings.values():
        return _result(
            "senior",
            "Lights could not be read",
            "P4",
            "One or more lights could not be matched to a known state.",
            [
                _check(
                    "recheck_lights",
                    "Re-check each light with the customer: colour, and whether it is solid or blinking.",
                    "Could you tell me exactly what colour each light is, and whether it stays on or flashes?",
                ),
                _check("hand_over", "If it still does not match, hand over to a senior agent with the description.")
            ],
            isp_id,
            isp_name,
        )

    if power == "off":
        return _result(
            "ont_hardware",
            "No power to the ONT",
            "P1" if multi else "P4",
            (
                "Several customers report no power. Check for an area power outage first."
                if multi
                else "The ONT has no power, so its fibre lights cannot be read."
            ),
            [
                _check(
                    "power_socket",
                    "Confirm the adapter is firmly in the ONT and the wall socket is switched on. Try another socket.",
                    "Could you check the power adapter is firmly plugged into the box and the wall socket is switched on? Try another socket if you have one.",
                ),
                _check(
                    "power_adapter",
                    "If the matching adapter is available as a spare, swap it in. Never use an adapter from another device.",
                    "If you still have the original adapter, could you try that one?",
                ),
                _check(
                    "power_outage",
                    "Ask whether there is load-shedding or a power outage. If so, wait for power to return and allow a few minutes for the ONT to start.",
                    "Is there load-shedding or a power outage in your area right now?",
                ),
            ],
            isp_id,
            isp_name,
        )

    if los in RED_STATES:
        return _result(
            "frogfoot_physical",
            "Possible area fibre outage (loss of signal)" if multi else "Loss of signal on this line",
            "P1" if multi else "P2",
            (
                "Loss of signal reported on several lines together. Possible fibre fault affecting the area."
                if multi
                else "No optical signal reaches the ONT. A physical fault on the fibre line is the likely cause."
            ),
            [
                _check(
                    "fibre_visible",
                    "Look at the fibre cable from the wall box to the ONT for kinks, crushing or pulling. Do not open or touch the fibre connector.",
                    "Please look at the fibre cable running from the wall box to the box. Is it kinked, crushed or pulled loose?",
                ),
                _check(
                    "ont_seated",
                    "Confirm the ONT is firmly mounted and the fibre cable is fully seated at the ONT end. Do not force connectors.",
                    "Could you check the cable is firmly pushed into the box, without forcing it?",
                ),
                _check(
                    "power_cycle",
                    "Power-cycle the ONT: unplug for 60 seconds, plug back in, and allow a few minutes for the lights to settle.",
                    "Please unplug the box from the power for 60 seconds, plug it back in, and give it a few minutes. Let me know what the signal light does.",
                ),
                _check("neighbours", "Ask whether neighbours or the street are also offline."),
                _check("outage_notices", "Check Frogfoot outage notices for the suburb, if you can see them."),
            ],
            isp_id,
            isp_name,
        )

    if pon != "green_solid":
        return _result(
            "frogfoot_registration",
            "Several ONTs not registering together" if multi else "ONT not registering with the network",
            "P1" if multi else "P3",
            (
                "Several customers are not registering at the same time. Possible area-wide registration or network fault."
                if multi
                else "Power and fibre signal are present, but the ONT is not registering. Check the ONT is provisioned."
            ),
            [
                _check(
                    "power_cycle",
                    "Power-cycle the ONT: unplug for 60 seconds, plug back in, and allow a few minutes.",
                    "Please unplug the box from the power for 60 seconds, then plug it back in and give it a few minutes.",
                ),
                _check(
                    "wait_registration",
                    "If the PON light keeps blinking after about 10 minutes, the ONT is not registering. Log the fault rather than repeating resets.",
                ),
                _check(
                    "service_active",
                    "Confirm with the ISP that the service is active on the account, especially after a recent install or change.",
                ),
            ],
            isp_id,
            isp_name,
        )

    if lan not in LINKED_STATES:
        return _result(
            "customer_site",
            "No link from ONT to router",
            "P4",
            "Fibre registration looks good, but the ONT has no Ethernet link to the router.",
            [
                _check(
                    "patch_lead",
                    "Check the network cable from the ONT to the router is firmly connected at both ends.",
                    "Could you check the network cable between the fibre box and your router is firmly plugged in at both ends?",
                ),
                _check(
                    "router_power",
                    "Check the router has power and its lights are on.",
                    "Is your router switched on, with its lights showing?",
                ),
                _check(
                    "router_restart",
                    "Restart the router and wait for it to fully boot.",
                    "Could you restart your router and give it two minutes to start up?",
                ),
                _check(
                    "other_port",
                    "Try a different LAN port on the ONT if it has more than one, and a different cable if available.",
                ),
            ],
            isp_id,
            isp_name,
        )

    return _result(
        "isp",
        "Fibre healthy; likely ISP, router or Wi-Fi issue",
        "P4",
        f"All fibre lights look healthy. The fault is most likely with {isp_name}, the router or Wi-Fi.",
        [
            _check(
                "router_restart",
                "Restart the router and wait for it to fully boot.",
                "Could you restart your router and give it two minutes to start up?",
            ),
            _check(
                "wifi_or_wired",
                "Ask whether the problem happens on Wi-Fi only, or also on a cable connected straight to the router.",
                "Does it also fail when you connect a laptop straight to the router with a cable?",
            ),
            _check(
                "isp_account",
                "Ask the customer to check the ISP app or account for outages or account status. The ISP can check PPPoE login and billing.",
            ),
        ],
        isp_id,
        isp_name,
    )
