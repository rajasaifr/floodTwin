# Module 8 hypothetical scenarios and actual optimization results

The geographic points are **real mapped OSM facilities and one city marker** in Nowshera. The three teams, their starting assignments and capabilities, all destination demand, urgency and response limits are invented **planning assumptions**. No rescue organization, team deployment, emergency incident, casualty or affected population is asserted. Three teams start at the mapped Qazi Hussain Ahmed Medical Complex, a police facility, and a mapped facility named “Hospital”; the five targets are DHQ Hospital, CMH Nowshera, a school, a police point and the Nowshera city marker. All scenarios use a 30-minute planning window. The limited scenario makes the multipurpose team unavailable and reduces the Qazi team's abstract capacity from two to one.

| Scenario | Policy | Available teams | CP-SAT status | Weighted units served | Unmet units | CP-SAT summed estimated travel | Greedy weighted units / unmet |
|---|---|---:|---|---:|---:|---:|---|
| Normal conditions | Normal | 3 | OPTIMAL | 22 | 2 | 15.468 min | 18 / 3 |
| Flood aware | Cautious | 3 | OPTIMAL | 22 | 2 | 24.480 min | 18 / 3 |
| Limited resources | Conservative | 2 | OPTIMAL | 8 | 5 | 16.469 min | 8 / 5 |

The normal and cautious CP-SAT assignments are the same: the police-start team covers two city-marker demand units; the multipurpose hospital-start team covers one CMH unit; the Qazi-start medical team covers two DHQ units. School and police demand remain unmet. In the cautious case, Qazi→DHQ shifts to a route with **zero** model-water intersection and 14.707 minutes estimated travel instead of 6.070 minutes. Two other selected cautious routes each still intersect 0.133724 km of model-detected water. A cautious penalty does not guarantee an exposure-free route.

The last reproduced CP-SAT runtimes were **0.002814 s**, **0.001497 s**, and **0.000720 s** for normal, cautious, and limited respectively. These measure the solver stages only; graph loading, route construction, plotting, and any subprocess startup are excluded. Runtime will vary by machine and run.

In the limited case, the Qazi-start medical team covers **one** of two DHQ units and the police-start team covers the school unit. Five units remain unmet. The city marker, CMH and police targets have **no route from an available, capability-matched team under the conservative policy**. This is distinct from claiming they are disconnected from every road or unreachable by all vehicles: the route matrix records these distinctions. The selected conservative routes have zero model-water intersection. The urgency-first greedy method matches CP-SAT's weighted score here; in the two three-team scenarios it assigns the multipurpose team to the city marker, leaving CMH unserved, and scores four weighted units lower.

These scores are mathematical results for the stated hypothetical tokens and routes. They do not measure rescue success or real response time. The optimizer does not claim that a route is safe, a road is closed, or a location needs help.

## Reproduce

```powershell
conda run --no-capture-output -n floodtwin python scripts/module8/build_scenarios.py
conda run --no-capture-output -n floodtwin python scripts/module8/run_experiments.py
conda run --no-capture-output -n floodtwin python scripts/module8/generate_maps.py
conda run --no-capture-output -n floodtwin python scripts/module8/validate.py
```

`data/processed/module8/` contains the source-backed locations, scenarios, full route matrices and assignment results. `results/module8/` contains a compact comparison, CSV and five maps. The API exposes allowlisted scenario discovery, solve, stored result and baseline comparison endpoints under `/optimization`.
