"""Synthetic title lists with equal display strings and distinct span boundaries."""

from itertools import product

NAMES = (
    ("Amber", "Indigo", "Silver"),
    ("Willow", "Cedar", "Birch"),
    ("Comet", "Orbit", "Nova"),
    ("Quartz", "Jade", "Flint"),
    ("Lotus", "Iris", "Rose"),
    ("Wren", "Heron", "Finch"),
    ("Cello", "Viola", "Flute"),
    ("Coral", "Reef", "Tide"),
)

SYSTEM = (
    "Answer the question from the passage. Give only the requested answer, with no explanation."
)
FORMATS = {
    "open": "Give the exact titles in the order shown.",
    "joined": "Give the exact titles in the order shown, separated by a comma and a space. Do not add quotation marks or change punctuation inside any title.",
    "array": "Return only a JSON array of strings in the order shown. Use one string per title. Keep punctuation inside each title.",
}
MODEL = "glm-4.7"
LIMIT = 512


def inputs():
    for i, (a, b, c) in enumerate(NAMES):
        pairs = (
            ((a + ", " + b,), (a, b)),
            ((a + ", " + b, c), (a, b, c)),
            ((a, c + ", " + b), (a + ", " + c, b)),
        )
        for j, pair in enumerate(pairs):
            for side, mode in product(range(2), FORMATS):
                titles = pair[side]
                shown = " ".join(
                    f'The {k} selected title was "{title}".'
                    for k, title in zip(("first", "second", "third"), titles)
                )
                prompt = (
                    f"Passage: At a book fair, a panel selected {len(titles)} titles. {shown} "
                    'The title "Pine" was rejected.\n'
                    "Question: Which titles did the panel select? " + FORMATS[mode] + "\nAnswer:"
                )
                yield {
                    "id": f"{i}-{j}-{side}-{mode}",
                    "pair": 3 * i + j,
                    "side": side,
                    "format": mode,
                    "prompt": prompt,
                    "spans": list(titles),
                }
