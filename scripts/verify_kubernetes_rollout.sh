#!/usr/bin/env bash
# Run only against the disposable CI cluster, with its isolated kubeconfig.
set -euo pipefail
: "${KUBECONFIG:?Isolated kubeconfig required}"
: "${RUNNER_TEMP:?Temporary runner directory required}"
: "${EVIDENCE_DIR:?Evidence directory required}"
test "$(kubectl config current-context)" = "kind-autoguard-ci"
mkdir -p "$EVIDENCE_DIR"
namespace=autoguard-ci
release=autoguard
work="$(mktemp -d "$RUNNER_TEMP/autoguard-check.XXXXXX")"
chmod 700 "$work"
forward_pid=""
cleanup() {
  if [[ -n "$forward_pid" ]]; then
    kill "$forward_pid" 2>/dev/null || true
    wait "$forward_pid" 2>/dev/null || true
  fi
  rm -rf "$work"
}
trap cleanup EXIT

# Create independent temporary credentials; raw values stay on the runner.
python - "$work" <<'PY'
import hashlib
import pathlib
import secrets
import sys

root = pathlib.Path(sys.argv[1])
for role in ("prediction", "monitoring"):
    token = secrets.token_urlsafe(32)
    (root / (role + ".token")).write_text(token)
    (root / (role + ".digest")).write_text(hashlib.sha256(token.encode()).hexdigest())
PY
kubectl create namespace "$namespace"
kubectl -n "$namespace" create secret generic synthetic-digests \
  --from-file="prediction=$work/prediction.digest" \
  --from-file="monitoring=$work/monitoring.digest"

# Verify the metrics API, rather than treating an HPA manifest as working HPA.
kubectl wait --for=condition=Available apiservice/v1beta1.metrics.k8s.io --timeout=180s
helm_args=(--namespace "$namespace" --atomic --wait --timeout 5m --history-max 10)
chart=infra/helm/autoguard
values=infra/helm/kind-ci-values.yaml

check_release() {
  local expected_tag="$1"
  # HPA-managed Deployments can start with one replica. Allow reconciliation
  # and EndpointSlice propagation before checking the final ready contract.
  local ready=false
  for _ in $(seq 1 90); do
    if kubectl -n "$namespace" get deployment "$release" -o json | jq -e \
      --arg image "autoguard-ci:$expected_tag" \
      '.spec.template.spec.containers[0].image == $image and
       .status.observedGeneration == .metadata.generation and
       .status.updatedReplicas == .spec.replicas and
       .status.readyReplicas == .spec.replicas and
       .status.replicas == .spec.replicas and .spec.replicas >= 2' >/dev/null &&
       kubectl -n "$namespace" get endpointslices \
       -l "kubernetes.io/service-name=$release" -o json | jq -e \
       '[.items[].endpoints[] | select(.conditions.ready == true)] | length >= 2' >/dev/null; then
      ready=true
      break
    fi
    sleep 2
  done
  if [[ "$ready" != true ]]; then
    echo "Deployment did not converge to ready replicas and service endpoints" >&2
    return 1
  fi
  kubectl -n "$namespace" rollout status deployment/"$release" --timeout=180s

  # Reopen the port forward after each rollout; it is not a load-balancer test.
  kubectl -n "$namespace" port-forward --address 127.0.0.1 service/"$release" 18080:8000 \
    >"$work/port-forward.log" 2>&1 &
  forward_pid=$!
  python - "$work" <<'PY'
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request

root = pathlib.Path(sys.argv[1])
base = "http://127.0.0.1:18080"


def request(path, token=None, payload=None):
    headers = {}
    if token:
        headers["Authorization"] = "Bearer " + token
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode()
    req = urllib.request.Request(base + path, data=body, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


for _ in range(30):
    try:
        if request("/health/ready")[0] == 200:
            break
    except OSError:
        pass
    time.sleep(1)
else:
    raise AssertionError("Service did not become ready")

prediction = (root / "prediction.token").read_text()
monitoring = (root / "monitoring.token").read_text()
payload = {"lat": 40, "lon": -83, "vehicle_id": "sim-kubernetes"}
assert request("/predict", payload=payload)[0] == 401
assert request("/predict", monitoring, payload)[0] == 403
status, body = request("/predict", prediction, payload)
assert status == 200
assert json.loads(body)["geofence_valid"] is True
assert request("/metrics", prediction)[0] == 403
status, body = request("/metrics", monitoring)
assert status == 200
assert b"autoguard_http_requests_total" in body
print("Protected API smoke checks passed")
PY
  kill "$forward_pid"
  wait "$forward_pid" 2>/dev/null || true
  forward_pid=""
  echo "Verified release image $expected_tag" | tee -a "$EVIDENCE_DIR/stages.txt"
}

helm upgrade --install "$release" "$chart" -f "$values" "${helm_args[@]}"
check_release revision-one

# Wait for live CPU and memory metrics to reach the HPA controller.
kubectl -n "$namespace" wait --for=condition=ScalingActive hpa/"$release" --timeout=180s
for _ in $(seq 1 60); do
  if kubectl -n "$namespace" get hpa "$release" -o json | jq -e \
    '(.status.currentMetrics // [] | map(select(.type == "Resource" and .resource.current.averageUtilization != null) | .resource.name) | sort) == ["cpu","memory"]' >/dev/null; then
    break
  fi
  sleep 3
done
kubectl -n "$namespace" get hpa "$release" -o json | tee "$EVIDENCE_DIR/hpa.json" | jq -e \
  '(.status.currentMetrics // [] | map(select(.type == "Resource" and .resource.current.averageUtilization != null) | .resource.name) | sort) == ["cpu","memory"]' >/dev/null
echo "HPA received CPU and memory utilization" | tee -a "$EVIDENCE_DIR/stages.txt"

helm upgrade "$release" "$chart" -f "$values" --set image.tag=revision-two "${helm_args[@]}"
check_release revision-two

# An intentionally absent local image must fail to start, forcing atomic rollback.
if helm upgrade "$release" "$chart" -f "$values" --set image.tag=intentionally-absent \
    --namespace "$namespace" --atomic --wait --timeout 90s --history-max 10 \
    >"$EVIDENCE_DIR/failed-upgrade.txt" 2>&1; then
  echo "Expected failed upgrade unexpectedly succeeded" >&2
  exit 1
fi
helm history "$release" -n "$namespace" -o json | tee "$EVIDENCE_DIR/atomic-history.json" | jq -e \
  'any(.[]; .status == "failed") and (last.status == "deployed")' >/dev/null
check_release revision-two
echo "Atomic rollback restored revision-two" | tee -a "$EVIDENCE_DIR/stages.txt"

helm rollback "$release" 1 --namespace "$namespace" --wait --timeout 5m
check_release revision-one
helm history "$release" -n "$namespace" -o json >"$EVIDENCE_DIR/final-history.json"
echo "Explicit rollback restored revision-one" | tee -a "$EVIDENCE_DIR/stages.txt"
