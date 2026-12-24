"""Minimum-cost refuelling along a fixed route (optimal greedy)."""


class InfeasibleRouteError(ValueError):
    pass


def optimize(stations, total_miles, max_range=500, mpg=10):
    """stations: dicts with 'mile' and 'price', sorted by mile; the first is at mile 0.

    The tank starts empty. At each stop: if a cheaper station is in range, buy just
    enough to reach the first one. Otherwise buy enough to finish, or fill up and
    drive to the cheapest station in range.
    """
    if not stations or stations[0]["mile"] > 0:
        raise InfeasibleRouteError("No fuel available at the start")
    i, fuel_miles, stops = 0, 0.0, []  # fuel_miles = range left in the tank
    while True:
        here = stations[i]
        reach = here["mile"] + max_range
        ahead = []
        for j in range(i + 1, len(stations)):
            if stations[j]["mile"] > reach:
                break
            ahead.append(j)
        nxt = next((j for j in ahead if stations[j]["price"] < here["price"]), None)
        if nxt is not None:
            target = stations[nxt]["mile"] - here["mile"]
        elif total_miles <= reach:
            target = total_miles - here["mile"]
        elif ahead:
            nxt = min(ahead, key=lambda j: (stations[j]["price"], -stations[j]["mile"]))
            target = max_range
        else:
            raise InfeasibleRouteError(
                f"No fuel station within {max_range} miles after mile {here['mile']:.0f}")
        buy = max(0.0, target - fuel_miles)
        if buy > 1e-9:
            stops.append({**here, "gallons": buy / mpg, "cost": buy / mpg * here["price"]})
        if nxt is None:
            return stops
        fuel_miles += buy - (stations[nxt]["mile"] - here["mile"])
        i = nxt


def optimize_fewer_stops(stations, total_miles, max_range=500, mpg=10,
                         stop_penalty=5.0, bucket=25):
    """Minimise fuel cost plus a penalty per stop, so tiny top-ups are not worth it.

    Only the cheapest station in each `bucket` miles is considered (falls back to all
    stations if that leaves a gap). Between two stops it is always optimal either to
    fill up or to arrive empty, so a forward DP over (station, fuel left) is enough.
    """
    if not stations or stations[0]["mile"] > 0:
        raise InfeasibleRouteError("No fuel available at the start")
    if bucket:
        cheapest = {}
        for s in stations[1:]:
            key = int(s["mile"] // bucket)
            if key not in cheapest or s["price"] < cheapest[key]["price"]:
                cheapest[key] = s
        thinned = [stations[0], *sorted(cheapest.values(), key=lambda s: s["mile"])]
        try:
            return optimize_fewer_stops(thinned, total_miles, max_range, mpg, stop_penalty, 0)
        except InfeasibleRouteError:
            pass

    nodes = [s for s in stations if s["mile"] < total_miles]
    end = len(nodes)
    states = [{} for _ in range(end + 1)]  # fuel left -> (score, previous state, gallons)
    states[0][0.0] = (0.0, None, 0.0)
    for i, here in enumerate(nodes):
        for fuel, (score, _, _) in states[i].items():
            for j in range(i + 1, end + 1):
                dist = (total_miles if j == end else nodes[j]["mile"]) - here["mile"]
                if dist > max_range:
                    break
                options = []
                if fuel < dist:  # buy just enough to arrive empty
                    options.append((dist - fuel, 0.0))
                if j < end and fuel < max_range:  # fill the tank
                    options.append((max_range - fuel, round(max_range - dist, 6)))
                for miles, left in options:
                    new = score + miles / mpg * here["price"] + stop_penalty
                    if left not in states[j] or new < states[j][left][0]:
                        states[j][left] = (new, (i, fuel), miles / mpg)
    if not states[end]:
        raise InfeasibleRouteError(f"A gap between fuel stations exceeds {max_range} miles")
    node, stops = (end, min(states[end], key=lambda f: states[end][f][0])), []
    while node != (0, 0.0):
        _, previous, gallons = states[node[0]][node[1]]
        here = nodes[previous[0]]
        stops.append({**here, "gallons": gallons, "cost": gallons * here["price"]})
        node = previous
    return stops[::-1]
