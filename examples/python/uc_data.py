"""Shared identifiers and materialized UC case reader (standard library only)."""
from dataclasses import dataclass
from pathlib import Path
import csv

DATA = Path(__file__).resolve().parents[1] / "data/compass_16g/variants/16G-UC"
CASES = ("base", "no_reserve", "hand")
# Unit and second index for each named family. '-' means only n; terminal uses e.
VARIABLES = {
    "vOutput": ("MW", "g"), "vOutputAboveMin": ("MW", "t"),
    "vCommitment": ("1", "t"), "vStartup": ("1", "t"), "vShutdown": ("1", "t"),
    "vCharge": ("MW", "e"), "vStorage": ("MWh", "e"), "vSpillage": ("MWh", "e"),
    "vStorageMode": ("1", "e"), "vReserveUp": ("MW", "gu"),
    "vReserveDown": ("MW", "gd"), "vUnservedPower": ("MW", "-"),
}
ROWS = {
    "eBalance": ("MW", "-"), "eMaxOutput": ("MW", "g"),
    "eTotalOutput": ("MW", "t"), "eMaxOutput2ndBlock": ("MW", "t"),
    "eMinOutput2ndBlock": ("MW", "gd"), "eUCStrShut": ("1", "t"),
    "eStartupShutdownExclusive": ("1", "t"), "eRampUp": ("MW", "t"),
    "eRampDw": ("MW", "t"), "eMinUpTime": ("1", "t"), "eMinDownTime": ("1", "t"),
    "eInitialCommitment": ("1", "t"), "eOperReserveUp": ("MW", "-"),
    "eOperReserveDw": ("MW", "-"), "eReserveRampUp": ("MW", "gu"),
    "eReserveRampDown": ("MW", "gd"), "eESSInventory": ("MWh", "e"),
    "eStorageTerminal": ("MWh", "terminal"), "eChargeMode": ("MW", "e"),
    "eDischargeMode": ("MW", "e"),
}
UNITS = {
    "pExistingPowerCapacity":"MW", "pVariableCost":"EUR/MWh", "pMinOutput":"MW",
    "pFixedCost":"EUR/h", "pStartupCost":"EUR/event", "pShutdownCost":"EUR/event",
    "pRampUp":"MW/h", "pRampDown":"MW/h", "pMinUpTime":"h", "pMinDownTime":"h",
    "pInitialOutput":"MW", "pInitialUpTime":"h", "pInitialDownTime":"h",
    "pMaxCharge":"MW", "pInitialStorage":"MWh", "pMinStorage":"MWh",
    "pMaxStorage":"MWh", "pTerminalStorage":"MWh", "pDuration":"h", "pDemand":"MW",
    "pOperReserveUp":"MW", "pOperReserveDw":"MW", "pUnservedEnergyCost":"EUR/MWh",
    "pReserveActivationTime":"h", "pMaxOutput":"MW", "pEnergyInflow":"MWh",
}


def key(axis, idx):
    if axis == "terminal":
        return f"e={idx}"
    if axis == "-":
        return f"n={idx}"
    return f"n={idx[0]}|{axis}={idx[1]}"


@dataclass
class Case:
    label: str
    assets: dict
    time: dict
    profile: dict

    @property
    def n(self): return list(self.time)

    @property
    def g(self): return list(self.assets)

    @property
    def t(self): return [g for g in self.g if self.assets[g]["is_thermal"] == 1]

    @property
    def e(self): return [g for g in self.g if self.assets[g]["is_storage"] == 1]

    @property
    def gu(self): return [g for g in self.g if self.assets[g]["reserve_eligible"] == 1]

    @property
    def pump(self): return [g for g in self.e if self.assets[g]["pMaxCharge"] > 0]

    @property
    def hours(self):
        start, elapsed = {}, 0
        for n in self.n:
            start[n] = elapsed
            elapsed += self.time[n]["pDuration"]
        return start

    def a(self, g, field): return self.assets[g][field]

    def h(self, n, field): return self.time[n][field]

    def q(self, n, g, field): return self.profile[n, g][field]

    def input_rows(self):
        for records, axes in ((self.assets, ("g",)), (self.time, ("n",)),
                              (self.profile, ("n", "g"))):
            for index, record in records.items():
                idx = index if isinstance(index, tuple) else (index,)
                k = "|".join(f"{a}={v}" for a, v in zip(axes, idx))
                for field, value in record.items():
                    kind = "missing" if value is None else "text" if isinstance(value, str) else "number"
                    yield self.label, field, k, UNITS.get(field, "1"), kind, value


def load_case(label, directory=DATA):
    def read(name, keys):
        with (directory / f"{name}.csv").open(newline="", encoding="utf-8") as f:
            rows = {}
            for row in csv.DictReader(f):
                if row.pop("case_id") != label:
                    continue
                idx = tuple(row.pop(k) for k in keys)
                idx = idx[0] if len(idx) == 1 else idx
                if idx in rows:
                    raise ValueError(f"duplicate {name}: {idx}")
                rows[idx] = {k: (v if k == "technology" else float(v) if v else None)
                             for k, v in row.items()}
            return rows
    c = Case(label, read("assets", ["g"]), read("intervals", ["n"]),
             read("availability", ["n", "g"]))
    if not c.n or not c.g or set(c.profile) != {(n, g) for n in c.n for g in c.g}:
        raise ValueError(f"incomplete case {label}")
    return c


def cost_components(c, x):
    """Use the normalized solution keys; no dependence on either solver."""
    def v(name, n, g=None, axis="-"):
        return x[name, key(axis, n if g is None else (n, g))]
    return {
        "variable_cost": sum(c.h(n, "pDuration") * c.a(g, "pVariableCost") *
                             v("vOutput", n, g, "g") for n in c.n for g in c.g),
        "no_load_cost": sum(c.h(n, "pDuration") * c.a(g, "pFixedCost") *
                            v("vCommitment", n, g, "t") for n in c.n for g in c.t),
        "startup_cost": sum(c.a(g, "pStartupCost") * v("vStartup", n, g, "t")
                            for n in c.n for g in c.t),
        "shutdown_cost": sum(c.a(g, "pShutdownCost") * v("vShutdown", n, g, "t")
                             for n in c.n for g in c.t),
        "unserved_cost": sum(c.h(n, "pDuration") * c.h(n, "pUnservedEnergyCost") *
                             v("vUnservedPower", n) for n in c.n),
    }
