"""FloodTwin local development API."""

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import Response
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Literal
from pathlib import Path
import mimetypes

from backend.simulation.service import SimulationError, SimulationService
from backend.simulation.interventions.service import DEFAULT_BARRIER, InterventionService, validate_intervention
from backend.satellite import service as satellite_service
from backend.impact import service as impact_service
from backend.routing.service import RoutingError, get_engine
from backend.optimization import service as optimization_service
from backend.commander.models import ChatRequest, ChatResponse
from backend.commander.service import CommanderError, service as commander_service
from backend.commander.tools import schemas as commander_schemas
from backend.api import dashboard

app = FastAPI(title="FloodTwin", version="0.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str | int]:
    return {"status": "ok", "project": "FloodTwin", "module": 0}


simulation_service = SimulationService()
intervention_service = InterventionService()


@app.get("/simulations/models")
def simulation_models() -> list[dict]:
    return simulation_service.list_models()


@app.get("/simulations/models/{model_id}")
def simulation_model(model_id: str) -> dict:
    try:
        return simulation_service.model_info(model_id)
    except SimulationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/simulations/models/{model_id}/runs", status_code=202)
def start_simulation(model_id: str) -> dict:
    try:
        return simulation_service.start(model_id)
    except SimulationError as exc:
        raise HTTPException(status_code=404 if str(exc) == "Unknown model ID" else 409,
                            detail=str(exc)) from exc


@app.get("/simulations/runs/{run_id}")
def simulation_status(run_id: str) -> dict:
    try:
        return simulation_service.status(run_id)
    except SimulationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/simulations/runs/{run_id}/result")
def simulation_result(run_id: str) -> dict:
    try:
        return simulation_service.result_metadata(run_id)
    except SimulationError as exc:
        raise HTTPException(status_code=404 if str(exc) in ("Unknown run ID", "Invalid run ID") else 409,
                            detail=str(exc)) from exc


@app.get("/interventions/types")
def intervention_types() -> list[dict]:
    return [{"intervention_type": "temporary_barrier", "sfincs_structure": "weir",
             "model_id": "technical_smoke_synthetic", "classification": "synthetic_counterfactual_only",
             "historical_nowshera_runnable": False}]


@app.post("/interventions/validate")
def intervention_validate(config: dict = Body(...)) -> dict:
    try:
        return {"valid": True, "config": validate_intervention(config)}
    except SimulationError as exc:
        code = 409 if config.get("model_id") == "nowshera_provisional_60m" else 422
        raise HTTPException(status_code=code, detail=str(exc)) from exc


@app.post("/interventions/scenarios", status_code=201)
def intervention_run(config: dict = Body(...)) -> dict:
    try:
        return intervention_service.run(config)
    except SimulationError as exc:
        code = 409 if config.get("model_id") == "nowshera_provisional_60m" else 422
        raise HTTPException(status_code=code, detail=str(exc)) from exc


@app.get("/interventions/scenarios/{job_id}")
def intervention_status(job_id: str) -> dict:
    try:
        return intervention_service.status(job_id)
    except SimulationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/interventions/scenarios/{job_id}/comparison")
def intervention_comparison(job_id: str) -> dict:
    try:
        return intervention_service.comparison(job_id)
    except SimulationError as exc:
        raise HTTPException(status_code=404 if "job ID" in str(exc) else 409,
                            detail=str(exc)) from exc


@app.get("/satellite/status")
def satellite_status() -> dict:
    return satellite_service.status()


@app.get("/satellite/observations")
def satellite_observations() -> dict:
    try:
        return satellite_service.observations()
    except satellite_service.SatelliteResultError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/satellite/results")
def satellite_results() -> list[dict]:
    return satellite_service.list_results()


@app.get("/satellite/results/{result_id}")
def satellite_result(result_id: str) -> dict:
    try:
        return satellite_service.result(result_id)
    except satellite_service.SatelliteResultError as exc:
        raise HTTPException(status_code=404 if "Unknown" in str(exc) else 503, detail=str(exc)) from exc


@app.get("/satellite/results/{result_id}/metrics")
def satellite_metrics(result_id: str) -> dict:
    try:
        return satellite_service.metrics(result_id)
    except satellite_service.SatelliteResultError as exc:
        raise HTTPException(status_code=404 if "Unknown" in str(exc) else 503, detail=str(exc)) from exc


@app.get("/impact/status")
def impact_status() -> dict:
    try:
        summary = impact_service.read_summary()
        return {"status": "ready_exploratory", "module": 6, "classification": summary["classification"],
                "source": "Module 5 satellite-model mask", "synthetic_sfincs_included": False}
    except impact_service.ImpactError as exc:
        return {"status": "unavailable", "module": 6, "reason": str(exc)}


@app.get("/impact/summary")
def impact_summary() -> dict:
    try:
        return impact_service.read_summary()
    except impact_service.ImpactError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/impact/roads")
def impact_roads() -> dict:
    try:
        return impact_service.read_layer("exposed_roads")
    except impact_service.ImpactError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/impact/facilities")
def impact_facilities() -> dict:
    try:
        return impact_service.read_layer("exposed_facilities")
    except impact_service.ImpactError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


class RouteRequest(BaseModel):
    origin: list[float] = Field(min_length=2, max_length=2)
    destination: list[float] = Field(min_length=2, max_length=2)
    policy: Literal["normal", "cautious", "conservative"] = "cautious"
    travel_mode: Literal["driving"] = "driving"
    exposure_penalty: float = Field(default=10.0, ge=0, le=100)
    alternatives: int = Field(default=3, ge=1, le=3)


@app.get("/routing/status")
def routing_status() -> dict:
    try:
        engine = get_engine()
        return {"status": "ready_exploratory", "module": 7, "nodes": engine.graph.number_of_nodes(),
                "edges": engine.graph.number_of_edges(), "classification": "candidate_routes_not_verified_safe"}
    except RoutingError as exc:
        return {"status": "unavailable", "module": 7, "reason": str(exc)}


@app.get("/routing/network")
def routing_network() -> dict:
    try:
        return get_engine().metadata
    except RoutingError as exc:
        raise HTTPException(status_code=exc.code, detail=str(exc)) from exc


@app.post("/routing/route")
def routing_route(request: RouteRequest) -> dict:
    try:
        result = get_engine().route(request.origin, request.destination, request.policy, request.exposure_penalty)
        if not result["reachable"]:
            raise RoutingError(result["reason"], 409)
        return result
    except RoutingError as exc:
        raise HTTPException(status_code=exc.code, detail=str(exc)) from exc


@app.post("/routing/alternatives")
def routing_alternatives(request: RouteRequest) -> dict:
    try:
        return get_engine().alternatives(request.origin, request.destination, request.policy,
                                         request.exposure_penalty, request.alternatives)
    except RoutingError as exc:
        raise HTTPException(status_code=exc.code, detail=str(exc)) from exc


@app.post("/routing/compare")
def routing_compare(request: RouteRequest) -> dict:
    try:
        return get_engine().compare(request.origin, request.destination, request.exposure_penalty)
    except RoutingError as exc:
        raise HTTPException(status_code=exc.code, detail=str(exc)) from exc


class OptimizationRequest(BaseModel):
    scenario_id: Literal["normal_conditions", "flood_aware", "limited_resources"]
    max_solver_seconds: float = Field(default=5.0, ge=0.1, le=10)


@app.get("/optimization/status")
def optimization_status() -> dict:
    try:
        available = optimization_service.scenarios()
        return {"status": "ready_hypothetical", "module": 8, "scenario_ids": sorted(available),
                "results_available": (optimization_service.ROOT / "data/processed/module8/optimization_results.json").is_file(),
                "real_dispatch": False}
    except optimization_service.OptimizationError as exc:
        return {"status": "unavailable", "module": 8, "reason": str(exc)}


@app.get("/optimization/scenarios")
def optimization_scenarios() -> dict:
    try:
        return {"classification": "hypothetical_operational_scenarios",
                "scenarios": [item.model_dump(mode="json") for item in optimization_service.scenarios().values()]}
    except optimization_service.OptimizationError as exc:
        raise HTTPException(status_code=exc.code, detail=str(exc)) from exc


@app.post("/optimization/solve")
def optimization_solve(request: OptimizationRequest) -> dict:
    try:
        result, _ = optimization_service.solve_scenario(request.scenario_id, request.max_solver_seconds)
        return result
    except (optimization_service.OptimizationError, RoutingError) as exc:
        raise HTTPException(status_code=exc.code, detail=str(exc)) from exc


@app.get("/optimization/results/{result_id}")
def optimization_result(result_id: str) -> dict:
    try:
        return optimization_service.stored_result(result_id)
    except optimization_service.OptimizationError as exc:
        raise HTTPException(status_code=exc.code, detail=str(exc)) from exc


@app.post("/optimization/compare")
def optimization_compare(request: OptimizationRequest) -> dict:
    try:
        result, _ = optimization_service.solve_scenario(request.scenario_id, request.max_solver_seconds)
        return {"scenario_id": request.scenario_id, "classification": result["classification"],
                "solver_status": result["optimization"]["solver_status"],
                "optimization": {"assignments": result["optimization"]["assignments"],
                                 "metrics": result["optimization"]["metrics"]},
                "greedy": result["greedy_baseline"], "warnings": result["warnings"]}
    except (optimization_service.OptimizationError, RoutingError) as exc:
        raise HTTPException(status_code=exc.code, detail=str(exc)) from exc


@app.get("/commander/status")
def commander_status() -> dict:
    return commander_service.status()


@app.get("/commander/tools")
def commander_tools() -> dict:
    return {"tools": [{"name": tool["name"], "parameters": tool["parameters"]}
                      for tool in commander_schemas()], "execution": "backend_read_only_allowlisted"}


@app.post("/commander/chat", response_model=ChatResponse)
def commander_chat(request: ChatRequest) -> dict:
    try:
        return commander_service.chat(request)
    except CommanderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@app.get("/dashboard/layers")
def dashboard_layers() -> dict:
    return {"layers": list(dashboard.VECTOR_FILES), "rasters": list(dashboard.RASTERS),
            "crs": "EPSG:4326", "max_features_per_layer": dashboard.MAX_FEATURES}


@app.get("/dashboard/layers/{name}")
def dashboard_layer(name: str, response: Response) -> dict:
    try:
        response.headers["Cache-Control"] = "public, max-age=3600"
        return dashboard.layer(name)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/dashboard/rasters/{name}/metadata")
def dashboard_raster_metadata(name: str) -> dict:
    try:
        return dashboard.raster_image(name)[1]
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(503, str(exc)) from exc


@app.get("/dashboard/rasters/{name}.png")
def dashboard_raster_png(name: str) -> Response:
    try:
        return Response(dashboard.raster_image(name)[0], media_type="image/png",
                        headers={"Cache-Control": "public, max-age=3600"})
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(503, str(exc)) from exc


@app.get("/dashboard/synthetic/status")
def dashboard_synthetic_status() -> dict:
    return {"smoke": dashboard.latest_smoke_run(), "comparison_available":
            (dashboard.ROOT / "results/module4/latest_job.json").is_file(),
            "warning": "Synthetic Technical Demonstration: Not a Nowshera Flood Forecast."}


@app.get("/dashboard/synthetic/barrier-config")
def dashboard_barrier_config() -> dict:
    return {"config": DEFAULT_BARRIER, "classification": "synthetic_counterfactual_only"}


@app.get("/dashboard/synthetic/frames/{kind}/{index}")
def dashboard_synthetic_frame(kind: str, index: int) -> dict:
    if kind not in ("smoke", "baseline", "barrier", "difference"):
        raise HTTPException(404, "Unknown synthetic frame kind")
    try:
        return dashboard.synthetic_frame(kind, index)
    except IndexError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(503, str(exc)) from exc


@app.get("/dashboard/synthetic/comparison")
def dashboard_synthetic_comparison() -> dict:
    try:
        return dashboard.comparison_summary()
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(503, str(exc)) from exc


# Local production build: API and frontend share one origin, keeping Gemini
# credentials and all tool execution on the backend.
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
# Windows can serve .mjs as text/plain; module workers require JavaScript MIME.
mimetypes.add_type("text/javascript", ".mjs")
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="frontend-assets")


@app.get("/", include_in_schema=False)
def frontend_index() -> FileResponse:
    index = FRONTEND_DIST / "index.html"
    if not index.is_file():
        raise HTTPException(503, "Frontend production build missing. Run npm.cmd run build in frontend.")
    return FileResponse(index)
