#!/bin/bash
set -euo pipefail
: "${LAB_CONTEXT:?Dedicated local context required}"
namespace="shard-demo-$$"
k(){ kubectl --context "$LAB_CONTEXT" -n "$namespace" "$@"; }
docker build -t shard-demo:v2 .
k create namespace "$namespace"
trap 'k delete namespace "$namespace" --wait=false' EXIT
python -c 'import secrets;print(secrets.token_hex())' | k create secret generic fleet --from-file=FLEET_TOKEN=/dev/stdin
k create deployment scheduler --image=shard-demo:v2
k set env deployment/scheduler --from=secret/fleet TTL=4
k expose deployment scheduler --port 8000
k rollout status deployment/scheduler --timeout=90s
sleep 2
launch(){
  k run "$1" --image=shard-demo:v2 --restart=Never --dry-run=client -o json --command -- sh -ec "cd /opt/shard && python kube.py $2" |
  python -c 'import sys,json; d=json.load(sys.stdin); d["spec"]["automountServiceAccountToken"]=False; d["spec"]["containers"][0]["envFrom"]=[{"secretRef":{"name":"fleet"}}]; print(json.dumps(d))' | k apply -f -
}
launch reporter submit
k wait --for=condition=Ready pod/reporter --timeout=60s
sleep 2
for i in 1 2 3; do launch "runner-$i" worker; done
k wait --for=jsonpath='{.status.phase}'=Succeeded pod/reporter --timeout=200s
k logs reporter > results/cluster.json
python -c 'import json; d=json.load(open("results/cluster.json"));assert d["passed"] and len(d["jobs"])==32; print(len(d["jobs"]))'
