"""Exact Uno's C-index for discrete monthly times in O(n log n).

Pairs (i, j) are comparable when i has an event at month k and d_j > k.
Each pair is weighted by 1 / G(k)^2, where G is the Kaplan-Meier survival of
the censoring distribution (as in Uno et al. 2011 and sksurv). Ties in risk
count 0.5. Restricted to event times <= tau.
"""
import numpy as np


def censor_km(d, e, max_t):
    # G(t) = P(censoring time > t), product-limit over censored observations.
    g = np.ones(max_t + 1); s = 1.0
    for t in range(1, max_t + 1):
        at_risk = (d >= t).sum(); cens = ((d == t) & ~e).sum()
        if at_risk: s *= 1 - cens / at_risk
        g[t] = s
    return g


def uno_c(d, e, risk, tau=6):
    d = np.asarray(d, int); e = np.asarray(e, bool); risk = np.asarray(risk, float)
    g = censor_km(d, e, int(d.max()))
    num = den = 0.0
    for k in range(1, int(min(tau, d.max())) + 1):
        ev = risk[e & (d == k)]
        if not len(ev) or g[k] <= 0: continue
        later = np.sort(risk[d > k])
        if not len(later): continue
        below = np.searchsorted(later, ev, 'left'); equal = np.searchsorted(later, ev, 'right') - below
        w = 1.0 / g[k] ** 2
        num += w * (below.sum() + 0.5 * equal.sum()); den += w * len(ev) * len(later)
    return num / den if den else None
