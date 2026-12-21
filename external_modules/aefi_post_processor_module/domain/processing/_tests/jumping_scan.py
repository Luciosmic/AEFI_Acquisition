"""A noisy scan acquired line after line, to which known jumps are added: the synthetic case of the jump tests."""

import numpy as np

PRIMARY = np.array([-1070.0, -42.0, -137.0, -1.7, -1108.0, -39.0]) * 1e-3  # V: I and Q of x, y, z
JUMP = np.array([-7.5, -0.4, -14.2, -0.6, 16.4, 0.5]) * 1e-3
NOISE = 0.05e-3
LINES, POINTS = 60, 50


def scan(lines=LINES, points=POINTS, serpentine=True, seed=0):
    """The grid (points, lines, 6) and the acquisition rank of each node: y is the fast axis, an object in the middle."""
    j, i = np.mgrid[0:points, 0:lines]
    shape = np.exp(-((i - lines / 2) ** 2 + (j - points / 2) ** 2) / 40)[..., None]
    angles = np.repeat(np.arctan2(PRIMARY[1::2], PRIMARY[::2]), 2)  # the object answers in phase with the primary field
    field = np.array([30, 30, 5, 5, 12, 12]) * 1e-3 * np.where(np.arange(6) % 2, np.sin(angles), np.cos(angles))
    noise = NOISE * np.random.default_rng(seed).normal(size=(points, lines, 6))
    rank = i * points + (np.where(i % 2 == 0, j, points - 1 - j) if serpentine else j)
    return PRIMARY + shape * field + noise, rank.astype(float)


def with_jump(data, rank, first_point, jump=JUMP):
    """The scan whose level is shifted from the point numbered `first_point` on."""
    return data + (rank >= first_point)[..., None] * jump
