#!/usr/bin/env python3
# Independent arithmetic / identity oracle for THRESHOLD_SLACK_V0.

sat=vio=0
for margin in range(0,101):
    for action in range(0,101):
        # SAT: robust extreme U = B-margin; after adverse action U' = U+action.
        B=1000
        U=B-margin
        direct=(U+action<=B)
        consumer=(action<=margin)
        assert direct==consumer
        sat+=1

for margin in range(1,101):
    for action in range(0,101):
        # VIOLATED: robust lower L = B+margin; adverse action moves toward threshold.
        B=1000
        L=B+margin
        direct=(L-action>B)
        consumer=(action<margin)
        assert direct==consumer
        vio+=1

# Identity/trust exact-match combinatorics.
values=("A","B")
checks=0
for c in values:
  for a in values:
    for r in values:
      match=(c==a==r)
      assert match == (c==a and c==r)
      checks+=1

print("Reliance Before Closure minimal reference independent oracle: PASS")
print(f"stable_satisfied_checks={sat}")
print(f"stable_violated_checks={vio}")
print(f"three_party_identity_checks={checks}")
print("rule=SUPPORTED_is_not_authorization_or_reservation")
