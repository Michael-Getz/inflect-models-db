# Network view of the ODE models

[`model_db_network.html`](model_db_network.html) draws the models of this database as one network.
It is a single self-contained file: open it in any browser, no server and no network connection
needed.

- A **node** is a species of at least one model: a cell population, mediator, hormone, intracellular
  species, tissue or physiological quantity, drug or signal.
- A **line** is a connection that a model encodes as a term of its equations: arrow = increases,
  bar = decreases, dashed open arrow = becomes.
- The more models encode the same connection, the **shorter and thicker** its line, so species that
  several models wire the same way pull together into clusters. Length on screen is approximate;
  thickness and the number in the hover box are exact.
- **Colour and node shape** give the disease area; grey circles are species found in more than one
  area.

## Filtering

- The chips above the picture switch a whole disease area on or off.
- The **Models** tab lists every model under its disease area, with what it describes, its DOI and
  its model card folder. Tick single models, or press "only" to see one model or one area alone.
  Pointing at a model highlights its part of the network.
- "Connections used by at least n models" keeps only the shared connections. All counts follow the
  models that are ticked.
- Clicking a line lists every paper behind it with its DOI, the model term and where it is written.
  Clicking a node lists its models and connections. The table under the picture lists the
  connections shown.

## What is in it

21 models (22 model cards; Hoffmann 2002 has two cards and is one model here), 204 species and 458
connections: 353 encoded by one model, 88 by two, 4 by three, 2 by four, 2 by six and 9 by seven.
The seven-model connections are the HPA core (CRH, ACTH, cortisol, glucocorticoid receptor).

| Disease area | Models |
|---|---|
| Influenza and bacterial coinfection | Canini 2011, Smith 2011, Smith 2013, Smith 2016, Zarnitsyna 2016 |
| COVID-19 | Day 2021 |
| Sepsis, trauma and acute systemic inflammation | Day 2006, Reynolds 2006, Cannon 2024 |
| Wound healing and macrophage polarization | Cooper 2015, Torres 2019, Minucci 2024 |
| HPA axis and circadian regulation | Pierre 2017, Rao 2017, Rao 2018, Scherholz 2019, Li 2022, Li 2023, Li 2024 |
| Immune cell signalling and regulation | Hoffmann 2002, Burt 2023 |

The same network as tables:

| File | Content |
|---|---|
| `model_db_models.csv` | One row per model: DOI, disease area, what it describes, card folders, counts |
| `model_db_edges.csv` | One row per connection: source, target, sign, number of models, papers, DOIs |
| `model_db_nodes.csv` | One row per node: kind, papers that contain it, each paper's symbol for it |

## How it is built

The network is not derived from the model files. Each paper has one **connection file** in
[`connections/`](connections), named after its DOI, that lists the species of its model and the
connections between them: source, target, sign, one sentence on what happens, the model term, and
where it is written (equation and page). `build_network.py` joins the connection files to the model
cards by DOI, merges them and writes the viewer and the three tables.

```bash
python demo/network/build_network.py --check    # check the connection files, write nothing
python demo/network/build_network.py            # check, then rebuild the four model_db_* files
```

It needs only the Python standard library.

| File | Content |
|---|---|
| `connections/<doi>.json` | One per paper: its species and connections, what was read, and what a reviewer should check |
| `network_config.json` | The disease areas, and the node-name merges that let two models share a node |
| `viewer_template.html` | The viewer without data |
| `build_network.py` | Checks the connection files and builds the `model_db_*` files |

## Adding a model

A new model card does not appear in the network by itself. It needs a connection file:

1. Write `connections/<doi with / replaced by _>.json` for the paper. The
   [`extract-connections`](../../.claude/skills/extract-connections/SKILL.md) skill says how: what
   counts as a node and as a connection, the fixed vocabulary, how to name nodes so models join, and
   the file layout. It is written for an agent and reads as instructions for a person too.
2. Run `build_network.py --check`. It reports every malformed entry as `PROBLEM`, and every model
   card that has no connection file as `NOT DRAWN`. Add `--strict` to make a missing connection file
   an error.
3. Run `build_network.py` and commit the connection file with the rebuilt `model_db_*` files.

**The paper is not needed in the repository.** A connection file holds page and equation numbers,
short model terms and sentences written by the reader, and no text copied from the paper. The reader
needs the PDF on their own disk only; PDFs under `inflect_models_db/models/*/paper/` are git-ignored.
Without the paper a file can be written from `model.ant` alone; it then cites model lines, not the
paper's equations, and says so.

## Limits

- The 21 connection files here were written by instances of Claude reading the INFLECT literature
  collection, from one written brief (now the `extract-connections` skill). Their `file` and
  `sources_read` paths are relative to that collection, not to this repository.
- Only a few papers' connections were compared edge by edge against an independent source. Treat a
  connection as a pointer to the paper and term it names, and check it there.
- A connection shared by several models means the models contain the same term, not that several
  studies found it independently: the HPA models reuse one core, and the influenza models share one
  target-cell-limited virus model.
- Two models share a node only when they give it the same name after the merges in
  `network_config.json`. Near-synonyms that the models define differently (for example
  "Macrophages M1" and "Macrophages (activated)") are kept apart.
- The disease areas are coarse groupings, not diagnoses; the HPA, macrophage and NF-kB models
  describe physiology or signalling. For Minucci 2024 only the ODE half is included.
- The `model_db_*` files are rebuilt by hand, not by CI: after a card or connection file changes,
  run `build_network.py` again.
