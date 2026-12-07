# FloodTwin - AI-Driven Digital Twin for Flood Response Planning -

**Satellite Intelligence · Scientific Computing · Agentic AI · Decision Optimization**

FloodTwin is an interdisciplinary research prototype that integrates satellite-based flood detection, physics-based hydrodynamic simulation, graph-based emergency routing, constrained resource optimization, and evidence-grounded agentic AI into a unified decision-support platform.

Developed around the August 2025 floods in Nowshera, Pakistan, FloodTwin explores how artificial intelligence, scientific modelling, and mathematical optimization can support disaster response planning under uncertainty and incomplete information.

The platform brings together real-world geospatial data, computational models, optimization algorithms, and an interactive digital twin through which users can explore flood-related scenarios and response strategies.

## Motivation

Flood response planning requires reasoning across multiple sources of information, including satellite observations, terrain characteristics, transportation networks, infrastructure exposure, and limited emergency resources.

FloodTwin investigates how these heterogeneous sources can be integrated into a single computational framework to support:

- Satellite-based floodwater detection.
- Physics-based simulation of flood dynamics and interventions.
- Identification of potentially exposed infrastructure.
- Flood-aware emergency route planning.
- Optimization of limited rescue resources.
- Evidence-grounded reasoning through an LLM-powered agent.

## Key Features

| Component | Description |
|---|---|
| Satellite Intelligence | Pretrained Radiance v2 deep learning model applied to real Sentinel-1 SAR imagery. |
| Hydrodynamic Simulation | SFINCS-based physics simulation and controlled synthetic intervention experiments. |
| Infrastructure Analysis | Geospatial identification of potentially exposed roads, buildings, and public facilities. |
| Emergency Routing | Graph-based routing with exposure-aware penalties and exclusion policies. |
| Rescue Optimization | Constraint programming for priority-aware resource allocation using OR-Tools CP-SAT. |
| AI Commander | LLM-powered reasoning agent with nine specialized tools and evidence verification. |
| Interactive Digital Twin | Map-based visualization, simulation playback, scenario comparison, and conversational analysis. |

## System Architecture

```mermaid
flowchart TD
    A[Sentinel-1 SAR Imagery] --> B[Radiance v2 Flood Detection]
    C[Terrain and Geographic Data] --> D[SFINCS Hydrodynamic Model]
    E[OpenStreetMap Infrastructure] --> F[Infrastructure Exposure Analysis]
    B --> F
    F --> G[Flood-Aware Road Graph]
    G --> H[Emergency Route Planning]
    H --> I[CP-SAT Resource Optimization]
    B --> J[Scientific Tool Layer]
    D --> J
    F --> J
    H --> J
    I --> J
    J --> K[Evidence-Grounded AI Commander]
    J --> L[FastAPI Backend]
    K --> L
    L --> M[React and MapLibre Digital Twin]
```

Historical satellite analysis and synthetic hydrodynamic experiments are maintained as separate evidence streams to prevent artificial simulation outputs from being mistaken for real flood observations.

## Technical Contributions

### 1. Satellite-Based Flood Intelligence

FloodTwin processes Sentinel-1 Synthetic Aperture Radar (SAR) imagery using the pretrained Radiance v2 model to identify potential surface water.

The satellite processing pipeline generates:

- Georeferenced model scores at 10 m resolution.
- Threshold-based water detection masks.
- Vectorized water polygons.
- Spatial comparisons with UNOSAT flood reference polygons.
- Infrastructure exposure overlays.

The system uses real satellite imagery acquired on 20 August 2025 over Nowshera.

### 2. Physics-Based Hydrodynamic Modelling

FloodTwin integrates SFINCS, a computational hydrodynamic solver, alongside HydroMT for model preparation.

A provisional computational domain was constructed from terrain data, while separate synthetic experiments were executed to investigate solver behaviour and the effects of temporary barriers.

The controlled experiments compare baseline and finite-crest weir configurations, demonstrating how interventions redistribute water depths across a computational domain.

Historical flood reconstruction remains dependent on additional hydraulic boundary and terrain data.

### 3. Exposure-Aware Emergency Routing

A directed transportation graph was reconstructed from OpenStreetMap data, incorporating:

- 7,733 road-network nodes.
- 15,882 directed edges.
- Approximately 481.43 km of unique road-segment length.

Three routing policies were implemented:

- **Normal:** Conventional routing without flood-related penalties.
- **Cautious:** Penalizes road segments associated with detected water or nearby exposure.
- **Conservative:** Excludes road segments based on defined exposure criteria.

This enables comparative analysis of travel efficiency and potential flood exposure.

### 4. Constrained Rescue Resource Optimization

FloodTwin formulates rescue resource allocation as a constraint optimization problem using Google OR-Tools CP-SAT.

The optimization follows a hierarchical objective:

1. Maximize priority-weighted demand served.
2. Minimize estimated travel time.

The framework accounts for limited hypothetical resources, demand priorities, route availability, and allocation constraints.

Optimization results are compared against an urgency-first greedy baseline to evaluate alternative planning strategies.

### 5. Evidence-Grounded AI Commander

The AI Commander provides a natural-language interface to the underlying computational system using Gemini function calling, with optional OpenAI integration.

Rather than relying exclusively on generated responses, the agent retrieves evidence from nine specialized, read-only computational tools.

Its verification mechanisms include:

- Allowlisted tool execution.
- Structured argument validation.
- Bounded tool calls.
- Evidence and numerical claim verification.
- Deterministic fallback summaries.
- Adversarial testing and unsupported-claim handling.

This architecture is designed to improve the reliability of LLM-assisted reasoning by grounding responses in available scientific and computational evidence.

## Experimental Results

| Metric | Result |
|---|---:|
| Geographic study area | 24.92 km² |
| Provisional hydraulic domain | 110.75 km² |
| Provisional computational grid | 33,015 cells |
| Satellite detection resolution | 10 m |
| Model-detected water area | 2.085 km² |
| Spatial overlap with UNOSAT polygons | 0.778 km² |
| Directed road-network nodes | 7,733 |
| Directed road-network edges | 15,882 |
| Road length intersecting detected water | 475.13 m |
| Optimally solved allocation scenarios | 3/3 |
| Specialized AI Commander tools | 9 |
| End-to-end integration workflows passed | 4/4 |

### Routing Case Study

A candidate emergency route between Qazi Medical Complex and DHQ Hospital was evaluated under different exposure policies.

| Metric | Normal Route | Cautious Route |
|---|---:|---:|
| Route distance | 3.711 km | 4.353 km |
| Model-detected water intersection | 304.44 m | 0 m |

The cautious routing policy eliminated intersection with model-detected water on this particular route at the cost of approximately 17.3% additional travel distance.

These results demonstrate the computational trade-off between route efficiency and model-estimated exposure, rather than verified road safety.

### Resource Optimization

CP-SAT established optimality for all three evaluated hypothetical allocation scenarios under their respective constraints.

| Metric | Scenario 1 | Scenario 2 | Scenario 3 |
|---|---:|---:|---:|
| Priority-weighted service | 22 | 22 | 8 |
| Unmet abstract demand | 2 | 2 | 5 |
| Solver status | Optimal | Optimal | Optimal |

Demand units represent hypothetical planning quantities, not actual people or confirmed emergency incidents.

## Interactive Dashboard

The FloodTwin dashboard provides seven integrated demonstration views:

1. Geographic Overview
2. Satellite Intelligence
3. Infrastructure Impact
4. Emergency Routing
5. Rescue Optimization
6. AI Commander
7. Hydrodynamic Simulation

The dashboard supports interactive geographic layers, satellite imagery visualization, route comparisons, optimization scenarios, synthetic simulation playback, and evidence-grounded conversational analysis.

[View Dashboard Screenshots](results/module13/demo_screenshots/) | [Demonstration Guide](docs/MODULE13_DEMO_GUIDE.md)

## Technology Stack

| Category | Technologies |
|---|---|
| Artificial Intelligence | PyTorch, Radiance v2, Gemini, OpenAI |
| Scientific Computing | SFINCS, HydroMT, NumPy, SciPy, Xarray |
| Geospatial Processing | GeoPandas, Rasterio, Shapely, PyProj |
| Graph Algorithms | NetworkX, OSMnx |
| Mathematical Optimization | Google OR-Tools, CP-SAT |
| Backend | Python, FastAPI |
| Frontend | React, TypeScript, MapLibre, Vite |
| Environment | Conda, Miniforge |

## Data Sources

| Source | Purpose |
|---|---|
| Sentinel-1 SAR | Satellite-based water detection |
| UNOSAT | Historical flood reference polygons |
| Copernicus GLO-30 | Surface elevation and terrain preparation |
| OpenStreetMap | Transportation networks and infrastructure |
| Flood Forecasting Division | Historical hydraulic observations and data availability assessment |

Data provenance, preprocessing methods, and availability constraints are documented within the repository.

## Getting Started

### Prerequisites

- Python 3.11 through Conda or Miniforge
- Node.js and npm
- SFINCS v2.4.0 executable for local solver experiments
- Required geographic datasets and model artifacts
- Gemini API key for optional live AI Commander functionality

### 1. Clone the repository

```bash
git clone https://github.com/rajasaifr/floodTwin.git
cd floodTwin
```

### 2. Create the environments

```bash
conda env create -f environment.yml
conda env create -f environment.hydromt-sfincs.yml
conda activate floodtwin
```

### 3. Install frontend dependencies

```bash
cd frontend
npm ci
cd ..
```

### 4. Configure environment variables

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Configure the required model, solver, and API settings in `.env`.

API keys must remain outside version control.

### 5. Prepare local artifacts

Raw satellite imagery, large geographic datasets, model weights, and solver binaries are intentionally excluded from version control.

Follow the documented preparation procedures in [Setup](docs/SETUP.md) and the relevant module documentation before running the complete demonstration.

### 6. Launch FloodTwin

From the repository root, using Windows PowerShell:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start_floodtwin.ps1 -Mode Production
```

Open:

`http://127.0.0.1:8000/`

Select **Start Guided Demo** to explore the complete workflow.

For development mode:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start_floodtwin.ps1 -Mode Development
```

## Repository Structure

```text
floodTwin/
├── backend/          # API, computational services and AI tools
├── frontend/         # Interactive digital twin dashboard
├── config/           # System configuration
├── data/             # Geographic data and processed metadata
├── models/           # Model provenance and configuration
├── scenarios/        # Simulation and planning scenarios
├── scripts/          # Processing, experiments and validation
├── results/          # Experimental results and visualizations
├── docs/             # Technical and research documentation
├── environment.yml
└── environment.hydromt-sfincs.yml
```

## Evaluation and Reproducibility

FloodTwin includes component-level validation, computational experiments, adversarial testing, integration workflows, and browser-based evaluation.

Detailed experimental methodologies and results are available in:

- [Satellite Model Evaluation](docs/MODULE5_EVALUATION.md)
- [Hydrodynamic Intervention Experiments](docs/MODULE4_SIMULATION_COMPARISON.md)
- [Emergency Routing Results](docs/MODULE7_ROUTING_RESULTS.md)
- [Resource Optimization Results](docs/MODULE8_SCENARIOS_AND_RESULTS.md)
- [AI Commander Verification](docs/MODULE10_VERIFICATION.md)
- [Adversarial Testing](docs/MODULE10_ADVERSARIAL_TESTING.md)
- [End-to-End Evaluation](docs/MODULE12_RESULTS.md)
- [Final System Integration](docs/MODULE13_FINAL_INTEGRATION.md)

## Scientific Limitations

FloodTwin is a research prototype rather than an operational disaster management system.

- Historical hydraulic reconstruction of the August 2025 floods has not been completed due to insufficient continuous boundary conditions and corrected channel geometry.
- Satellite detection accuracy has not been established locally because of incomplete reference coverage, acquisition timing differences, and input-domain differences.
- Hydrodynamic intervention experiments use a separate synthetic computational grid.
- Infrastructure intersections represent potential model-based exposure, not confirmed damage.
- Candidate routes and hypothetical rescue assignments are not verified emergency recommendations.
- The application has been demonstrated locally and has not been publicly deployed.

These limitations are explicitly maintained within the system's outputs and documented in the [Known Limitations](docs/MODULE13_KNOWN_LIMITATIONS.md).

## Future Research Directions

- Calibrated historical flood reconstruction using improved hydraulic observations.
- Domain adaptation and uncertainty quantification for satellite-based flood detection.
- Dynamic routing under evolving environmental conditions.
- Robust and multi-objective emergency resource optimization.
- Multi-agent coordination for distributed disaster response planning.
- Improved evidence-grounded reasoning and uncertainty-aware AI agents.

## Research Areas

Agentic AI · AI for Science · Trustworthy AI · Digital Twins · Remote Sensing · Scientific Computing · Graph Algorithms · Mathematical Optimization · Disaster Intelligence

---

*FloodTwin explores how artificial intelligence and computational science can work together to support complex real-world decision-making under uncertainty.*
