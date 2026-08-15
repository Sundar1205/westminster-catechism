"""Maps the 1647 text's book abbreviations onto the book names used in
HiddenWord's web_bible.txt, which are the strings verse IDs are built from.

The catechism uses Roman numerals for numbered books ("I Cor."), the Bible file
uses digits ("1 Corinthians"), so every numbered book needs both spellings.
Unknown abbreviations are an error, never a silent drop -- see refs.parse_ref.
"""

# Abbreviation (lowercased, trailing period stripped) -> web_bible.txt book name.
BOOKS = {
    "gen": "Genesis",
    "exod": "Exodus", "ex": "Exodus",
    "lev": "Leviticus",
    "num": "Numbers",
    "deut": "Deuteronomy",
    "josh": "Joshua",
    "judg": "Judges",
    "ruth": "Ruth",
    "i sam": "1 Samuel", "ii sam": "2 Samuel",
    "i kings": "1 Kings", "ii kings": "2 Kings",
    "i chron": "1 Chronicles", "ii chron": "2 Chronicles",
    "ezra": "Ezra",
    "neh": "Nehemiah",
    "esther": "Esther", "esth": "Esther",
    "job": "Job",
    "ps": "Psalm", "psa": "Psalm", "psalm": "Psalm", "psalms": "Psalm",
    "prov": "Proverbs",
    "eccles": "Ecclesiastes", "eccl": "Ecclesiastes",
    "song": "Song of Solomon", "cant": "Song of Solomon",
    "isa": "Isaiah", "is": "Isaiah",
    "jer": "Jeremiah",
    "lam": "Lamentations",
    "ezek": "Ezekiel",
    "dan": "Daniel",
    "hos": "Hosea",
    "joel": "Joel",
    "amos": "Amos",
    "obad": "Obadiah",
    "jonah": "Jonah",
    "micah": "Micah", "mic": "Micah",
    "nah": "Nahum",
    "hab": "Habakkuk",
    "zeph": "Zephaniah",
    "hag": "Haggai",
    "zech": "Zechariah",
    "mal": "Malachi",
    "matt": "Matthew", "mat": "Matthew",
    "mark": "Mark",
    "luke": "Luke",
    "john": "John",
    "acts": "Acts",
    "rom": "Romans",
    "i cor": "1 Corinthians", "ii cor": "2 Corinthians",
    "gal": "Galatians",
    "eph": "Ephesians",
    "phil": "Philippians", "philip": "Philippians",
    "philem": "Philemon", "phlm": "Philemon",
    "col": "Colossians",
    "i thess": "1 Thessalonians", "ii thess": "2 Thessalonians",
    "i tim": "1 Timothy", "ii tim": "2 Timothy",
    "titus": "Titus",
    "heb": "Hebrews",
    "james": "James", "jas": "James",
    "i pet": "1 Peter", "i peter": "1 Peter",
    "ii pet": "2 Peter", "ii peter": "2 Peter",
    "i john": "1 John", "ii john": "2 John", "iii john": "3 John",
    "jude": "Jude",
    "rev": "Revelation",
}


# In a one-chapter book a bare number is a verse, not a chapter: "III John 12"
# means 3 John verse 12. Parsed as a chapter it silently becomes a reference to
# a chapter that does not exist.
SINGLE_CHAPTER = {"Obadiah", "Philemon", "2 John", "3 John", "Jude"}


def normalise(token: str) -> str:
    """Lowercase, collapse spaces, drop periods -- 'II  Tim.' -> 'ii tim'."""
    return " ".join(token.replace(".", " ").lower().split())


def lookup(token: str) -> str | None:
    return BOOKS.get(normalise(token))
