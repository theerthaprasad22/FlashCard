"""
Pure SM-2 algorithm implementation. Stateless, no framework dependencies.
1:1 port of the original Sm2Service.java.
"""
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass
class Sm2Result:
    new_easiness_factor: float
    new_interval_days: int
    new_repetitions: int
    next_review_at: date


def calculate(quality: int, easiness_factor: float, interval_days: int, repetitions: int) -> Sm2Result:
    """
    Calculate updated SM-2 values.

    quality: response quality 0-5
    easiness_factor: current EF (default 2.5)
    interval_days: current interval in days
    repetitions: number of successful reviews so far
    """
    new_ef = easiness_factor

    if quality < 3:
        # Forget: reset progress
        new_repetitions = 0
        new_interval = 1
    else:
        # Correct response: update EF
        ef_delta = 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)
        new_ef = max(1.3, easiness_factor + ef_delta)

        if repetitions == 0:
            new_interval = 1
        elif repetitions == 1:
            new_interval = 6
        else:
            new_interval = round(interval_days * new_ef)
        new_repetitions = repetitions + 1

    next_review = date.today() + timedelta(days=new_interval)
    return Sm2Result(new_ef, new_interval, new_repetitions, next_review)
