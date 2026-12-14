"""Helper for the Task 6 demo: inject / remove a deliberate validation defect.

    python scripts/demo_defect.py inject   # registration number no longer required
    python scripts/demo_defect.py fix      # restore the correct code
"""
import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / "services.py"
GOOD = '        "registration_number": "Registration number is required.",\n'
BAD = '        # DEFECT: registration number check removed on purpose\n'


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    text = TARGET.read_text(encoding="utf-8")
    if action == "inject" and GOOD in text:
        TARGET.write_text(text.replace(GOOD, BAD), encoding="utf-8")
    elif action == "fix" and BAD in text:
        TARGET.write_text(text.replace(BAD, GOOD), encoding="utf-8")
    elif action not in {"inject", "fix"}:
        sys.exit(__doc__)
    else:
        print(f"Nothing to do for '{action}'.")
        return
    print(f"services.py: {action} done.")


if __name__ == "__main__":
    main()
