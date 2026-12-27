# Scientific correction: discontinuous weekly windows

Prior rc-v1-proposed incorrectly bridged absent weekly windows when
forming event runs and alert episodes. Two eligible low windows with
indices 1 and 3 could be treated as two consecutive weeks. The issue
was reproduced directly on 42caeb8, without IEEE-CIS access.

rc-v2-proposed resets degradation and episode continuity at gaps,
retains reset on ineligible windows, and rejects duplicate or
unordered indices. Five fixture regressions cover these cases.
This is a protocol version change, not an empirical result. Historical
real-validation artifacts are retained unchanged. The previous guarded
aggregate must not be relabelled as rc-v2: rerun the frozen authorized
validation split using the new code before any scientific claim or
model freeze. Academic Week 11 remains sealed. Independent review and
actual guide protocol approval remain pending. No new approval claimed.
