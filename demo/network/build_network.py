#!/usr/bin/env python
"""Build the network view of the models in this database.

A node is a species of a model; a connection is a term of a model's equations through which one
species changes another. The connections are not derived from the model files: they are read from
each paper and written down by hand (or by an agent following the `extract-connections` skill) in
one connection file per paper, `connections/<doi with / replaced by _>.json`.

Reads   inflect_models_db/models/*/card.yaml   only the first `doi:` line, to find the models
        demo/network/connections/*.json         one connection file per paper
        demo/network/network_config.json        disease areas and node-name merges
        demo/network/viewer_template.html       the viewer, without data
Writes  demo/network/model_db_network.html      self-contained interactive network
        demo/network/model_db_edges.csv         one row per merged connection
        demo/network/model_db_nodes.csv         one row per node
        demo/network/model_db_models.csv        one row per model

    python demo/network/build_network.py            # check, then rebuild the four files
    python demo/network/build_network.py --check    # check only, write nothing

A model card whose paper has no connection file is listed and left out of the network; so is a
connection file whose paper has no model card. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = HERE.parent.parent / "inflect_models_db" / "models"
CONNECTIONS = HERE / "connections"
STEM = "model_db"
TITLE = "Model database network: the ODE models of inflect-models-db"

RELATIONS = {  # relation -> allowed signs (the sign is the effect on the target)
    "produces": {"+"}, "activates": {"+"}, "recruits": {"+"}, "proliferation": {"+"},
    "becomes": {"flow"}, "infects": {"-"}, "inhibits": {"-"}, "kills": {"-"}, "binds": {"-", "+"},
}
KINDS = ["pathogen", "cell", "mediator", "hormone", "intracellular", "tissue", "physiology",
         "drug", "signal", "other"]
BASIS = ["paper equation", "paper rule or table", "supplement", "model file", "model card"]
SIGN_WORD = {"+": "increases", "-": "decreases", "flow": "becomes"}
AREA_STYLES = 7     # the viewer has seven colour-and-shape pairs for disease areas


def clean(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def norm_sign(sign) -> str:
    s = clean(sign).lower()
    return {"\u2212": "-", "\u2013": "-", "+": "+", "-": "-", "flow": "flow", "\u2192": "flow"}.get(s, s)


def slug_of(doi: str) -> str:
    return doi.replace("/", "_")


def year_of(short: str) -> int:
    match = re.search(r"\d{4}", short)
    return int(match.group()) if match else 0


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def cards_by_doi(models_dir: Path):
    """Return ({doi: [model folder names]}, [folders whose card names no DOI])."""
    found, without = {}, []
    for card in sorted(models_dir.glob("*/card.yaml")):
        match = re.search(r"^\s*doi:\s*['\"]?([^\s'\"]+)", card.read_text(encoding="utf-8"), re.M)
        if match:
            found.setdefault(match.group(1).lower(), []).append(card.parent.name)
        else:
            without.append(card.parent.name)
    return found, without


def load_connection_files(config, problems):
    """Return {doi: paper}, with node labels resolved and every connection checked."""
    area_keys = [a["key"] for a in config["areas"]]
    merges = config.get("name_merges", {})
    across = {k.lower(): v for k, v in config.get("name_merges_across_areas", {}).items() if not k.startswith("_")}
    keep_prefix = {k.lower(): v for k, v in config.get("edge_filter", {}).items() if not k.startswith("_")}
    papers = {}
    for path in sorted(CONNECTIONS.glob("*.json")):
        def problem(message, name=path.name):
            problems.append(f"{name}: {message}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            problem(f"not valid UTF-8 JSON ({exc})")
            continue
        doi = clean(data.get("doi")).lower()
        if not doi:
            problem("no 'doi'")
            continue
        if path.stem.lower() != slug_of(doi):
            problem(f"file name does not match DOI {doi} (expected {slug_of(doi)}.json)")
        if doi in papers:
            problem(f"second file for DOI {doi}")
            continue
        area = clean(data.get("area"))
        if area not in area_keys:
            problem(f"'area' is {area!r}; it must be one of {', '.join(area_keys)}")
            continue
        merge = {}
        for scope in ("*", area, doi):          # the most specific scope wins
            merge.update({k.lower(): v for k, v in merges.get(scope, {}).items() if not k.startswith("_")})

        nodes = OrderedDict()
        for node in data.get("nodes") or []:
            nid = clean(node.get("id"))
            if not nid or nid in nodes:
                problem(f"node id missing or repeated: {nid!r}")
                continue
            kind = clean(node.get("kind")).lower()
            if kind not in KINDS:
                problem(f"node {nid}: unknown kind {kind!r}")
                kind = "other"
            if not clean(node.get("name")):
                problem(f"node {nid}: no 'name'")
            nodes[nid] = {"id": nid, "name": clean(node.get("name")), "kind": kind,
                          "symbol": clean(node.get("symbol")), "compartment": clean(node.get("compartment"))}
        # A name used by two nodes of one paper is told apart by compartment (or symbol).
        by_name = defaultdict(list)
        for node in nodes.values():
            by_name[node["name"].lower()].append(node)
        for same in by_name.values():
            for node in same:
                extra = node["compartment"] or node["symbol"]
                node["label"] = f"{node['name']} [{extra}]" if len(same) > 1 and extra else node["name"]
        for node in nodes.values():
            label = merge.get(node["label"].lower(), node["label"])
            node["label"] = across.get(label.lower(), label)
        labels = [n["label"].lower() for n in nodes.values()]
        for label in sorted({x for x in labels if labels.count(x) > 1}):
            problem(f"two nodes end up with the same label {label!r}")

        edges = []
        for i, edge in enumerate(data.get("edges") or [], 1):
            src, dst = clean(edge.get("source")), clean(edge.get("target"))
            rel, sign = clean(edge.get("relation")).lower(), norm_sign(edge.get("sign"))
            if src not in nodes or dst not in nodes:
                problem(f"edge {i}: {src!r} -> {dst!r} names a node that is not listed")
                continue
            if rel not in RELATIONS:
                problem(f"edge {i}: unknown relation {rel!r}")
                continue
            if sign not in RELATIONS[rel]:
                problem(f"edge {i}: relation {rel!r} with sign {sign!r}")
                continue
            if not clean(edge.get("where")):
                problem(f"edge {i}: no 'where'")
            basis = clean(edge.get("basis")).lower()
            if basis not in BASIS:
                problem(f"edge {i}: unknown basis {basis!r}")
            edges.append({"source": nodes[src], "target": nodes[dst], "relation": rel, "sign": sign,
                          "detail": clean(edge.get("detail")), "term": clean(edge.get("term")),
                          "where": clean(edge.get("where")), "basis": basis})
        coverage = clean(data.get("coverage")).lower() or "unstated"
        if coverage not in ("complete", "partial", "none"):
            problem(f"unknown coverage {coverage!r}")
        if coverage != "none" and not edges:
            problem("no edges but coverage is not 'none'")
        if doi in keep_prefix:                  # a paper with a second, non-ODE model: keep the ODE part
            edges = [e for e in edges if e["detail"].startswith(keep_prefix[doi])]
        model = data.get("model") or {}
        papers[doi] = {"doi": doi, "area": area_keys.index(area), "short": clean(data.get("short")) or doi,
                       "title": clean(data.get("title")), "name": clean(model.get("name")),
                       "formalism": clean(model.get("formalism")), "coverage": coverage, "edges": edges}
    return papers


def merge(papers, cards, config):
    """Merge the papers that have both a model card and a connection file into one network."""
    group = {}                                   # DOI -> first DOI of the same model
    for dois in config.get("same_model", []):
        for doi in dois:
            group[doi.lower()] = dois[0].lower()
    chosen = sorted((p for doi, p in papers.items() if doi in cards and p["edges"]),
                    key=lambda p: (p["area"], year_of(p["short"]), p["short"].lower()))
    rows, nodes, edges, kinds = [], OrderedDict(), OrderedDict(), {}

    def node_index(node, paper_i, area_i):
        key = node["label"].lower()
        entry = nodes.setdefault(key, {"label": node["label"], "areas": [], "papers": [], "symbols": []})
        kinds.setdefault(key, Counter())[node["kind"]] += 1
        if area_i not in entry["areas"]:
            entry["areas"].append(area_i)
        if paper_i not in entry["papers"]:
            entry["papers"].append(paper_i)
            if node["symbol"]:
                entry["symbols"].append(f"{node['symbol']} ({rows[paper_i]['short']})")
        return list(nodes).index(key)

    for paper in chosen:
        paper_i = len(rows)
        rows.append({"short": paper["short"], "doi": paper["doi"], "title": paper["title"], "name": paper["name"],
                     "area": paper["area"], "cards": cards[paper["doi"]],
                     "group": group.get(paper["doi"], paper["doi"]), "formalism": paper["formalism"],
                     "coverage": paper["coverage"]})
        for e in paper["edges"]:
            s, t = node_index(e["source"], paper_i, paper["area"]), node_index(e["target"], paper_i, paper["area"])
            item = edges.setdefault((s, t, e["sign"]), {"s": s, "t": t, "sign": e["sign"], "items": []})
            item["items"].append({"p": paper_i, "rel": e["relation"], "detail": e["detail"],
                                  "term": e["term"], "where": e["where"], "basis": e["basis"]})
    groups = sorted({r["group"] for r in rows})
    for r in rows:
        r["group"] = groups.index(r["group"])
    node_list = []
    for key, entry in nodes.items():
        entry["kind"] = kinds[key].most_common(1)[0][0]
        node_list.append(entry)
    edge_list = []
    for item in edges.values():
        item["rel"] = list(OrderedDict.fromkeys(i["rel"] for i in item["items"]))
        item["n"] = len({rows[i["p"]]["group"] for i in item["items"]})     # independent models
        edge_list.append(item)
    return rows, node_list, edge_list


def write_outputs(rows, node_list, edge_list, config, not_drawn):
    shared = sum(1 for n in node_list if len(n["areas"]) > 1)
    n_cards = sum(len(r["cards"]) for r in rows)
    lead = (f"The {len(rows)} ODE models of this database that have a connection file ({n_cards} model cards), "
            f"merged into one network: {len(node_list)} species ({shared} shared between disease areas) and "
            f"{len(edge_list)} connections. Every connection is a term in a model's equations and carries the "
            "DOI of that model's paper. Choose disease areas and single models under Models.")
    if not_drawn:
        lead += (f" Not drawn, because no connection file has been written yet: {', '.join(not_drawn)}.")
    data = {"title": TITLE, "lead": lead,
            "areas": [{"key": a["key"], "title": a["title"], "short": a.get("short", a["title"])}
                      for a in config["areas"]],
            "papers": rows, "nodes": node_list, "edges": edge_list, "excluded": []}
    template = (HERE / "viewer_template.html").read_text(encoding="utf-8")
    marker = "/*DATA*/null"
    if template.count(marker) != 1:
        raise SystemExit("viewer_template.html must contain the data marker /*DATA*/null exactly once")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    (HERE / f"{STEM}_network.html").write_text(template.replace(marker, payload), encoding="utf-8", newline="\n")

    title = [a["title"] for a in config["areas"]]
    def names(e, field):
        return "; ".join(OrderedDict.fromkeys(str(rows[i["p"]][field]) for i in e["items"]))
    write_csv(HERE / f"{STEM}_edges.csv",
              ["source", "target", "sign", "effect_on_target", "relations", "n_models", "n_papers",
               "papers", "dois", "disease_areas"],
              [[node_list[e["s"]]["label"], node_list[e["t"]]["label"], e["sign"], SIGN_WORD[e["sign"]],
                "; ".join(e["rel"]), e["n"], len({i["p"] for i in e["items"]}), names(e, "short"), names(e, "doi"),
                "; ".join(OrderedDict.fromkeys(title[rows[i["p"]]["area"]] for i in e["items"]))]
               for e in sorted(edge_list, key=lambda e: (-e["n"], node_list[e["s"]]["label"].lower(),
                                                         node_list[e["t"]]["label"].lower(), e["sign"]))])
    write_csv(HERE / f"{STEM}_nodes.csv",
              ["node", "kind", "n_papers", "disease_areas", "papers", "dois", "symbols_in_papers"],
              [[n["label"], n["kind"], len(n["papers"]), "; ".join(title[a] for a in n["areas"]),
                "; ".join(rows[p]["short"] for p in n["papers"]), "; ".join(rows[p]["doi"] for p in n["papers"]),
                "; ".join(n["symbols"])]
               for n in sorted(node_list, key=lambda n: (-len(n["papers"]), n["label"].lower()))])
    model_rows = []
    for i, r in enumerate(rows):
        own = [e for e in edge_list if any(item["p"] == i for item in e["items"])]
        model_rows.append([r["short"], r["doi"], title[r["area"]], r["name"], "; ".join(r["cards"]),
                           sum(1 for n in node_list if i in n["papers"]), len(own),
                           sum(1 for e in own if e["n"] > 1), r["coverage"]])
    write_csv(HERE / f"{STEM}_models.csv",
              ["model", "doi", "disease_area", "model_name", "model_cards", "n_nodes", "n_connections",
               "n_connections_also_in_another_model", "coverage"], model_rows)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check the connection files and rebuild the network view.")
    parser.add_argument("--check", action="store_true", help="check only; write nothing")
    parser.add_argument("--strict", action="store_true",
                        help="also fail when a model card has no connection file")
    args = parser.parse_args(argv)

    config = json.loads((HERE / "network_config.json").read_text(encoding="utf-8"))
    problems = []
    if len(config["areas"]) > AREA_STYLES:
        problems.append(f"network_config.json: {len(config['areas'])} disease areas, but the viewer has "
                        f"{AREA_STYLES} colour-and-shape pairs; add one to viewer_template.html first")
    cards, cards_without_doi = cards_by_doi(MODELS)
    papers = load_connection_files(config, problems)
    for line in problems:
        print("PROBLEM", line)
    if problems:
        print(f"{len(problems)} problem(s); nothing written")
        return 1

    missing = {doi: slugs for doi, slugs in cards.items() if doi not in papers or not papers[doi]["edges"]}
    extra = sorted(papers[doi]["short"] for doi in papers if doi not in cards)
    rows, node_list, edge_list = merge(papers, cards, config)
    counts = Counter(e["n"] for e in edge_list)
    print(f"{len(rows)} models drawn ({sum(len(r['cards']) for r in rows)} model cards): {len(node_list)} nodes, "
          f"{len(edge_list)} connections ("
          + ", ".join(f"{counts[k]} by {k}" for k in sorted(counts)) + " model(s))")
    for doi, slugs in sorted(missing.items()):
        print(f"NOT DRAWN  no connection file for {', '.join(slugs)} (expected connections/{slug_of(doi)}.json)")
    for slug in cards_without_doi:
        print(f"NOT DRAWN  {slug}: its card.yaml names no DOI")
    if extra:
        print("connection files without a model card (kept, not drawn):", ", ".join(extra))
    if args.strict and (missing or cards_without_doi):
        return 1
    if not args.check:
        not_drawn = sorted(slug for slugs in missing.values() for slug in slugs) + cards_without_doi
        write_outputs(rows, node_list, edge_list, config, not_drawn)
        print(f"wrote {STEM}_network.html, {STEM}_edges.csv, {STEM}_nodes.csv, {STEM}_models.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
