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
        "as the eunuch's confession of faith before baptism. Cited by the "
        "Assembly wherever it treats who may be baptised."
    ),
}


# Verses WEB has, but numbers differently from the Authorised Version. These
# are not missing -- looking them up at the cited number finds nothing, while
# looking them up here finds the text the divines meant.
RELOCATED = {
    # The Romans doxology. WEB follows the Majority Text, which places it at the
    # end of chapter 14; the AV places it at the end of chapter 16.
    "b:Romans.16.25": "b:Romans.14.24",
    "b:Romans.16.26": "b:Romans.14.25",
    "b:Romans.16.27": "b:Romans.14.26",
}


def is_known_gap(verse_id: str) -> bool:
    return verse_id in KNOWN_GAPS


def reason(verse_id: str) -> str | None:
    return KNOWN_GAPS.get(verse_id)


def resolve(verse_ids: list[str]) -> tuple[list[str], list[dict]]:
    """Maps cited verse IDs onto where WEB actually carries the text.

    Returns the usable IDs plus a record of every substitution, so the app can
    cite the reference as the Assembly wrote it while reading the right verse.
    """
    resolved: list[str] = []
    moved: list[dict] = []
    for verse_id in verse_ids:
        target = RELOCATED.get(verse_id)
        if target:
            moved.append({"cited": verse_id, "found": target})
            resolved.append(target)
        else:
            resolved.append(verse_id)
    return resolved, moved
