"""16G-AGG-U: exact enumeration of a small, controlled clustered UC example.

The operating grid is 20 MW; all other quantities are exact rational numbers.
The symmetry-aware search retains individual physical states. It is not an
implementation of the complete published Morales-España/Tejada MILP.
"""
import argparse
import csv
import hashlib
import io
import itertools
import json
from dataclasses import dataclass
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "variants"
HOURS = [(340, 20, 0), (300, 40, 0), (200, 20, 40), (260, 40, 20)]
INITIAL = ((200, 2), (80, 2))  # MW, signed hours online (ages capped at 2)
GRID = 20


@dataclass(frozen=True)
class Params:
    pmin: int
    pmax: int
    ramp: int
    event: int
    min_time: int
    variable: F
    fixed: F
    startup: F
    shutdown: F
    backup_cap: int
    backup_cost: F
    reserve_cost: F


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    uc = ROOT / "16G-UC"
    m = json.loads((uc / "manifest.json").read_text())
    for name, expected in m["generated_sha256"].items():
        assert sha(uc / name) == expected, f"Source mismatch: {name}"
    with (uc / "assets.csv").open(newline="") as stream:
        rows = {r["g"]: r for r in csv.DictReader(stream) if r["case_id"] == "base"}
    a, b = (rows[g] for g in ("CCGT_1", "CCGT_2"))
    for k in ("pExistingPowerCapacity", "pMinOutput", "pStartupCost", "pShutdownCost"):
        assert a[k] == b[k]
    mean = lambda k: (F(a[k])+F(b[k]))/2
    # Homogenise costs only for the two similar 200 MW units. Their original
    # ramp rates, zero minimum times and initially-off conditions are replaced
    # by deliberately restrictive synthetic values for the teaching variant.
    p = Params(int(a["pMinOutput"]), int(a["pExistingPowerCapacity"]), 40, 100, 2,
               mean("pVariableCost"), mean("pFixedCost"), F(a["pStartupCost"]),
               F(a["pShutdownCost"]), int(rows["OCGT_1"]["pExistingPowerCapacity"]),
               F(rows["OCGT_1"]["pVariableCost"]), F(10))
    assert (p.pmin, p.pmax, p.backup_cap) == (80, 200, 300)
    return p, m["generated_sha256"]


def balance(p, generation, online, starts, stops, lo, hi, hour):
    """Cheapest split of reserves between the cluster and flexible backup."""
    demand, up, down = hour
    backup = demand-generation
    if not 0 <= backup <= p.backup_cap:
        return None
    assert lo <= generation <= hi
    cluster_up = min(up, hi-generation)
    cluster_down = min(down, generation-lo)
    backup_up, backup_down = up-cluster_up, down-cluster_down
    if backup_up > p.backup_cap-backup or backup_down > backup:
        return None
    cost = (p.variable*generation+p.fixed*online+p.startup*starts+p.shutdown*stops
            +p.backup_cost*backup+p.reserve_cost*(backup_up+backup_down))
    record = (generation, online, starts, stops, backup, cluster_up, cluster_down,
              backup_up, backup_down, lo, hi, cost)
    return cost, record


def unit_options(p, state, step):
    previous, age = state
    if age > 0:
        if age >= p.min_time and previous <= p.event:
            yield (0, -1), 0, 0
        lo, hi = max(p.pmin, previous-p.ramp), min(p.pmax, previous+p.ramp)
        for output in range(lo, hi+1, step):
            yield (output, min(p.min_time, age+1)), lo, hi
    else:
        yield (0, max(-p.min_time, age-1)), 0, 0
        if age <= -p.min_time:
            for output in range(p.pmin, p.event+1, step):
                yield (output, 1), p.pmin, p.event


def individual_transitions(p, state, step):
    for options in itertools.product(*(unit_options(p, z, step) for z in state)):
        nxt = tuple(x[0] for x in options)
        lo, hi = (sum(x[k] for x in options) for k in (1, 2))
        generation = sum(x[0] for x in nxt)
        online = sum(x[1] > 0 for x in nxt)
        starts = sum(z[1] < 0 and a[1] > 0 for z, a in zip(state, nxt))
        stops = sum(z[1] > 0 and a[1] < 0 for z, a in zip(state, nxt))
        yield nxt, generation, online, starts, stops, lo, hi


def individual_step(p, state, hour, step):
    for nxt, g, u, s, z, lo, hi in individual_transitions(p, state, step):
        result = balance(p, g, u, s, z, lo, hi, hour)
        if result is not None:
            yield nxt, result[0], (*result[1], nxt)


def classic_bounds(p, prev, online, starts, stops):
    output, prev_online, old_starts, old_stops = prev
    if (old_starts+starts > online or old_stops+stops > 2-online
            or output > p.pmax*prev_online-(p.pmax-p.event)*stops):
        return None
    continuing = prev_online-stops
    lo = max(p.pmin*online,
             output-p.ramp*continuing-p.event*stops+p.pmin*starts)
    hi = min(p.pmax*online-(p.pmax-p.event)*starts,
             output+p.ramp*continuing+p.event*starts-p.pmin*stops)
    return lo, hi


def classic_step(p, state, hour, step):
    _, online, _, _ = state
    for starts in range(2-online+1):
        for stops in range(online+1):
            count = online+starts-stops
            bounds = classic_bounds(p, state, count, starts, stops)
            if bounds is None:
                continue
            lo, hi = bounds
            for g in range(lo, hi+1, step):
                result = balance(p, g, count, starts, stops, lo, hi, hour)
                if result is not None:
                    yield (g, count, starts, stops), result[0], (*result[1], ())


def solve(p, method, step=GRID):
    """Dynamic programming; state includes enough history for 2-hour minima."""
    state = (280, 2, 0, 0) if method == "Classic CUC" else INITIAL
    if method == "State-aware CUC":
        state = tuple(sorted(state))
    table = {state: (F(0), ())}
    counts = []
    for hour in HOURS:
        new = {}
        for current, (cost, history) in table.items():
            transitions = (classic_step if method == "Classic CUC" else individual_step)
            for nxt, increment, record in transitions(p, current, hour, step):
                if method == "State-aware CUC":
                    # Homogeneous units are interchangeable, but their
                    # individual output and elapsed on/off time are not lost.
                    nxt = tuple(sorted(nxt))
                key = (cost+increment, history+(record,))
                if nxt not in new or key < new[nxt]:
                    new[nxt] = key
        table = new
        assert table, f"Infeasible {method}"
        counts.append(len(table))
    objective, schedule = min(table.values())
    return objective, schedule, counts


def replay(p, schedule, step=GRID):
    """Find an individual-unit path matching every cluster decision."""
    possible = {INITIAL}
    counts = []
    for record in schedule:
        g, u, s, z, _, up, down, *_ = record
        reachable = set()
        for state in possible:
            for nxt, actual, count, starts, stops, lo, hi in individual_transitions(p, state, step):
                if ((actual, count, starts, stops) == (g, u, s, z)
                        and actual+up <= hi and actual-down >= lo):
                    reachable.add(nxt)
        possible = reachable
        counts.append(len(possible))
    return counts


def fmt(x):
    return f"{float(x):.6f}"


def csv_bytes(fields, rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(fields)
    writer.writerows(rows)
    return stream.getvalue().encode()


def generate():
    p, source_hashes = inputs()
    methods = ["Individual UC", "Classic CUC", "State-aware CUC"]
    summary, schedules, states, dispatch = [], [], [], []
    results = {}
    for method in methods:
        objective, schedule, counts = solve(p, method)
        # Verify the coarse-grid result against a finer (10 MW) grid.
        assert solve(p, method, GRID//2)[0] == objective, f"Grid sensitivity: {method}"
        replay_counts = replay(p, schedule)
        results[method] = (objective, schedule, counts, replay_counts)
        external_energy = sum(r[4] for r in schedule)
        external_reserve = sum(r[7]+r[8] for r in schedule)
        first_failure = next((f"n{i:03d}" for i,c in enumerate(replay_counts, 1) if c == 0), "")
        summary.append([method, fmt(objective), external_energy, external_reserve, sum(counts),
                        str(not first_failure).lower(), first_failure])
        # Track original physical unit labels in the state-aware replay. The
        # DP stores the order of the predecessor's slots; canonicalise after
        # each transition, retaining the mapping back to the original labels.
        labeled = [(z, i) for i,z in enumerate(INITIAL, 1)]
        if method == "State-aware CUC":
            labeled.sort()
        for i,(r,counts_i,replay_i) in enumerate(zip(schedule,counts,replay_counts),1):
            n = f"n{i:03d}"
            g,u,s,z,e,up,down,eu,ed,lo,hi,cost,nxt = r
            d,ru,rd=HOURS[i-1]
            assert g+e==d and up+eu==ru and down+ed==rd
            assert lo<=g-down<=g+up<=hi
            schedules.append([method,n,d,ru,rd,g,u,s,z,e,up,down,eu,ed,lo,hi,fmt(cost)])
            states.append([method,n,counts_i,replay_i])
            if nxt:
                # Allocate the aggregate reserves greedily to physically
                # feasible per-unit headroom/footroom in predecessor order.
                rem_up,rem_down=up,down
                following=[]
                for (old,j),target in zip(labeled,nxt):
                    opts={q:(a,b) for q,a,b in unit_options(p,old,GRID)}
                    lower,upper=opts[target]
                    out,age=target
                    ur=min(rem_up,upper-out);dr=min(rem_down,out-lower)
                    rem_up-=ur;rem_down-=dr
                    dispatch.append([method,n,f"CCGT_{j}",out,int(age>0),age,
                                     int(old[1]<0<age),int(old[1]>0>age),ur,dr])
                    following.append((target,j))
                assert rem_up==rem_down==0
                labeled=sorted(following) if method=="State-aware CUC" else following
    assert results["Individual UC"][0] == results["State-aware CUC"][0]
    assert results["Classic CUC"][0] < results["Individual UC"][0]
    assert all(results["Individual UC"][3]) and all(results["State-aware CUC"][3])
    assert results["Classic CUC"][3][0] == 0
    # Pure one-transition stress tests, independently of the four-hour solve.
    # First: both continuing at 200/80 MW. Second: both at 160/120 MW,
    # with one commanded shutdown. Both have the same aggregate 280 MW.
    classic = classic_bounds(p, (280,2,0,0), 2,0,0)
    physical = [x for x in individual_transitions(p,INITIAL,GRID) if x[2:5]==(2,0,0)]
    assert classic == (200,360)
    assert (min(x[5] for x in physical), max(x[6] for x in physical)) == (240,320)
    shutdown = classic_bounds(p,(280,2,0,0),1,0,1)
    assert shutdown is not None and shutdown[0]<=shutdown[1]
    assert not any(x[2:5]==(1,0,1) for x in individual_transitions(p,((160,2),(120,2)),GRID))
    files = {
        "summary.csv":csv_bytes(["method","cost_EUR","backup_energy_MWh","backup_reserve_MW_h",
                                  "reachable_states_sum","replay_feasible","first_failed_hour"],summary),
        "schedule.csv":csv_bytes(["method","n","residual_demand_MW","up_requirement_MW","down_requirement_MW",
                                   "cluster_output_MW","online_count","start_count","stop_count","backup_output_MW",
                                   "cluster_up_MW","cluster_down_MW","backup_up_MW","backup_down_MW",
                                   "cluster_lower_endpoint_MW","cluster_upper_endpoint_MW","cost_EUR"],schedules),
        "states.csv":csv_bytes(["method","n","reachable_optimisation_states","matching_individual_replay_states"],states),
        "individual_dispatch.csv":csv_bytes(["method","n","unit","output_MW","online","signed_age_h",
                                               "start","stop","up_MW","down_MW"],dispatch),
        "stress.csv":csv_bytes(["case","classic_lower_endpoint_MW","classic_upper_endpoint_MW",
                                 "individual_lower_endpoint_MW","individual_upper_endpoint_MW",
                                 "classic_feasible","individual_feasible"],[
            ["continue_200_80",200,360,240,320,"true","true"],
            ["shutdown_one_from_160_120",shutdown[0],shutdown[1],"","","true","false"],
        ]),
    }
    manifest = {"case_id":"16G-AGG-U","predecessor":"16G-UC",
                "source_assets":["CCGT_1","CCGT_2","OCGT_1 (capacity and marginal cost only)"],
                "source_sha256":source_hashes,
                "scope":"Controlled 4-hour residual-demand variant. Two homogeneous CCGTs; backup perfectly flexible. No other assets, storage, network, ENS, investment or reserve activation trajectory.",
                "parameters":{k:str(v) for k,v in vars(p).items()},
                "initial_unit_states":[list(z) for z in INITIAL],
                "hours_residual_demand_up_down_MW":HOURS,"duration_h":1,"dispatch_grid_MW":GRID,
                "verification_grid_MW":GRID//2,
                "assumptions":"Previous scheduled dispatch, not prior reserve activation; reserve endpoints within one-hour feasible interval; backup has headroom/footroom, no commitment, no fixed/start cost. Minimum times are enforced inside the horizon; no terminal target.",
                "symmetry":"State-aware CUC canonicalises the multiset of individual (output, signed age) states, preserving feasible transitions; not a full implementation of the published CUC MILP.",
                "tie_break":"Minimum total cost, then lexicographic sequence of decision tuples.",
                "generated_sha256":{k:hashlib.sha256(v).hexdigest() for k,v in files.items()}}
    files["manifest.json"]=(json.dumps(manifest,indent=2)+"\n").encode()
    return files


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    dest=ROOT/"16G-AGG-U"
    for name,content in generate().items():
        if args.check:
            assert (dest/name).read_bytes()==content, f"Stale artifact: {name}"
        else:
            dest.mkdir(parents=True,exist_ok=True)
            (dest/name).write_bytes(content)
    print("16G-AGG-U: three commitment comparisons, two stress cases, source hashes and grid/replay checks verified")


if __name__=="__main__":
    main()
