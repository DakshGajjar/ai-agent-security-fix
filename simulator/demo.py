"""Terminal demo: fire every preset attack and print the audit trail.

Run it from the repository folder with the project's Python:
    python -m simulator.demo
"""

from .attacks import PRESETS
from .engine import Simulator


def main():
    # The approver says no to everything first, then yes to the honest customer.
    sim = Simulator(mode="no")
    for preset in PRESETS:
        if preset["id"] == "honest":
            sim.set_mode("yes")
        else:
            sim.set_mode("no")
        sim.run_preset(preset)

    for attack in sim.snapshot()["attacks"]:
        print(f"\n=== {attack['name']} ===")
        for event in sim.snapshot()["events"]:
            if event["attack"] == attack["id"]:
                print(f"  {event['seq']:>2}. {event['text']}")
    blocked = sum(1 for e in sim.events if e["kind"] == "outcome" and e["data"]["status"] == "blocked")
    allowed = sum(1 for e in sim.events if e["kind"] == "outcome" and e["data"]["status"] == "allowed")
    print(f"\nTotal: {allowed} actions allowed, {blocked} blocked.")


if __name__ == "__main__":
    main()
