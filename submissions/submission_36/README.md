# Submission 36

Submission 35 plus six exact day-6 public-state route counters learned from
live losses of submissions 34 and 35.

The counter key uses only public observation fields at step 144:

- the ordered first two shops;
- rival money;
- shared wheat inventory;
- rival public tile composition.

Broad overrides for `FARMERS_MARKET + BAKERY` and
`YARN_STORE + FARMERS_MARKET` were rejected. On 52 independently discovered
closed-loop cells they reduced mean margin from `+$490` to `-$6,130` and from
`+$279` to `-$1,993`, respectively. The shipped rules therefore activate only
on the complete observed adversary signature.

Replay results for the six targeted current signatures:

| Episode | Sub 35 | Sub 36 |
|---:|---:|---:|
| 111017229 | -6,409 | +5,027 |
| 111042690 | -2,061 | +2,937 |
| 111121641 | -5,261 | +20,453 |
| 111276317 | -1,998 | +3,040 |
| 111281928 | -4,375 | +8,905 |
| 111288663 | -7,005 | +2,769 |

An older replay of the `shyjin` opponent (episode 111080035) has the same
step-2 opening fingerprint but a different step-144 signature. It remains on
the baseline route and retains its original `-$113` result. A 20-game paired
regression against submission 31 produced no score differences outside the
counter signatures.

These replay gains are opponent-specific and open-loop. They are evidence for
the narrow signature gates, not evidence that the alternate routes are broadly
better.
