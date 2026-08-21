import assert from "node:assert/strict";
import test from "node:test";
import { rely } from "../dist/rely.js";

const identity = {
  claimIdentity: "reliance-before-closure:test:claim",
  semanticProfile: "THRESHOLD_SLACK_V0",
  unit: "U",
  boundaryIdentity: "reliance-before-closure:test:boundary",
  trustProfileIdentity: "reliance-before-closure:test:trust",
};
const context = { ...identity };

function cert(verdict="SATISFIED", margin="1") {
  return { ...identity, snapshotVerdict: verdict, boundaryStatus:"PROVEN",
    stability:"STABLE", stabilityMargin:margin };
}
function action(value="1") {
  return { ...identity, qualification:"PROVEN",
    scope:"POST_ACTION_ADMISSIBLE_FUTURES",
    adverseConsumption:{kind:"FINITE",value} };
}

test("SAT equality supported",()=>assert.equal(rely(cert(),action(),context).applicability,"SUPPORTED"));
test("SAT over margin requalifies",()=>assert.equal(rely(cert(),action("2"),context).applicability,"REQUALIFY"));
test("VIOLATED below margin supported",()=>assert.equal(rely(cert("VIOLATED","5"),action("4"),context).applicability,"SUPPORTED"));
test("VIOLATED equality requalifies",()=>assert.equal(rely(cert("VIOLATED","5"),action("5"),context).applicability,"REQUALIFY"));
test("VIOLATED zero margin invalid",()=>assert.equal(rely(cert("VIOLATED","0"),action("0"),context).reason,"INVALID_STABLE_VIOLATION_MARGIN"));
test("unproven certificate",()=>{const c=cert(); c.boundaryStatus="UNPROVEN"; assert.equal(rely(c,action(),context).reason,"CERTIFICATE_NOT_RELIANCE_GRADE")});
test("unknown action",()=>{const a=action(); a.qualification="UNKNOWN"; a.adverseConsumption={kind:"UNKNOWN"}; assert.equal(rely(cert(),a,context).reason,"ACTION_BOUND_UNQUALIFIED")});
test("trust mismatch",()=>assert.equal(rely(cert(),action(),{...context,trustProfileIdentity:"other"}).applicability,"NOT_APPLICABLE"));
test("boundary mismatch",()=>assert.equal(rely(cert(),{...action(),boundaryIdentity:"other"},context).applicability,"NOT_APPLICABLE"));
test("unit mismatch",()=>assert.equal(rely(cert(),{...action(),unit:"OTHER"},context).applicability,"NOT_APPLICABLE"));
test("noncanonical scalar",()=>assert.equal(rely(cert("SATISFIED","01"),action(),context).reason,"MALFORMED_SCALAR"));
test("no authorization/reservation inference",()=>{const r=rely(cert(),action(),context);assert.equal(r.authorizationInferred,false);assert.equal(r.reservationInferred,false)});
