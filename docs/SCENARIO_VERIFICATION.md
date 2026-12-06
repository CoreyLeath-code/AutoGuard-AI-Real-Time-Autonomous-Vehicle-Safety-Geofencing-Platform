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
Future work: independent geometry oracle, two-dimensional and correlated
noise, simulator integration, network fault testing and a formal hazard analysis.
