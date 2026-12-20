"""Read the common 16G-HYD selections and canonical electrical data."""
from __future__ import annotations
import csv
from dataclasses import dataclass
from pathlib import Path
from math import isfinite, isclose

ROOT = Path(__file__).resolve().parents[1] / "data/compass_16g"
CANONICAL = ROOT / "canonical"
VARIANT = ROOT / "variants/16G-HYD"
CASES = ("cyclic", "free_hydro", "extra_initial", "tree", "perfect_info", "physical_cyclic")
VARIABLES = {"vOutput":("MW","g"),"vCharge":("MW","e"),"vStorage":("MWh","e"),
             "vSpillage":("MWh","e"),"vUnservedPower":("MW",None),
             "vReservoirVolume":("hm3","r"),"vWaterRelease":("hm3","r"),"vWaterSpillage":("hm3","r")}
ROWS = {"eBalance":"MW", "eESSInventory":"MWh","eStoragePowerShare":"1",
        "eStorageTerminal":"MWh","eWaterBalance":"hm3","eHydroProduction":"MWh","eReservoirTerminal":"hm3"}
ASSET_UNITS = {"pExistingPowerCapacity":"MW","pVariableCost":"EUR/MWh","pMaxCharge":"MW",
               "pInitialStorage":"MWh","pMinStorage":"MWh","pMaxStorage":"MWh",
               "pChargeEfficiency":"1","pDischargeEfficiency":"1","pTerminalStorage":"MWh"}


def records(path):
    with path.open(newline="",encoding="utf-8") as f:
        return list(csv.DictReader(f))


def keyed(rows, *fields):
    result = {tuple(r[k] for k in fields):r for r in rows}
    if len(result)!=len(rows):
        raise ValueError(f"Duplicate keys: {fields}")
    return result


def number(value):
    value = float(value)
    if not isfinite(value) or value<0:
        raise ValueError(f"Expected finite nonnegative input; got {value}")
    return value


def index(node, axis=None, asset=None):
    sc,n=node
    return f"sc={sc}|n={n}" + (f"|{axis}={asset}" if axis else "")


@dataclass
class Study:
    label: str
    assets: dict
    nodes: dict
    previous: dict
    weights: dict
    sources: dict
    demand: dict
    duration: dict
    maximum: dict
    inflow: dict
    terminal: list
    shortage_cost: float
    reservoir: dict | None
    water_inflow: dict

    @property
    def r(self):
        return [] if self.reservoir is None else [self.reservoir["r"]]

    @property
    def hydro_g(self):
        return None if self.reservoir is None else self.reservoir["g"]

    @property
    def g(self):
        return list(self.assets)

    @property
    def e(self):
        return [g for g,a in self.assets.items() if a["is_storage"] and g!=self.hydro_g]

    @property
    def pump(self):
        return [g for g in self.e if self.assets[g]["pMaxCharge"]>0]

    def a(self,g,p):
        return self.assets[g][p]

    def input_rows(self):
        def row(name,idx,unit,value,kind="number"):
            return self.label,name,idx,unit,kind,value
        for g,a in self.assets.items():
            for p,unit in ASSET_UNITS.items():
                if p in a and (g!=self.hydro_g or p in ("pExistingPowerCapacity","pVariableCost")):
                    yield row(p,f"g={g}",unit,a[p])
            yield row("is_storage",f"g={g}","1",int(a["is_storage"]))
        yield row("pUnservedEnergyCost","-","EUR/MWh",self.shortage_cost)
        if self.reservoir:
            reservoir=self.reservoir; r=reservoir["r"]
            yield row("reservoir_asset",f"r={r}","1",reservoir["g"],"text")
            yield row("pHydroConversion",f"g={reservoir['g']}","MWh/hm3",reservoir["pHydroConversion"])
            for p in ("pInitialReservoirVolume","pMinReservoirVolume","pMaxReservoirVolume","pTerminalReservoirVolume"):
                yield row(p,f"r={r}","hm3",reservoir[p])
        for node in self.nodes:
            idx=index(node)
            prev=self.previous[node]
            yield row("pDemand",idx,"MW",self.demand[node])
            yield row("pDuration",idx,"h",self.duration[node])
            yield row("pScenarioProbability",idx,"1",self.weights[node])
            yield row("source_scenario",idx,"1",self.sources[node],"text")
            yield row("predecessor",idx,"1","initial" if prev is None else ":".join(prev),"text")
            for g in self.g:
                yield row("pMaxOutput",index(node,"g",g),"MW",self.maximum[node,g])
            for e in self.e:
                yield row("pEnergyInflow",index(node,"e",e),"MWh",self.inflow[node,e])
            for r in self.r:
                yield row("pWaterInflow",index(node,"r",r),"hm3",self.water_inflow[node,r])
        for node,g in self.terminal:
            yield row("terminal_active",index(node,"e",g),"1",1)


def load_study(label):
    if label not in CASES:
        raise ValueError(f"Unknown hydro case: {label}")
    policy, = [r for r in records(VARIANT/"cases.csv") if r["case_id"]==label]
    assets={}
    for raw in records(CANONICAL/"assets.csv"):
        g=raw["g"]
        if g in assets:
            raise ValueError(f"Duplicate asset {g}")
        a=assets[g]={"is_storage":raw["is_storage"]=="1",
                     "pExistingPowerCapacity":number(raw["pExistingPowerCapacity"]),
                     "pVariableCost":number(raw["pVariableCost"])}
        if a["is_storage"]:
            for p in ("pMaxCharge","pInitialStorage","pMinStorage","pMaxStorage","pDischargeEfficiency"):
                a[p]=number(raw[p])
            a["pChargeEfficiency"]=number(raw["pChargeEfficiency"] or "1")
            a["pTerminalStorage"]=a["pInitialStorage"]
            if g=="StorageHydro":
                a["pInitialStorage"]+=number(policy["extra_initial_mwh"])
            if not (0<a["pChargeEfficiency"]<=1 and 0<a["pDischargeEfficiency"]<=1 and
                    a["pMinStorage"]<=a["pInitialStorage"]<=a["pMaxStorage"]):
                raise ValueError(f"Invalid storage data: {g}")
    reservoir=None
    if policy["physical_volume"]=="1":
        raw,=records(VARIANT/"reservoirs.csv")
        reservoir={k:(v if k in ("r","g") else number(v)) for k,v in raw.items()}
        if reservoir["g"] not in assets or assets[reservoir["g"]]["pMaxCharge"]!=0 or not reservoir["pHydroConversion"]>0:
            raise ValueError("Physical reservoir needs a non-pumping hydro asset and a positive conversion")
        if not reservoir["pMinReservoirVolume"]<=reservoir["pInitialReservoirVolume"]<=reservoir["pMaxReservoirVolume"]:
            raise ValueError("Physical reservoir initial volume outside bounds")
    chron=records(CANONICAL/"intervals.csv")
    ns=[r["n"] for r in chron]
    dur={r["n"]:number(r["pDuration"]) for r in chron}
    tables={name:keyed(records(CANONICAL/f"{name}.csv"),"sc","n")
            for name in ("demand","maximum_output","run_of_river","storage_inflows")}
    nodes,previous,weights,sources,demand,duration,maximum,inflow={},{},{},{},{},{},{},{}
    for stage in records(VARIANT/"stages.csv"):
        if stage["case_id"]!=label:
            continue
        sc,source=stage["sc"],stage["source_scenario"]
        start,stop=ns.index(stage["first_n"]),ns.index(stage["last_n"])
        if start>stop or source not in ("WS003","WS021","WS029"):
            raise ValueError(f"Invalid stage: {stage}")
        parent=stage["parent_sc"]
        prev=(parent,ns[start-1]) if start else None
        if (start and (not parent or prev not in nodes)) or (not start and parent):
            raise ValueError(f"Invalid stage predecessor: {stage}")
        weight=number(stage["probability"])
        for n in ns[start:stop+1]:
            node=(sc,n)
            if node in nodes or not (0<weight<=1) or dur[n]<=0:
                raise ValueError(f"Invalid node: {node}")
            nodes[node]=None; previous[node]=prev; weights[node]=weight; sources[node]=source
            duration[node]=dur[n]
            k=source,n
            demand[node]=number(tables["demand"][k]["pDemand"])
            for g,a in assets.items():
                cap=a["pExistingPowerCapacity"]
                avail=tables["maximum_output"][k].get(g,str(cap))
                if g=="RunOfRiver":
                    avail=tables["run_of_river"][k]["inflow_power_mw"]
                maximum[node,g]=min(cap,number(avail))
                if a["is_storage"]:
                    inflow[node,g]=number(tables["storage_inflows"][k][g])
            prev=node
    for n in ns:
        if not isclose(sum(weights[node] for node in nodes if node[1]==n),1,abs_tol=1e-12):
            raise ValueError(f"Probability coverage error at {n}")
    terminal=[(node,g) for node in nodes if node[1]==ns[-1] for g,a in assets.items()
              if a["is_storage"] and not (policy["free_hydro"]=="1" and g!="Battery")]
    cost=number(records(CANONICAL/"system.csv")[0]["pUnservedEnergyCost"])
    water_inflow={}
    if reservoir:
        g,r=reservoir["g"],reservoir["r"]
        water_inflow={(node,r):inflow.pop((node,g))/reservoir["pHydroConversion"] for node in nodes}
        terminal=[(node,e) for node,e in terminal if e!=g]
    return Study(label,assets,nodes,previous,weights,sources,demand,duration,maximum,inflow,terminal,cost,reservoir,water_inflow)
