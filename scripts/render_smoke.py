"""Clean Quarto render, check actual HTML outputs and test data invalidation.

Run only in a disposable checkout. The shared demand file is temporarily
changed by exactly 1 MW, restored byte-for-byte in finally, and the final
publishable render is always generated from restored data.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import subprocess
import sys
import time
from decimal import Decimal as D
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from book_references import pages
from group_references import check_grouped, reference_groups

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "examples/data/compass_16g/variants/16G-ED"
SITE = ROOT / "_site"
INTRO = Path("chapters/01-introduction")
ED = Path("chapters/02-economic-dispatch")
PAGES = {"python": ED / "index-examples-in-python.html",
         "julia": ED / "index-examples-in-julia.html"}
COST_TOL = D("0.00001")


class Page(HTMLParser):
    """Capture actual visible cell stdout and local link/anchor targets."""
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.links = []
        self.outputs = []
        self.output_depth = 0
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "a" and "href" in attrs:
            self.links.append(attrs["href"])
        if tag == "div":
            if self.output_depth:
                self.output_depth += 1
            elif "cell-output-stdout" in attrs.get("class", "").split():
                self.output_depth = 1

    def handle_endtag(self, tag):
        if tag == "div" and self.output_depth:
            self.output_depth -= 1
            if not self.output_depth:
                self.outputs.append("\n")

    def handle_data(self, data):
        if self.output_depth:
            self.outputs.append(data)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_metric(text, pattern, label):
    values = re.findall(pattern, text)
    require(len(values) == 1, f"{label}: expected precisely one rendered metric, got {values}")
    return D(values[0].replace(",", ""))


def read_outputs(site, demand, objective):
    """Distinguish actual executed stdout from the printed source code."""
    results = {}
    for language, relative in PAGES.items():
        page = Page(site / relative)
        output = "".join(page.outputs)
        require("Status: optimal" in output, f"{language}: no optimal rendered status")
        require("Status with excess demand: infeasible" in output, f"{language}: no infeasible rendered status")
        demand_actual = read_metric(output, r"Demand: ([\d,.]+) MW", language)
        cost = read_metric(output, r"Total cost: EUR ([\d,.]+)", language)
        require(abs(demand_actual - demand) <= COST_TOL, f"{language}: demand {demand_actual} != {demand}")
        require(abs(cost - objective) <= COST_TOL, f"{language}: cost {cost} != {objective}")
        results[language] = {"demand_MW": str(demand_actual), "cost_EUR": str(cost)}
        print(f"Rendered {language}: demand={demand_actual} MW, cost={cost} EUR", flush=True)
    return results


def link_target(site, relative, href):
    link = urlsplit(href)
    if link.scheme or link.netloc:
        return None
    path = unquote(link.path)
    if path.startswith("/COMPASS/"):
        target = site / path.removeprefix("/COMPASS/")
    elif path.startswith("/"):
        return None
    else:
        target = site / relative.parent / path if path else site / relative
    if target.is_dir():
        target /= "index.html"
    return target.resolve(), unquote(link.fragment)


def check_crossrefs(site, pages):
    """Verify local bibliography, equation and figure references."""
    count = 0
    for relative in pages:
        page = Page(site / relative)
        for href in page.links:
            target = link_target(site, relative, href)
            if target is None:
                continue
            path, fragment = target
            if fragment.startswith(("ref-", "eq-", "fig-", "tbl-", "sec-", "lst-")):
                require(path.is_file(), f"{relative}: missing cross-reference file {href}")
                require(fragment in Page(path).ids, f"{relative}: missing cross-reference anchor {href}")
                count += 1
    return count


def check_placeholders(chapter):
    for path in (ROOT / chapter).glob("*.qmd"):
        require(not re.search(r"<!--\s*TODO|\b\[INPUT REQUIRED:", path.read_text(), re.I),
                f"Unfinished placeholder in completed chapter: {path}")


def check_intro(site):
    """Verify Chapter 1 reaches both runnable examples, with resolved citations and figures."""
    relative = INTRO / "index.html"
    page = Page(site / relative)
    targets = {link_target(site, relative, href)[0] for href in page.links
               if link_target(site, relative, href)}
    for path in PAGES.values():
        require((site / path).resolve() in targets, f"Introduction missing link to {path}")
        require((site / path).is_file(), f"Introduction example target missing: {path}")
    for anchor in ("eq-intro-lp", "eq-intro-feasibility", "eq-intro-balance",
                   "fig-intro-dispatch"):
        require(anchor in page.ids, f"Introduction missing rendered anchor {anchor}")
    count = check_crossrefs(site, [relative])
    require(count > 0, "No introduction bibliography/equation/figure references were checked")
    check_placeholders(INTRO)
    print(f"Introduction navigation and {count} bibliography/equation/figure links verified", flush=True)
    return count


def check_uc(site):
    """Verify that both languages actually execute in the UC chapter."""
    relative = Path("chapters/03-unit-commitment/index.html")
    page = Page(site / relative)
    output = "".join(page.outputs)
    for language in ("Python", "Julia"):
        require(f"{language} UC status: optimal" in output, f"{language}: no rendered UC status")
        cost = read_metric(output, rf"{language} UC cost: EUR ([\d,.]+)", language)
        require(abs(cost - D(40000)) <= D("0.001"), f"{language}: incorrect UC cost {cost}")
    for anchor in ("eq-uc-objective", "eq-uc-balance", "eq-uc-transition", "eq-uc-storage",
                   "fig-uc-schedule"):
        require(anchor in page.ids, f"UC missing rendered anchor {anchor}")
    count = check_crossrefs(site, [relative])
    require(count > 0, "No UC bibliography/equation/figure references were checked")
    check_placeholders(relative.parent)
    print(f"UC: both rendered optima and {count} bibliography/equation/figure links verified", flush=True)
    return count


def check_sto(site):
    """Check actual stochastic results from both solved language suites."""
    relative = Path("chapters/04-stochastic-optimisation/index.html")
    page = Page(site / relative)
    output = "".join(page.outputs)
    expected = {"WS": D("256355.310913"), "EV": D("73831.661737"),
                "RP": D("794399.788815"), "EEV": D("5925997.547919"),
                "EVPI": D("538044.477902"), "VSS": D("5131597.759103")}
    for language in ("Python", "Julia"):
        for metric, reference in expected.items():
            cost = read_metric(output, rf"{language} STO {metric}: EUR ([\d,.]+)", language)
            require(abs(cost - reference) <= D("0.02"), f"{language}: incorrect {metric} {cost}")
    for anchor in ("eq-sto-probability", "eq-sto-objective", "eq-sto-nonanticipativity",
                   "eq-sto-metrics", "fig-sto-schedule"):
        require(anchor in page.ids, f"Stochastic UC missing rendered anchor {anchor}")
    count = check_crossrefs(site, [relative])
    require(count > 0, "No stochastic UC bibliography/equation/figure references were checked")
    check_placeholders(relative.parent)
    print(f"STO: both rendered solution metrics and {count} bibliography/equation/figure links verified", flush=True)
    return count


def check_hyd(site):
    """Verify actual rendered objectives, both water values and all cross-references."""
    relative = Path("chapters/05-hydrothermal-scheduling/index.html")
    page = Page(site / relative)
    output = "".join(page.outputs)
    fixture = json.loads((ROOT / "examples/validation/hyd_reference_objectives.json").read_text())
    for language in ("Python", "Julia"):
        for case, evidence in fixture.items():
            cost = read_metric(output, rf"{language} HYD {case}: EUR ([\d,.]+)", language)
            require(abs(cost-D(str(evidence["objective_eur"]))) <= D("0.02"), f"{language}: incorrect HYD {case} {cost}")
        for label, expected in (("finite difference: EUR/MWh", D("27")),
                                ("water value: EUR/MWh", D("27")),
                                ("water volume value: EUR/hm3", D("6750")),
                                ("EVPI: EUR", D(str(fixture["tree"]["objective_eur"]-fixture["perfect_info"]["objective_eur"])))):
            value = read_metric(output, rf"{language} HYD {label} ([\d,.]+)", language)
            require(abs(value-expected)<=D("0.02"), f"{language}: incorrect HYD {label}")
    for anchor in ("eq-hyd-objective","eq-hyd-balance","eq-hyd-inventory","eq-hyd-sharing",
                   "eq-hyd-terminal","eq-hyd-water","eq-hyd-production","eq-hyd-water-value","eq-hyd-evpi","fig-hyd-inventory"):
        require(anchor in page.ids, f"Hydrothermal missing rendered anchor {anchor}")
    count=check_crossrefs(site,[relative])
    require(count>0,"No hydrothermal bibliography/equation/figure references were checked")
    check_placeholders(relative.parent)
    print(f"HYD: both rendered suite objectives, LP water values, and {count} cross-references verified",flush=True)
    return count


def check_gep(site):
    """Verify live Pyomo and JuMP GEP solves and chapter references."""
    relative = Path("chapters/06-generation-expansion-planning/index.html")
    page = Page(site / relative)
    output = "".join(page.outputs)
    fixture = json.loads((ROOT / "examples/validation/gep_reference_objectives.json").read_text())
    for language in ("Python", "Julia"):
        for case, evidence in fixture.items():
            cost = read_metric(output, rf"{language} GEP {case}: EUR ([\d,.]+)", language)
            require(abs(cost-D(str(evidence["objective"]))) <= D("0.10"), f"{language}: incorrect GEP {case} {cost}")
    for anchor in ("eq-gep-weights","eq-gep-objective","eq-gep-build","eq-gep-stock",
                   "eq-gep-output","eq-gep-balance","fig-gep-investment"):
        require(anchor in page.ids, f"GEP missing rendered anchor {anchor}")
    count = check_crossrefs(site,[relative])
    require(count > 0, "No GEP bibliography/equation/figure references were checked")
    check_placeholders(relative.parent)
    print(f"GEP: both live solver objectives and {count} cross-references verified",flush=True)
    return count


def check_dec(site):
    """Check the live decomposition solves and rendered derivations."""
    relative = Path("chapters/07-decomposition-methods/index.html")
    page = Page(site / relative)
    output = "".join(page.outputs)
    fixture = json.loads((ROOT / "examples/validation/gep_reference_objectives.json").read_text())
    for language in ("Python", "Julia"):
        for method in ("benders_mono_mip", "benders_multi_mip", "cg_lp",
                       "branch_price", "lr_branch", "sddp_lp"):
            case = "relaxed" if method in ("cg_lp", "sddp_lp") else "base"
            value = read_metric(output, rf"{language} DEC {method}: EUR ([\d,.]+)", language)
            require(abs(value-D(str(fixture[case]["objective"]))) <= D("1.10"),
                    f"{language}: incorrect decomposition {method}: {value}")
    for anchor in ("eq-dec-direct", "eq-dec-benders-cut", "eq-dec-pricing",
                   "eq-dec-lagrangian", "eq-dec-bellman", "fig-dec-bounds"):
        require(anchor in page.ids, f"Decomposition missing rendered anchor {anchor}")
    count = check_crossrefs(site, [relative])
    require(count > 0, "No decomposition bibliography/equation/figure references checked")
    check_placeholders(relative.parent)
    print(f"DEC: both live solver objectives and {count} cross-references verified", flush=True)
    return count


def check_net(site):
    """Verify live network LP objectives and derivation anchors."""
    relative = Path("chapters/08-network-constrained/index.html")
    page = Page(site / relative)
    output = "".join(page.outputs)
    fixture = json.loads((ROOT / "examples/validation/network_reference_objectives.json").read_text())
    for language in ("Python", "Julia"):
        for case, expected in fixture.items():
            value = read_metric(output, rf"{language} NET {case}: EUR ([\d,.]+)", language)
            require(abs(value-D(str(expected["objective_eur"]))) <= D("0.001"),
                    f"{language}: incorrect network {case}: {value}")
    for anchor in ("eq-net-balance", "eq-net-dc", "eq-net-ptdf", "eq-net-lodf",
                   "eq-net-security", "fig-net-comparison", "fig-net-flows"):
        require(anchor in page.ids, f"Network chapter missing rendered anchor {anchor}")
    count = check_crossrefs(site, [relative])
    require(count > 0, "No network bibliography/equation/figure references checked")
    check_placeholders(relative.parent)
    print(f"NET: both live solver objectives and {count} cross-references verified", flush=True)
    return count


def check_tep(site):
    """Verify live transmission planning objectives and derivation anchors."""
    relative = Path("chapters/09-transmission-expansion-planning/index.html")
    page = Page(site / relative)
    output = "".join(page.outputs)
    fixture = json.loads((ROOT / "examples/validation/tep_reference_objectives.json").read_text())
    for language in ("Python", "Julia"):
        for case, expected in fixture.items():
            value = read_metric(output, rf"{language} TEP {case}: EUR ([\d,.]+)", language)
            require(abs(value-D(str(expected["objective_eur"]))) <= D("0.10"),
                    f"{language}: incorrect transmission planning {case}: {value}")
    for anchor in ("eq-tep-objective", "eq-tep-balance", "eq-tep-capacity", "eq-tep-disjunction",
                   "eq-tep-big-m", "fig-tep-network", "fig-tep-costs", "fig-tep-portfolios"):
        require(anchor in page.ids, f"TEP chapter missing rendered anchor {anchor}")
    count = check_crossrefs(site, [relative])
    require(count > 0, "No TEP bibliography/equation/figure references checked")
    check_placeholders(relative.parent)
    print(f"TEP: both live solver objectives and {count} cross-references verified", flush=True)
    return count



def check_agg_t(site):
    """Validate the indicative subsection and its source-based analytic example."""
    relative = Path("chapters/10-trade-off-modelling/index.html")
    page = Page(site / relative)
    for anchor in (
        "representative-periods", "sec-agg-t-basic", "sec-agg-t-clustering",
        "sec-agg-t-chronology", "sec-agg-t-advanced", "sec-agg-t-illustration",
        "sec-agg-t-guidance", "eq-agg-t-mean", "eq-agg-t-weight",
        "eq-agg-t-inventory", "eq-agg-t-blend", "eq-agg-t-firm",
        "eq-agg-t-replay", "fig-agg-t-process", "fig-agg-t-reconstruction",
        "tbl-agg-t-comparison",
    ):
        require(anchor in page.ids, f"Time aggregation missing rendered anchor {anchor}")
    for key in (
        "ramos2024GEP", "ramos2026Hydro", "openTEPESInputData",
        "pypsaTimeAggregation", "pypsaSnapshotWeights", "tsamClustering",
        "tsamRepresentations", "tsamSegmentation", "tsamExtremes",
        "tulipaClusteringConcepts", "tulipaClusteringTutorial",
        "hoffmann2020TimeAggregation", "teichgraeber2022TimeAggregation",
        "wogrin2014SystemStates", "kotzur2018SeasonalStorage",
        "tejada2018RepresentativeDays", "bahl2017RigorousAggregation",
        "neustroev2025Hull", "gao2025FlexibleTemporalResolution",
    ):
        require(any(urlsplit(href).fragment == f"ref-{key}" for href in page.links),
                f"Time aggregation missing bibliography reference {key}")
    path = ROOT / relative.parent / "01-representative-periods.qmd"
    source = path.read_text()
    require(not re.search(r"<!--\s*TODO|\b\[INPUT REQUIRED:", source, re.I),
            "Unfinished placeholder in time aggregation")
    require((site / relative.parent / "figures/agg-t-reconstruction.svg").is_file(),
            "Rendered time-aggregation figure missing")
    # Compare the displayed rounded numbers to the committed, audited results.
    csv_path = ROOT / "examples/data/compass_16g/variants/16G-AGG-T/summary.csv"
    with csv_path.open(newline="") as stream:
        records = list(csv.DictReader(stream))
    start = source.index("| Full hourly reference")
    end = source.index(": Indicative time aggregation benchmark", start)
    rows = [line.strip("|").split("|") for line in source[start:end].splitlines()
            if line.startswith("|")]
    require(len(rows) == len(records) == 8, "Time aggregation table row count differs")
    for row, record in zip(rows, records):
        observed = [D(cell.strip().replace(",", "")) for cell in row[1:]]
        expected = [
            D(record["model_steps"]), D(record["demand_MWh"]), D(record["firm_capacity_MW"]),
            D(record["replay_ENS_MWh"]), D(record["reduced_cost_EUR"]) / D(1_000_000),
            D(record["replay_cost_EUR"]) / D(1_000_000),
        ]
        tolerances = [D(0), D("0.5"), D("0.05"), D("0.05"), D("0.0005"), D("0.0005")]
        require(len(observed) == len(expected) and all(
            abs(a-b) <= tol for a,b,tol in zip(observed, expected, tolerances)
        ), f"Time aggregation table differs for {record['method']}")
    count = check_crossrefs(site, [relative])
    print(f"AGG-T: concept overview, eight analytic records, and {count} cross-references verified",
          flush=True)
    return count


def check_agg_n(site):
    """Check network reduction's rendered concepts and audited comparison."""
    relative = Path("chapters/10-trade-off-modelling/index.html")
    page = Page(site / relative)
    for anchor in (
        "network-reduction", "sec-agg-n-basic", "sec-agg-n-clustering",
        "sec-agg-n-physics", "sec-agg-n-advanced", "sec-agg-n-illustration",
        "sec-agg-n-guidance", "eq-agg-n-zone", "eq-agg-n-ttc", "eq-agg-n-kron",
        "eq-agg-n-replay", "fig-agg-n-process", "fig-agg-n-topology",
        "fig-agg-n-replay", "tbl-agg-n-comparison",
    ):
        require(anchor in page.ids, f"Network reduction missing rendered anchor {anchor}")
    for key in (
        "ramos2026TEP", "ramos2019TEPCases", "openTEPESInputData",
        "openTEPESMathematical", "pypsaNetworkClustering", "pypsaPowerFlow",
        "dorfler2013Kron", "ploussard2018NetworkReduction", "ploussard2020TEP",
        "lumbreras2017ZonalNodal", "tulipaNetworkReduction",
    ):
        require(any(urlsplit(href).fragment == f"ref-{key}" for href in page.links),
                f"Network reduction missing bibliography reference {key}")
    source = (ROOT / relative.parent / "02-network-reduction.qmd").read_text()
    require(not re.search(r"<!--\s*TODO|\b\[INPUT REQUIRED:", source, re.I),
            "Unfinished placeholder in network reduction")
    require((site / relative.parent / "figures/agg-n-replay.svg").is_file(),
            "Rendered network reduction figure missing")
    csv_path = ROOT / "examples/data/compass_16g/variants/16G-AGG-N/summary.csv"
    with csv_path.open(newline="") as stream:
        records = list(csv.DictReader(stream))
    start = source.index("| Full DC reference")
    end = source.index(": Indicative network reduction benchmark", start)
    rows = [line.strip("|").split("|") for line in source[start:end].splitlines()
            if line.startswith("|")]
    require(len(rows) == len(records) == 6, "Network reduction table row count differs")
    for row, record in zip(rows, records):
        require(row[0].strip() == record["method"], "Network method label differs")
        observed = [D(cell.strip().replace(",", "")) for cell in row[1:]]
        expected = [D(record[key]) for key in (
            "electrical_buses", "represented_branches", "monitored_original_lines",
            "model_cost_EUR", "max_replay_overload_MW")]
        tol = [D(0), D(0), D(0), D("0.5"), D("0.05")]
        require(len(observed) == len(expected) and all(
            abs(a-b) <= t for a,b,t in zip(observed, expected, tol)
        ), f"Network reduction table differs for {record['method']}")
    count = check_crossrefs(site, [relative])
    print(f"AGG-N: concept overview, six audited records, and {count} cross-references verified",
          flush=True)
    return count


def check_agg_u(site):
    """Validate the clustered UC overview and its audited comparison."""
    relative = Path("chapters/10-trade-off-modelling/index.html")
    page = Page(site / relative)
    for anchor in (
        "clustered-unit-commitment", "sec-agg-u-basic", "sec-agg-u-clustering",
        "sec-agg-u-flexibility", "sec-agg-u-advanced", "sec-agg-u-illustration",
        "sec-agg-u-guidance", "eq-agg-u-count", "eq-agg-u-transition",
        "eq-agg-u-mintime", "eq-agg-u-capacity", "eq-agg-u-unit-flex",
        "eq-agg-u-hidden-ramp", "eq-agg-u-events", "eq-agg-u-disaggregate",
        "eq-agg-u-classic-ramp", "eq-agg-u-endpoints", "fig-agg-u-process",
        "fig-agg-u-dispatch", "tbl-agg-u-comparison",
    ):
        require(anchor in page.ids, f"Clustered UC missing rendered anchor {anchor}")
    for key in (
        "ramos2026SDUC", "openTEPESInputData", "openTEPESMathematical",
        "pypsaUnitCommitment", "pypsaModularCommitment", "moralesEspana2019ClusteredUC",
    ):
        require(any(urlsplit(href).fragment == f"ref-{key}" for href in page.links),
                f"Clustered UC missing bibliography reference {key}")
    source = (ROOT / relative.parent / "03-clustered-unit-commitment.qmd").read_text()
    require((site / relative.parent / "figures/agg-u-dispatch.svg").is_file(),
            "Rendered clustered UC figure missing")
    # All three Chapter 10 subsections are now materialised.
    check_placeholders(relative.parent)
    csv_path = ROOT / "examples/data/compass_16g/variants/16G-AGG-U/summary.csv"
    with csv_path.open(newline="") as stream:
        records = list(csv.DictReader(stream))
    start = source.index("| Individual UC")
    end = source.index(": Indicative four-hour clustered commitment benchmark", start)
    rows = [line.strip("|").split("|") for line in source[start:end].splitlines()
            if line.startswith("|")]
    require(len(rows) == len(records) == 3, "Clustered UC table row count differs")
    for row, record in zip(rows, records):
        require(row[0].strip() == record["method"], "Clustered UC method label differs")
        observed = [D(cell.strip().replace(",", "")) for cell in row[1:-1]]
        expected = [D(record[key]) for key in (
            "cost_EUR", "backup_energy_MWh", "backup_reserve_MW_h", "reachable_states_sum")]
        tol = [D("0.005"), D(0), D(0), D(0)]
        require(len(observed) == len(expected) and all(
            abs(a-b) <= t for a,b,t in zip(observed, expected, tol)
        ), f"Clustered UC table differs for {record['method']}")
        require(row[-1].strip() == ("Yes" if record["replay_feasible"] == "true" else "No"),
                f"Clustered UC replay status differs for {record['method']}")
    count = check_crossrefs(site, [relative])
    print(f"AGG-U: concept overview, three audited records, and {count} cross-references verified",
          flush=True)
    return count


def check_adv_i(site):
    """Check the first completed Chapter 11 subsection."""
    relative = Path("chapters/11-advanced-topics/index.html")
    page = Page(site / relative)
    output = "".join(page.outputs)
    fixture = json.loads((ROOT / "examples/validation/adv_i_reference_objectives.json").read_text())
    for language in ("Python", "Julia"):
        for case, expected in fixture.items():
            value = read_metric(output, rf"{language} ADV-I {case}: EUR ([\d,.]+)", language)
            require(abs(value-D(str(expected["objective"]))) <= D("0.15"),
                    f"{language}: incorrect multi-year objective {case}: {value}")
    for anchor in ("eq-adv-i-discount", "eq-adv-i-build", "eq-adv-i-stock", "eq-adv-i-output",
                   "eq-adv-i-balance", "eq-adv-i-objective", "fig-adv-i-costs"):
        require(anchor in page.ids, f"Multi-year subsection missing rendered anchor {anchor}")
    count = check_crossrefs(site, [relative])
    require(count > 0, "No multi-year bibliography/equation/figure references checked")
    source = ROOT / relative.parent / "01-multi-year-investment.qmd"
    require(not re.search(r"<!--\s*TODO|\b\[INPUT REQUIRED:", source.read_text(), re.I),
            "Unfinished placeholder in multi-year investment")
    print(f"ADV-I: both live objectives and {count} cross-references verified", flush=True)
    return count


def check_adv_r(site):
    """Validate live weekly cost records and anchors for subsection 11.2."""
    relative = Path("chapters/11-advanced-topics/index.html")
    page = Page(site / relative)
    output = "".join(page.outputs)
    bounds, incumbents = [], []
    for language in ("Python", "Julia"):
        full = read_metric(output, rf"{language} ADV-R full: EUR ([\d,.]+)", language)
        rolling = read_metric(output, rf"{language} ADV-R rolling: EUR ([\d,.]+)", language)
        bound = read_metric(output, rf"{language} ADV-R full bound: EUR ([\d,.]+)", language)
        ens = read_metric(output, rf"{language} ADV-R rolling ENS: MWh ([\d,.]+)", language)
        require(bound > 0 and bound <= min(full, rolling) + D("0.05") and ens >= 0,
                f"{language}: invalid feasible weekly cost, bound or ENS")
        # Independent SciPy/HiGHS bracket, not an assertion of identical MILP solutions.
        require(bound <= D("9905685.23") and full >= D("9895844.57"),
                f"{language}: full-week optimum bracket disagrees with independent solve")
        bounds.append(bound)
        incumbents.append(full)
    require(max(bounds) <= min(incumbents) + D("0.05"), "Paired full-week bounds do not overlap")
    for anchor in ("eq-rh-windows", "eq-rh-cyclic-input", "eq-rh-transfer", "eq-rh-residual",
                   "eq-rh-terminal", "eq-rh-cost", "fig-rh-inputs", "fig-rh-windows", "fig-rh-dispatch",
                   "fig-rh-inventory", "fig-rh-commitment", "fig-rh-cost"):
        require(anchor in page.ids, f"Rolling horizon missing rendered anchor {anchor}")
    count = check_crossrefs(site, [relative])
    require(count > 0, "No Chapter 11 cross-references checked")
    source = ROOT / relative.parent / "02-rolling-horizon.qmd"
    require(not re.search(r"<!--\s*TODO|\b\[INPUT REQUIRED:", source.read_text(), re.I),
            "Unfinished placeholder in rolling horizon")
    print(f"ADV-R: live weekly cost and bound records plus {count} cross-references verified", flush=True)
    return count



def check_adv_q(site):
    """Check the completed conceptual subsection, not a new executable case."""
    relative = Path("chapters/11-advanced-topics/index.html")
    page = Page(site / relative)
    for anchor in ("good-optimisation-modelling-practices", "sec-practices-formulation",
                   "sec-practices-architecture", "sec-practices-efficiency",
                   "sec-practices-verification"):
        require(anchor in page.ids, f"Good modelling practices missing anchor {anchor}")
    for key in ("ramos2026PyomoPractices", "jumpLargerModels", "jumpPerformanceTips",
                "pyomoSparseSets", "pyomoParameters", "pyomoModelScaling",
                "pyomoPersistentSolvers", "pyomoInfeasibilityDiagnostics"):
        require(any(urlsplit(href).fragment == f"ref-{key}" for href in page.links),
                f"Good modelling practices missing bibliography reference {key}")
    check_placeholders(relative.parent)
    count = check_crossrefs(site, [relative])
    print(f"Chapter 11.3: overview and {count} cross-references verified", flush=True)
    return count


def check_links(site):
    """Check ED page navigation and each bibliography/equation anchor referenced in ED."""
    landing = ED / "index.html"
    source = Page(site / landing)
    targets = {link_target(site, landing, href)[0] for href in source.links
               if link_target(site, landing, href)}
    for path in PAGES.values():
        require((site / path).resolve() in targets, f"ED landing missing link to {path}")
    count = check_crossrefs(site, [landing, *PAGES.values()])
    require(count > 0, "No ED bibliography/equation anchor references were checked")
    check_placeholders(ED)
    print(f"ED navigation and {count} bibliography/equation links verified", flush=True)
    return count


def check_book_bibliography(site):
    """Check all included book pages and every grouped CSL entry."""
    references = site / "chapters/references.html"
    groups = reference_groups()
    unique = check_grouped(references.read_text(encoding="utf-8"), groups)
    relative_pages = [page.relative_to(ROOT).with_suffix(".html") for page in pages()]
    count = check_crossrefs(site, relative_pages)
    require(count > 0, "No whole-book cross-references were checked")
    print(f"Book bibliography: {unique} distinct cited sources; {count} resolved cross-reference links",
          flush=True)
    return {"distinct_references": unique, "resolved_crossrefs": count}


def render(label):
    command = ["quarto", "render", "--to", "html", "--execute", "--no-cache",
               "--execute-daemon-restart"]
    start = time.perf_counter()
    print(f"Clean render: {label}", flush=True)
    proc = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=1200)
    print(proc.stdout, flush=True)
    require(proc.returncode == 0, f"Render failed: {label} ({proc.returncode})")
    require(not re.search(r"citation .* not found|unable to resolve crossref", proc.stdout, re.I),
            f"Unresolved citation or cross-reference during {label}")
    elapsed = time.perf_counter() - start
    print(f"Clean render {label}: {elapsed:.3f}s after environment setup", flush=True)
    return elapsed


def modified_demand(original, amount):
    reader = csv.DictReader(io.StringIO(original.decode("utf-8")))
    row, = list(reader)
    row["pDemand"] = str(D(row["pDemand"]) + amount)
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=reader.fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerow(row)
    return out.getvalue().encode("utf-8")


def main(report):
    demand_path = DATA / "demand.csv"
    original = demand_path.read_bytes()
    manifest = json.loads((DATA / "manifest.json").read_text())
    demand = D(manifest["demand_MW"])
    objective = D(manifest["hand_merit_order_cost_EUR"])
    marginal = D(manifest["hand_marginal_cost_EUR_per_MWh"])
    duration = D(manifest["pDuration_h"])
    evidence = {}
    evidence["baseline_seconds"] = render("baseline")
    evidence["baseline"] = read_outputs(SITE, demand, objective)
    evidence["checked_links"] = check_links(SITE)
    evidence["book_bibliography"] = check_book_bibliography(SITE)
    evidence["intro_checked_links"] = check_intro(SITE)
    evidence["uc_checked_links"] = check_uc(SITE)
    evidence["sto_checked_links"] = check_sto(SITE)
    evidence["hyd_checked_links"] = check_hyd(SITE)
    evidence["gep_checked_links"] = check_gep(SITE)
    evidence["dec_checked_links"] = check_dec(SITE)
    evidence["net_checked_links"] = check_net(SITE)
    evidence["tep_checked_links"] = check_tep(SITE)
    subprocess.run([sys.executable, "examples/data/compass_16g/build_agg_t.py", "--check"],
                   cwd=ROOT, check=True)
    evidence["agg_t_checked_links"] = check_agg_t(SITE)
    subprocess.run([sys.executable, "examples/data/compass_16g/build_agg_n.py", "--check"],
                   cwd=ROOT, check=True)
    evidence["agg_n_checked_links"] = check_agg_n(SITE)
    subprocess.run([sys.executable, "examples/data/compass_16g/build_agg_u.py", "--check"],
                   cwd=ROOT, check=True)
    evidence["agg_u_checked_links"] = check_agg_u(SITE)
    evidence["adv_i_checked_links"] = check_adv_i(SITE)
    evidence["adv_r_checked_links"] = check_adv_r(SITE)
    evidence["adv_q_checked_links"] = check_adv_q(SITE)
    try:
        demand_path.write_bytes(modified_demand(original, D(1)))
        evidence["perturbed_seconds"] = render("+1 MW (test only)")
        evidence["perturbed"] = read_outputs(SITE, demand + 1, objective + marginal * duration)
    finally:
        demand_path.write_bytes(original)
    require(demand_path.read_bytes() == original, "Original input restoration failed")
    evidence["restored_seconds"] = render("restored")
    evidence["restored"] = read_outputs(SITE, demand, objective)
    require(evidence["baseline"] == evidence["restored"], "Restored displayed results differ")
    check_links(SITE)
    check_book_bibliography(SITE)
    check_intro(SITE)
    check_uc(SITE)
    check_sto(SITE)
    check_hyd(SITE)
    check_gep(SITE)
    check_dec(SITE)
    check_net(SITE)
    check_tep(SITE)
    check_agg_t(SITE)
    check_agg_n(SITE)
    check_agg_u(SITE)
    check_adv_i(SITE)
    check_adv_r(SITE)
    check_adv_q(SITE)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(f"Baseline, perturbation and restoration passed; evidence: {report}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=ROOT / "render-evidence.json")
    main(parser.parse_args().report)
