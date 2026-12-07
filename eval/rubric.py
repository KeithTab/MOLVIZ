"""Score reviews against the five dimensions in the project specification."""

WEIGHTS = {
    "readability": 0.25,
    "composition": 0.2,
    "lighting": 0.2,
    "color": 0.2,
    "artifacts": 0.15,
}


def score(review):
    if not isinstance(review, dict) or set(review) != set(WEIGHTS):
        raise ValueError("Supply one review for each of the five rubric dimensions")
    total = 0.0
    for dim, weight in WEIGHTS.items():
        item = review[dim]
        if not isinstance(item, dict) or not isinstance(item.get("reason"), str):
            raise ValueError(f"{dim}: supply a score and a reason")
        rating = item.get("score")
        if (
            type(rating) is not int
            or not 1 <= rating <= 5
            or not item["reason"].strip()
        ):
            raise ValueError(f"{dim}: supply an integer from 1 through 5 and a reason")
        total += rating * weight
    return round(total, 3)
