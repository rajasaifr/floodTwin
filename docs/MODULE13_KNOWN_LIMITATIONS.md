# Module 13 known limitations

- **No historical hydraulic reconstruction.** Synthetic SFINCS/barrier outputs use an artificial grid. Continuous Kabul River inflow, downstream stage with a consistent datum, surveyed terrain/bathymetry and a full mass/flux budget remain missing. The barrier test does not measure protection of Nowshera.
- **No local satellite accuracy score.** UNOSAT polygons provide positives without matching confirmed-dry coverage, and acquisition times differ. Sentinel-1 RTC gamma0 imagery differs from the model training domain. IoU, precision, recall and F1 remain unavailable. AI-detected water can include permanent water.
- **No confirmed road or damage status.** OSM inventory is incomplete. Raster/vector intersections are exploratory. Candidate paths use assumed speeds; bridge condition, closures and passability are unverified. No candidate route is guaranteed safe.
- **Hypothetical rescue assignments.** Team staffing, location, capacities, urgency and demand are planning assumptions at real mapped locations. CP-SAT optimality applies only to the encoded scenario, not real outcomes.
- **Commander reliability is bounded.** Nine read-only tools were live-tested previously, eight with forced selection, and 25 offline adversarial cases passed. Module 13 browser tests mock success, multi-turn and outage UI behavior; they do not prove general model factuality or make emergency decisions.
- **Performance and hosting.** The 1,077 kB MapLibre map chunk and 519 kB worker remain large. Browser times are single local runs and depend on warm cache, tiles and hardware. The old Module 12 timing stopped when layer requests completed but its screenshot contained a blank canvas; new timings require rendered features and cannot support a direct speedup claim. Public hosting was not attempted and requires authentication, quota, storage and security work.

FloodTwin remains a hackathon research demonstration, not an operational warning or dispatch service.
