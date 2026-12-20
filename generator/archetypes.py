from datetime import timedelta

ARCHETYPES = ("retail", "small business", "dormant", "new account", "high velocity")


def offset(i, j, rng):
    day = round(j * 89 / 24)
    if i % 5 == 2 and 2 <= j < 14:
        day = 5 + j // 4
    if i % 5 == 3:
        day = 60 + round(j * 29 / 24)
    if i % 5 == 4:
        day = (j // 5) * 21
    return timedelta(days=day, hours=8 + j % 5, minutes=rng.randrange(55))
