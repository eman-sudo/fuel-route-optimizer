import random

from django.test import SimpleTestCase

from routing.services.optimizer import InfeasibleRouteError, optimize, optimize_fewer_stops


def brute_force(stations, total, tank):
    """DP over fuel units (1 unit = 10 miles = 1 gallon)."""
    price = {s["mile"] // 10: s["price"] for s in stations}
    best = {0: 0}
    for x in range(total // 10):
        if x in price:
            for f in range(tank):
                if f in best:
                    c = best[f] + price[x]
                    best[f + 1] = min(c, best.get(f + 1, c))
        best = {f - 1: c for f, c in best.items() if f > 0}
    return min(best.values(), default=None)


class OptimizerTests(SimpleTestCase):
    def test_matches_brute_force(self):
        rng = random.Random(1)
        for _ in range(500):
            total = rng.randrange(1, 30) * 10
            miles = [0] + sorted(rng.sample(range(10, 300, 10), 8))
            st = [{"mile": m, "price": rng.randint(1, 9)} for m in miles if m < total]
            expected = brute_force(st, total, 5)
            if expected is None:
                with self.assertRaises(InfeasibleRouteError):
                    optimize(st, total, max_range=50)
            else:
                cost = sum(s["cost"] for s in optimize(st, total, max_range=50))
                self.assertAlmostEqual(cost, expected)

    def test_dp_matches_greedy_without_penalty(self):
        rng = random.Random(2)
        for _ in range(500):
            miles = [0] + sorted(rng.sample(range(10, 300, 10), 8))
            st = [{"mile": m, "price": rng.randint(1, 9)} for m in miles]
            try:
                expected = sum(s["cost"] for s in optimize(st, 300, max_range=50))
            except InfeasibleRouteError:
                continue
            got = optimize_fewer_stops(st, 300, max_range=50, stop_penalty=0, bucket=0)
            self.assertAlmostEqual(sum(s["cost"] for s in got), expected)

    def test_penalty_skips_tiny_saving(self):
        st = [{"mile": 0, "price": 3.0}, {"mile": 100, "price": 2.99}]
        self.assertEqual(len(optimize_fewer_stops(st, 400)), 1)
