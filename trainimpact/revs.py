"""Revision order: letters A..Z, AA.., then digits as integers."""


def kind(rev):
    if rev.isascii() and rev.isdigit():
        return "digit"
    if rev.isascii() and rev.isalpha() and rev.isupper():
        return "letter"
    return None


def compare(a, b):
    """Return -1, 0, 1, or None when the two revisions cannot be compared."""
    if a == b:
        return 0
    ka, kb = kind(a), kind(b)
    if ka is None or ka != kb:
        return None
    if ka == "digit":
        x, y = int(a), int(b)
    else:
        x, y = (len(a), a), (len(b), b)
    return (x > y) - (x < y)
