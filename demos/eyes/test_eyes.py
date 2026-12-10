"""Self-check for the eyes' people logic. Run from the repo root: python -m demos.eyes.test_eyes"""

from unittest import mock

from demos.eyes.main import MAX_EYES, Eyes


def settle(eyes, people, steps=60):
    for _ in range(steps):
        eyes.update_people(people)
        eyes.animate()
    return [e for e in eyes.eyes if e.want_open > 0]


screen = mock.Mock(width=48, height=48)
eyes = Eyes(None, None, screen)

assert len(settle(eyes, [])) == 2  # Nobody: two eyes wandering
one = settle(eyes, [(0.1, 0.4)])
assert len(one) == 2 and all(
    e.target[0] < 0 for e in one
)  # Both look left at the one person
two = settle(eyes, [(0.1, 0.4), (0.9, 0.4)])
assert (
    len(two) == 2 and two[0].target[0] < 0 < two[1].target[0]
)  # One each, not crossed
assert two[0].person != two[1].person
assert len(settle(eyes, [(0.1, 0.4), (0.5, 0.4), (0.9, 0.4)])) == 3  # A third eye opens
assert (
    len(settle(eyes, [(x / 10, 0.4) for x in range(MAX_EYES + 2)])) == MAX_EYES
)  # Capped
assert len(settle(eyes, [])) == 2  # Extra eyes close when people leave

# A person who moves a little keeps their id; someone far away is new
eyes.tracks = {}
eyes.update_people([(0.2, 0.4)])
first = dict(eyes.tracks)
eyes.update_people([(0.25, 0.4)])
assert eyes.tracks.keys() == first.keys()
eyes.update_people([(0.8, 0.4)])
assert eyes.tracks.keys() != first.keys()

print("eyes self-checks passed")
