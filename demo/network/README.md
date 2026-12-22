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
| Influenza and bacterial coinfection | Smith 2011, Canini 2011, Smith 2013, Zarnitsyna 2016, Smith 2016 |
| COVID-19 | Day 2021 |
| Sepsis, trauma and acute systemic inflammation | Reynolds 2006, Day 2006, Cannon 2024 |
| Wound healing and macrophage polarization | Cooper 2015, Torres 2019, Minucci 2024 |
| HPA axis and circadian regulation | Rao 2017, Pierre 2017, Rao 2018, Scherholz 2019, Li 2022, Li 2023, Li 2024 |
| Immune cell signalling and regulation | Hoffmann 2002, Burt 2023 |

The same network as tables:

| File | Content |
|---|---|
| `model_db_models.csv` | One row per model: DOI, disease area, what it describes, card folders, counts |
| `model_db_edges.csv` | One row per connection: source, target, sign, number of models, papers, DOIs |
| `model_db_nodes.csv` | One row per node: kind, papers that contain it, each paper's symbol for it |

## Where it comes from, and its limits

- The model set is every folder of `inflect_models_db/models/` that has a `card.yaml`, as of the
  commit this folder was added in. The files here are a snapshot; they do not update when a model
  is added.
- The connections were read from each paper's equations and model files in the INFLECT literature
  collection, and merged there by `networks/build_combined.py`. That script and its inputs are not
  part of this repository, so the files cannot be rebuilt from here.
- Only a few papers' connections were compared edge by edge against an independent source. Treat a
  connection as a pointer to the paper and term it names, and check it there.
- A connection shared by several models means the models contain the same term, not that several
  studies found it independently: the HPA models reuse one core, and the influenza models share one
  target-cell-limited virus model.
- Two models share a node only when they give it the same name after a small list of name merges.
  Near-synonyms that the models define differently (for example "Macrophages M1" and
  "Macrophages (activated)") are kept apart.
- The six disease areas are coarse groupings, not diagnoses; the HPA, macrophage and NF-kB models
  describe physiology or signalling. For Minucci 2024 only the ODE half is included.
