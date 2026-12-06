#!/usr/bin/env bash
# Preserve the full scanner report. Block every critical finding and any
# high-severity vulnerability with a vendor fix available.
set -euo pipefail
report="${1:?Trivy JSON report required}"
jq -e '(.Results | type == "array" and length > 0) and
       all(.Results[]; ((.Vulnerabilities // []) | type == "array"))' "$report" >/dev/null
jq -r '
  [.Results[] | .Target as $target | (.Vulnerabilities // [])[] |
   {target: $target, id: .VulnerabilityID, package: .PkgName,
    severity: .Severity, installed: .InstalledVersion,
    fixed: (.FixedVersion // ""), path: (.PkgPath // ""),
    layer: (.Layer.DiffID // "")}] as $all |
  "Total findings: \($all | length)",
  ($all | group_by(.severity)[] | "\(.[0].severity): \(length)"),
  "Release-blocking findings:",
  ($all[] | select(.severity == "CRITICAL" or
    (.severity == "HIGH" and .fixed != "")) | @json),
  "Unfixed high-severity findings (requires explicit review):",
  ($all[] | select(.severity == "HIGH" and .fixed == "") | @json)
' "$report"
jq -e '[.Results[] | (.Vulnerabilities // [])[] |
  select(.Severity == "CRITICAL" or
  (.Severity == "HIGH" and ((.FixedVersion // "") != "")))] | length == 0' "$report" >/dev/null
