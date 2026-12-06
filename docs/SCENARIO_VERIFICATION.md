# Phase 4A — Offline scenario verification

## Scope

This harness evaluates the existing spherical radius predicate against
artificial points along a meridian. It is not a vehicle dynamics simulator,
CARLA integration, braking model, navigation policy, alert system, or
safety certification. It does not call the supervisor or control a vehicle.
The existing randomized Gym examples are separate and are not validated
by this experiment.

## Scenario and uncertainty model

A fixed 100 m radius centered at (0, 0) is a mathematical test fixture.
Four synthetic trajectories remain inside, remain outside, move outward,
or move inward. Their positions are prescribed, not physically simulated.
A seeded uniform along-track offset in [-u, u] metres models bounded
measurement error. The distance interval is classified as inside if its
upper bound is within the inclusive radius, outside if its lower bound is
strictly beyond the radius, and ambiguous otherwise. This uses an assumed
known error bound on a one-dimensional spherical trajectory. It is not
a statistical confidence interval or a validated real GPS error model.
No uncertainty classification is used by the live API.

The fifth scenario injects a missing frame, invalid coordinate, stale
capture tick and duplicate sequence number. Rejected observations retain
the previous accepted sequence. A separate test exercises recovery after
out-of-order input. Ticks are logical counters, not wall-clock deadlines.

## Hazard-oriented research limitations

| Experimental failure mode | Offline check | Remaining limitation |
|---|---|---|
| Boundary misclassification | Known radius trajectories and interval edges | No polygon or road geometry |
| Position noise | Seeded bounded error and ambiguous interval | No multipath, correlated bias or calibrated receiver model |
| Missing or invalid frame | Explicit missing/invalid result | No vehicle fallback or mitigation |
| Stale or repeated frame | Logical tick and sequence validation | No actual network timing or distributed clock model |
| Simulation-to-reality gap | Scope and provenance recorded | No real vehicle, sensor, braking or human validation |

This is an initial research failure-mode inventory, not a formal automotive
hazard analysis or a safety case.

## Reproduce

```bash
python -m pip install ".[test]"
PYTHONPATH=. pytest tests/test_scenario_verification.py
python -m libs.simulation.scenario_verification --commit "$(git rev-parse HEAD)" --output research-artifacts/scenarios.json
```

The dedicated workflow compares repeated JSON reports in one environment and
uploads the frame-by-frame classifications, counts, disagreement counts, seed,
source revision and installed package inventory. No measured result is asserted
before CI completes. Cross-environment floating-point differences are possible.
Phase 4B adds the spatial campaign described below. Simulator integration,
network fault testing and a formal hazard analysis remain future work.

## Phase 4B — Spatial uncertainty and independent geometry

The spatial campaign uses an independent unit-vector cross/dot product and
atan2 central-angle calculation to compare with Haversine on a sphere with
the same radius. Cases cover coincidence, quarter circumference, antipodes,
antimeridian, near-polar points and short distances. This is an independent
formula, not independent surveyed data or an ellipsoidal Earth reference.

An eight-frame prescribed east/north path uses spherical destination
coordinates. The noise generator samples disk-bounded innovations and
forms the convex recurrence e[t] = 0.75 e[t-1] + 0.25 innovation[t].
The 10 m bound is therefore preserved by the triangle inequality. The
recurrence weight is not a measured GPS autocorrelation coefficient.
The campaign compares actual spherical displacement against the assumed
bound and reports definite classification disagreements against the vector
reference. It injects dropped observations, future logical timestamps,
duplicates and stale frames, then tests acceptance of a fresh frame.
This remains a single-stream, logical-tick simulation, not a real receiver,
a network emulator or a vehicle safety fallback.

```bash
PYTHONPATH=. pytest tests/test_spatial_verification.py
python -m libs.simulation.spatial_verification --commit "$(git rev-parse HEAD)" --output research-artifacts/spatial.json
```

CI repeats the spatial campaign, compares JSON reports and uploads the
results alongside the original meridian campaign. No numerical results
are asserted until validation is complete.
