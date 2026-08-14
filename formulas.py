import math

def epley(w, r):
    return w * (1 + r / 30)

def brzycki(w, r):
    if r >= 37:
        return None  # formula breaks down, denominator goes negative
    return w * 36 / (37 - r)

def lombardi(w, r):
    return w * (r ** 0.10)

def mayhew(w, r):
    return w / (0.522 + 0.419 * math.exp(-0.055 * r))

def wathan(w, r):
    return w / (0.488 + 0.538 * math.exp(-0.075 * r))


def estimate_1rm(weight, reps):
    """
    Returns (estimated_1rm, formulas_used, warning)
    Splits by rep bracket per LeSuer et al. accuracy findings.
    """
    if reps == 1:
        return weight, ["Direct (already a 1RM)"], None

    if reps <= 5:
        vals = [epley(weight, reps), brzycki(weight, reps), lombardi(weight, reps)]
        used = ["Epley", "Brzycki", "Lombardi"]
        warning = None

    elif reps <= 10:
        vals = [epley(weight, reps), mayhew(weight, reps), wathan(weight, reps)]
        used = ["Epley", "Mayhew", "Wathan"]
        warning = None

    elif reps <= 12:
        vals = [mayhew(weight, reps)]
        used = ["Mayhew"]
        warning = "Estimates beyond 10 reps carry significantly higher error (±15-20%). Treat this as a rough guide, not a programming-ready number."

    else:
        return None, [], "Rep count too high for reliable 1RM estimation. Formulas are not built for endurance ranges — try a heavier set with fewer reps."

    vals = [v for v in vals if v is not None]
    avg = sum(vals) / len(vals)
    return avg, used, warning