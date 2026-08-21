#!/usr/bin/env python3
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from rely import rely

IDENTITY={
 "claimIdentity":"reliance-before-closure:test:claim",
 "semanticProfile":"THRESHOLD_SLACK_V0",
 "unit":"U",
 "boundaryIdentity":"reliance-before-closure:test:boundary",
 "trustProfileIdentity":"reliance-before-closure:test:trust",
}
CTX=dict(IDENTITY)

def cert(verdict="SATISFIED",margin="1"):
    return {**IDENTITY,"snapshotVerdict":verdict,"boundaryStatus":"PROVEN",
            "stability":"STABLE","stabilityMargin":margin}

def action(value="1"):
    return {**IDENTITY,"qualification":"PROVEN",
            "scope":"POST_ACTION_ADMISSIBLE_FUTURES",
            "adverseConsumption":{"kind":"FINITE","value":value}}

checks=[]

def ck(name, cond):
    assert cond, name
    checks.append(name)

ck("SAT equality",rely(cert(),action(),CTX)["applicability"]=="SUPPORTED")
ck("SAT over",rely(cert(),action("2"),CTX)["applicability"]=="REQUALIFY")
ck("VIOLATED below",rely(cert("VIOLATED","5"),action("4"),CTX)["applicability"]=="SUPPORTED")
ck("VIOLATED tie",rely(cert("VIOLATED","5"),action("5"),CTX)["applicability"]=="REQUALIFY")
ck("VIOLATED zero",rely(cert("VIOLATED","0"),action("0"),CTX)["reason"]=="INVALID_STABLE_VIOLATION_MARGIN")

c=cert(); c["boundaryStatus"]="UNPROVEN"
ck("unproven",rely(c,action(),CTX)["reason"]=="CERTIFICATE_NOT_RELIANCE_GRADE")

a=action(); a["qualification"]="UNKNOWN"; a["adverseConsumption"]={"kind":"UNKNOWN"}
ck("unknown action",rely(cert(),a,CTX)["reason"]=="ACTION_BOUND_UNQUALIFIED")

ck("trust mismatch",rely(cert(),action(),{**CTX,"trustProfileIdentity":"other"})["applicability"]=="NOT_APPLICABLE")
ck("boundary mismatch",rely(cert(),{**action(),"boundaryIdentity":"other"},CTX)["applicability"]=="NOT_APPLICABLE")
ck("unit mismatch",rely(cert(),{**action(),"unit":"OTHER"},CTX)["applicability"]=="NOT_APPLICABLE")
ck("noncanonical",rely(cert("SATISFIED","01"),action(),CTX)["reason"]=="MALFORMED_SCALAR")

r=rely(cert(),action(),CTX)
ck("no auth",r["authorizationInferred"] is False)
ck("no reservation",r["reservationInferred"] is False)

print(f"Reliance Before Closure Python minimal reference tests: PASS — {len(checks)}/{len(checks)}")
for x in checks:
    print("PASS",x)
