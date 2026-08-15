"""Verses the 1647 proof texts cite that the World English Bible does not have.

The Assembly worked from the Authorised Version, which follows the Textus
Receptus. WEB follows a modern critical text, so a handful of verses the divines
cited simply are not there -- the numbering skips them.

These are recorded rather than dropped. A reference that quietly loses a verse
looks complete in the app but is missing part of its warrant, and for a proof
text on baptism that matters. The app should render the reference with a note
instead of a blank.

Switching the shipped translation to the KJV would close every gap here, at the
cost of the modern language WEB was chosen for.
"""

# verse ID -> why it is absent from the World English Bible
KNOWN_GAPS = {
    "b:Acts.8.37": (
        "Absent from WEB, which follows the critical text; present in the KJV "
        "as the eunuch's confession before baptism. Cited by the Assembly at "
        "Q95 on who may be baptised."
    ),
}


def is_known_gap(verse_id: str) -> bool:
    return verse_id in KNOWN_GAPS


def reason(verse_id: str) -> str | None:
    return KNOWN_GAPS.get(verse_id)
