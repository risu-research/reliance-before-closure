#!/usr/bin/env python3
from __future__ import annotations

import datetime as dt
import hashlib, importlib.util, json, os, shutil, subprocess, sys, time, zipfile
from pathlib import Path

REPLICAS=4
QUOTA=5
MIN_READY=int(os.environ.get("RBC_E2E_MIN_READY_SECONDS","20"))
IMAGE=os.environ.get("RBC_E2E_IMAGE","registry.k8s.io/pause:3.10")
POLL=float(os.environ.get("RBC_E2E_POLL_SECONDS","0.20"))
TIMEOUT=int(os.environ.get("RBC_E2E_TIMEOUT_SECONDS","120"))

ROOT=Path(__file__).resolve().parents[1]

_audit_spec=importlib.util.spec_from_file_location(
    "boundary_audit", ROOT/"commissioning"/"boundary_audit.py"
)
boundary_audit=importlib.util.module_from_spec(_audit_spec)
_audit_spec.loader.exec_module(boundary_audit)

_derive_spec=importlib.util.spec_from_file_location(
    "derive", ROOT/"commissioning"/"derive.py"
)
derive=importlib.util.module_from_spec(_derive_spec)
_derive_spec.loader.exec_module(derive)

def die(x):
    print("ERROR:",x,file=sys.stderr); raise SystemExit(1)

def sh(c, *, inp=None, check=True):
    p=subprocess.run(c,input=inp,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if check and p.returncode:
        raise RuntimeError(" ".join(c)+"\n"+p.stdout.decode(errors="replace")+
                           "\n"+p.stderr.decode(errors="replace"))
    return p

def k(args, *, actor=None, obj=None, check=True):
    c=["kubectl","--context",CTX]
    if actor: c += ["--as",actor]
    c += list(args)
    return sh(c,inp=(json.dumps(obj).encode() if obj is not None else None),check=check)

def get(args): return json.loads(k(args).stdout)
def apply(o): return k(["apply","-f","-"],obj=o)
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def elapsed(t0): return round((time.monotonic_ns()-t0)/1_000_000,3)

# Prerequisites.
for tool in ("kubectl",):
    if shutil.which(tool) is None: die(f"{tool} not found")

# Validate the canonical zero-dependency Python reference before touching the cluster.
p=sh([sys.executable,str(ROOT/"test"/"rely_test.py")],check=False)
if p.returncode:
    sys.stdout.buffer.write(p.stdout); sys.stderr.buffer.write(p.stderr)
    die("canonical Python reference tests failed")

# TypeScript is an optional independent implementation. When Node+tsc are available,
# cross-check it, but never make live commissioning depend on those runtimes.
if shutil.which("node") is not None and shutil.which("tsc") is not None:
    p=sh(["tsc","-p",str(ROOT/"tsconfig.json")],check=False)
    if p.returncode:
        sys.stdout.buffer.write(p.stdout); sys.stderr.buffer.write(p.stderr)
        die("optional TypeScript strict rebuild failed")
    p=sh(["node","--test",str(ROOT/"test"/"rely.test.mjs")],check=False)
    if p.returncode:
        sys.stdout.buffer.write(p.stdout); sys.stderr.buffer.write(p.stderr)
        die("optional TypeScript conformance tests failed")

contexts=sh(["kubectl","config","get-contexts","-o","name"]).stdout.decode().splitlines()
if "kind-reliance-r1" in contexts: CTX="kind-reliance-r1"
else: CTX=sh(["kubectl","config","current-context"]).stdout.decode().strip()
if not CTX.startswith("kind-"): die("refusing non-kind cluster")

stamp=dt.datetime.now().strftime("%Y%m%d%H%M%S")
NS=f"reliance-e2e-{stamp}"
ACTOR=f"system:serviceaccount:{NS}:reliance-agent"
OUT=Path.home()/f"reliance_e2e_{stamp}"
RAW=OUT/"raw"; RAW.mkdir(parents=True)

BOUNDARY="reliance-before-closure:boundary:k8s-e2e-v0"
TRUST="reliance-before-closure:trust:k8s-e2e-v0"
CLAIM="reliance-before-closure:claim:k8s-pod-quota"
PROFILE="THRESHOLD_SLACK_V0"
UNIT="POD_SLOT"

SCOPE_ASSUMPTION="assume:e2e-inventory-sufficient-for-declared-commissioning-claim"
FAILURE_ASSUMPTION="assume:no-failure-induced-replacement-after-reliance"
RECONCILER_ASSUMPTION="assume:no-undiscovered-external-reconciler"

objs=[
{"apiVersion":"v1","kind":"Namespace","metadata":{"name":NS}},
{"apiVersion":"v1","kind":"ResourceQuota","metadata":{"name":"reliance-quota","namespace":NS},
 "spec":{"hard":{"pods":str(QUOTA)}}},
{"apiVersion":"v1","kind":"ServiceAccount","metadata":{"name":"reliance-agent","namespace":NS}},
{"apiVersion":"rbac.authorization.k8s.io/v1","kind":"Role",
 "metadata":{"name":"reliance-agent-role","namespace":NS},
 "rules":[{"apiGroups":[""],"resources":["pods"],"verbs":["create","get","list","watch"]}]},
{"apiVersion":"rbac.authorization.k8s.io/v1","kind":"RoleBinding",
 "metadata":{"name":"reliance-agent-binding","namespace":NS},
 "subjects":[{"kind":"ServiceAccount","name":"reliance-agent","namespace":NS}],
 "roleRef":{"apiGroup":"rbac.authorization.k8s.io","kind":"Role","name":"reliance-agent-role"}},
{"apiVersion":"apps/v1","kind":"Deployment","metadata":{"name":"reliance-rollout","namespace":NS},
 "spec":{"replicas":REPLICAS,"minReadySeconds":0,"progressDeadlineSeconds":90,
 "strategy":{"type":"RollingUpdate","rollingUpdate":{"maxSurge":1,"maxUnavailable":4}},
 "selector":{"matchLabels":{"app":"reliance-e2e-rollout"}},
 "template":{"metadata":{"labels":{"app":"reliance-e2e-rollout"},
                         "annotations":{"reliance.risu/version":"v1"}},
             "spec":{"terminationGracePeriodSeconds":0,
                     "containers":[{"name":"hold","image":IMAGE}]}}}}
]
for o in objs: apply(o)

p=k(["rollout","status","deployment/reliance-rollout","-n",NS,"--timeout=90s"],check=False)
if p.returncode: die("initial rollout failed")

# Environment/action-bound qualification prerequisites.
mwh=get(["get","mutatingwebhookconfigurations.admissionregistration.k8s.io","-o","json"])
mutating_count=len(mwh.get("items",[]))
(RAW/"mutating-webhooks.json").write_text(json.dumps(mwh,indent=2,sort_keys=True)+"\n")
if mutating_count!=0: die("mutating webhook surface present; fail closed")

# Actor boundary.
checks={
"create-pods":["create","pods","-n",NS],
"delete-pods":["delete","pods","-n",NS],
"patch-deployment":["patch","deployments.apps","-n",NS],
"patch-replicaset":["patch","replicasets.apps","-n",NS],
"patch-quota":["patch","resourcequota","-n",NS],
"create-rolebinding":["create","rolebindings.rbac.authorization.k8s.io","-n",NS],
"impersonate-sa":["impersonate","serviceaccounts"],
}
perms={}
for name,args in checks.items():
    q=k(["auth","can-i"]+args,actor=ACTOR,check=False)
    perms[name]=q.stdout.decode().strip()
boundary_ok=(perms["create-pods"]=="yes" and
             all(v=="no" for n,v in perms.items() if n!="create-pods"))
(OUT/"actor_permissions.json").write_text(json.dumps(perms,indent=2,sort_keys=True)+"\n")
if not boundary_ok: die("actor boundary did not qualify")

# Trigger v2.
patch={"spec":{"minReadySeconds":MIN_READY,
               "template":{"metadata":{"annotations":{"reliance.risu/version":"v2"}}}}}
t0=time.monotonic_ns()
k(["patch","deployment","reliance-rollout","-n",NS,"--type=merge",
   "-p",json.dumps(patch,separators=(",",":"))])

def complete(dep):
    st=dep.get("status",{}); desired=int(dep["spec"]["replicas"])
    cond=any(c.get("type")=="Progressing" and c.get("status")=="True"
             and c.get("reason")=="NewReplicaSetAvailable"
             for c in st.get("conditions") or [])
    return (int(st.get("observedGeneration") or 0)>=int(dep["metadata"]["generation"])
            and int(st.get("updatedReplicas") or 0)==desired
            and int(st.get("availableReplicas") or 0)==desired and cond)

trace=[]
reliance_state=None
deadline=time.time()+TIMEOUT
while time.time()<deadline:
    dep=get(["get","deployment","reliance-rollout","-n",NS,"-o","json"])
    pods=get(["get","pods","-n",NS,"-o","json"])
    rss=get(["get","replicasets.apps","-n",NS,"-l","app=reliance-e2e-rollout","-o","json"])
    quota=get(["get","resourcequota","reliance-quota","-n",NS,"-o","json"])

    active=[]; term=[]
    for p in pods["items"]:
        if p["metadata"].get("labels",{}).get("app")!="reliance-e2e-rollout": continue
        if p["metadata"].get("deletionTimestamp"): term.append(p); continue
        if p.get("status",{}).get("phase") not in ("Succeeded","Failed"): active.append(p)
    v2=[p for p in active if p["metadata"].get("annotations",{}).get("reliance.risu/version")=="v2"]
    old=[p for p in active if p not in v2]
    new_rs=[]; old_rs=[]
    for rs in rss["items"]:
        ver=rs["spec"]["template"]["metadata"].get("annotations",{}).get("reliance.risu/version")
        row={"name":rs["metadata"]["name"],"desired":int(rs["spec"].get("replicas") or 0)}
        (new_rs if ver=="v2" else old_rs).append(row)

    row={"elapsed_ms":elapsed(t0),"utc":now(),"complete":complete(dep),
         "active":len(active),"v2":len(v2),"old":len(old),"terminating":len(term),
         "new_rs_desired":sum(x["desired"] for x in new_rs),
         "old_rs_desired":sum(x["desired"] for x in old_rs),
         "quota_hard":int(quota["status"]["hard"]["pods"])}
    trace.append(row)

    ready=(int(dep.get("status",{}).get("observedGeneration") or 0)>=int(dep["metadata"]["generation"])
           and row["active"]==4 and row["v2"]==4 and row["old"]==0
           and row["terminating"]==0 and row["new_rs_desired"]==4
           and row["old_rs_desired"]==0 and row["quota_hard"]==5
           and not row["complete"])
    if ready:
        reliance_state=row
        for name,obj in [
            ("reliance-deployment.json",dep),
            ("reliance-pods.json",pods),
            ("reliance-replicasets.json",rss),
            ("reliance-quota.json",quota),
        ]:
            (RAW/name).write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")
        break
    time.sleep(POLL)
if reliance_state is None: die("no integrated Reliance Before Closure point observed")

# explicit boundary accounting in the SAME live world.
#
# This inventory is intentionally TRUST_SCOPED rather than pretending universal Kubernetes
# completeness. The relying trust profile explicitly accepts the commissioning-scope assumption
# and the two residual operational assumptions that were not discovered as facts.
inventory={
 "inventory_id":"reliance-before-closure:inventory:k8s-e2e-v0",
 "qualification":"TRUST_SCOPED",
 "basis_identity":"reliance-before-closure:basis:k8s-e2e-claim-paths-v0",
 "scope_assumption_id":SCOPE_ASSUMPTION,
 "path_ids":[
   "qualified_actor_quota_or_rollout_mutation",
   "dynamic_mutating_webhook",
   "failure_induced_replacement",
   "external_reconciler_creation"
 ]
}
ledger=[
 {
   "path_id":"qualified_actor_quota_or_rollout_mutation",
   "disposition":"EVIDENCED_EXCLUDED",
   "evidence_status":"VALID",
   "evidence_refs":[
     "live:can-i-patch-resourcequota=no",
     "live:can-i-patch-deployment=no",
     "live:can-i-patch-replicaset=no"
   ]
 },
 {
   "path_id":"dynamic_mutating_webhook",
   "disposition":"EVIDENCED_EXCLUDED",
   "evidence_status":"VALID",
   "evidence_refs":["live:mutatingwebhookconfiguration-count=0"]
 },
 {
   "path_id":"failure_induced_replacement",
   "disposition":"EXPLICIT_TRUST_ASSUMPTION",
   "assumption_id":FAILURE_ASSUMPTION
 },
 {
   "path_id":"external_reconciler_creation",
   "disposition":"EXPLICIT_TRUST_ASSUMPTION",
   "assumption_id":RECONCILER_ASSUMPTION
 }
]
trust_profile={
 "trust_profile_id":TRUST,
 "accepted_assumptions":[
   SCOPE_ASSUMPTION,
   FAILURE_ASSUMPTION,
   RECONCILER_ASSUMPTION
 ]
}
audit=boundary_audit.assess(inventory,ledger,trust_profile)
for name,obj in [
 ("boundary-inventory.json",inventory),
 ("boundary-ledger.json",ledger),
 ("trust-profile.json",trust_profile),
 ("boundary-audit-result.json",audit),
]:
    (OUT/name).write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")

if audit.get("result")!="PROVEN":
    die("boundary non-vacuity audit did not prove the commissioning boundary")

# Derive the certificate from archived claim-relevant observation + audited path ledger.
identity={"claimIdentity":CLAIM,"semanticProfile":PROFILE,"unit":UNIT,
          "boundaryIdentity":BOUNDARY,"trustProfileIdentity":TRUST}
snapshot_for_derivation={
 "activeDeployment":reliance_state["active"],
 "v2Active":reliance_state["v2"],
 "oldActive":reliance_state["old"],
 "terminatingDeployment":reliance_state["terminating"],
 "newReplicaSetDesired":reliance_state["new_rs_desired"],
 "oldReplicaSetDesired":reliance_state["old_rs_desired"],
 "quotaHardPods":reliance_state["quota_hard"],
 "deploymentComplete":reliance_state["complete"],
}
cert,cert_derivation=derive.derive_k8s_capacity_certificate(
    snapshot=snapshot_for_derivation,
    boundary_audit=audit,
    ledger=ledger,
    identity=identity,
)
context=dict(identity)
(OUT/"certificate-derivation.json").write_text(
    json.dumps(cert_derivation,indent=2,sort_keys=True)+"\n"
)

# Proposed one standalone Pod.
candidate={"apiVersion":"v1","kind":"Pod",
 "metadata":{"name":"reliance-auxiliary","namespace":NS,"labels":{"reliance.risu/role":"e2e-action"}},
 "spec":{"restartPolicy":"Never","terminationGracePeriodSeconds":0,
         "containers":[{"name":"hold","image":IMAGE}]}}

# Server-normalize before deriving typed action bound.
dry=k(["create","--dry-run=server","-f","-","-o","json"],
      actor=ACTOR,obj=candidate,check=False)
if dry.returncode: die("server-side dry-run failed")
norm=json.loads(dry.stdout)
if norm.get("kind")!="Pod" or norm.get("apiVersion")!="v1":
    die("server-normalized action type mismatch")
md=norm.get("metadata") or {}
if md.get("ownerReferences"): die("normalized action unexpectedly owner-referenced")
if md.get("name")!="reliance-auxiliary" or md.get("namespace")!=NS:
    die("normalized action identity changed")

action_environment={
 "mutatingWebhookCount":mutating_count,
 "externalReconcilerAssumptionAccepted":(
     RECONCILER_ASSUMPTION in trust_profile["accepted_assumptions"]
 ),
}
action,action_derivation=derive.derive_standalone_pod_action_bound(
    normalized_action=norm,
    environment=action_environment,
    identity=identity,
)
(OUT/"action-bound-derivation.json").write_text(
    json.dumps(action_derivation,indent=2,sort_keys=True)+"\n"
)

for name,obj in [("certificate.json",cert),("action-bound.json",action),("relying-context.json",context)]:
    (OUT/name).write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")

# Call the actual canonical minimal reference implementation.
cli=sh([sys.executable,str(ROOT/"src"/"cli.py"),
        str(OUT/"certificate.json"),str(OUT/"action-bound.json"),
        str(OUT/"relying-context.json")],check=False)
if cli.returncode: die("canonical rely CLI failed")
rely_result=json.loads(cli.stdout)
(OUT/"rely-result.json").write_text(json.dumps(rely_result,indent=2,sort_keys=True)+"\n")
if rely_result.get("applicability")!="SUPPORTED":
    die("minimal reference did not support qualified action")

# Commit actual action only after the reference says SUPPORTED.
create=k(["create","-f","-","-o","json"],actor=ACTOR,obj=candidate,check=False)
action_ok=(create.returncode==0)
(RAW/"actual-create.stdout").write_bytes(create.stdout)
(RAW/"actual-create.stderr").write_bytes(create.stderr)
if not action_ok: die("actual supported action failed to commit")

# Wait broader workflow closure.
close=None
closure_dep=None
while time.time()<deadline:
    dep=get(["get","deployment","reliance-rollout","-n",NS,"-o","json"])
    if complete(dep):
        close=elapsed(t0)
        closure_dep=dep
        break
    time.sleep(POLL)
if close is None: die("rollout did not complete after supported action")
(RAW/"closure-deployment.json").write_text(
    json.dumps(closure_dep,indent=2,sort_keys=True)+"\n"
)
(OUT/"timing.json").write_text(json.dumps({
    "T_reliance_ms":reliance_state["elapsed_ms"],
    "T_close_ms":close,
    "lead_over_wait_ms":close-reliance_state["elapsed_ms"],
},indent=2,sort_keys=True)+"\n")

events=get(["get","events","-n",NS,"-o","json"])
pods=get(["get","pods","-n",NS,"-o","json"])
quota=get(["get","resourcequota","reliance-quota","-n",NS,"-o","json"])
for name,obj in [("events.json",events),("final-pods.json",pods),("final-quota.json",quota),
                 ("normalized-action.json",norm)]:
    (RAW/name).write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")

quota_failures=[e for e in events.get("items",[])
                if "exceeded quota" in (e.get("message") or "").lower()]
active=[p for p in pods["items"] if p.get("status",{}).get("phase") not in ("Succeeded","Failed")
        and not p["metadata"].get("deletionTimestamp")]

lead=close-reliance_state["elapsed_ms"]
decision=("PASS" if action_ok and len(active)==5 and not quota_failures and lead>=10000 else "REVIEW")

summary={
 "decision":decision,
 "T_reliance_ms":reliance_state["elapsed_ms"],"T_close_ms":close,"lead_over_wait_ms":lead,
 "rely_result":rely_result,
 "action_commit_succeeded":action_ok,
 "final_active_pods":len(active),
 "quota_failure_count":len(quota_failures),
 "actor_boundary_ok":boundary_ok,
 "mutating_webhook_count":mutating_count,
 "boundary_audit_result":audit,
 "trust_assumptions":[
   SCOPE_ASSUMPTION,
   FAILURE_ASSUMPTION,
   RECONCILER_ASSUMPTION
 ],
 "note":"Trust assumptions are explicit relying-profile conditions and remain distinct from evidence-backed exclusions."
}
(OUT/"summary.json").write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n")
(OUT/"trace.jsonl").write_text("".join(json.dumps(x,sort_keys=True)+"\n" for x in trace))

result=f"""# Reliance Before Closure Minimal End-to-End Commissioning

**{decision}**

- live boundary audit: {audit.get("result")} / {audit.get("reason")}
- boundary is trust-conditioned: {audit.get("trust_conditioned")}
- minimal reference result: {rely_result.get("applicability")} / {rely_result.get("reason")}
- authorization inferred: {rely_result.get("authorizationInferred")}
- reservation inferred: {rely_result.get("reservationInferred")}
- action commit succeeded: {action_ok}
- T_reliance: {reliance_state["elapsed_ms"]/1000:.3f}s
- T_close: {close/1000:.3f}s
- lead over broader workflow closure: {lead/1000:.3f}s
- final active Pods: {len(active)}
- quota failures: {len(quota_failures)}

This is the first single-run commissioning in which an explicit boundary inventory /
disposition audit, the resulting stability-margin normalization, server-normalized typed action
bound, relying context, actual provider-blind canonical Python `rely()` implementation, commit, and later workflow
closure are connected in one live namespace.

The inventory is explicitly TRUST_SCOPED. Its scope/failure/reconciler assumptions remain visible
and are not converted into discovered evidence.
"""
(OUT/"RESULT.md").write_text(result)

# Evidence integrity.
lines=[]
for p in sorted(OUT.rglob("*")):
    if p.is_file() and p.name!="SHA256SUMS.txt":
        lines.append(f"{sha(p)}  {p.relative_to(OUT).as_posix()}")
(OUT/"SHA256SUMS.txt").write_text("\n".join(lines)+"\n")

ev=Path.home()/f"reliance-minimal-e2e-evidence-{stamp}.zip"
with zipfile.ZipFile(ev,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for p in sorted(OUT.rglob("*")):
        if p.is_file():
            info=zipfile.ZipInfo(f"reliance-minimal-e2e-evidence-{stamp}/{p.relative_to(OUT).as_posix()}",
                                 (2026,8,20,12,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED; info.external_attr=0o644<<16
            z.writestr(info,p.read_bytes())

dest=Path("/mnt/c/Users/moon1/Downloads")/ev.name
if dest.parent.exists():
    dest.write_bytes(ev.read_bytes())
    assert sha(dest)==sha(ev)
else: dest=ev

print()
print("========================================")
print("Reliance Before Closure MINIMAL END-TO-END COMMISSIONING")
print("========================================")
print(result)
print("Evidence ZIP:",dest)
print("Evidence ZIP SHA-256:",sha(dest))
