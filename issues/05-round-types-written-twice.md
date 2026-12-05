# Draft issue (not opened, documentation): round types are first written as "unsuccessful" and rewritten on success

**Network:** Bradbury, 5 Dec 2026 · **Severity guess:** documentation.

At appeal start `RoundTypeAssigned` gives the appeal round the unsuccessful code (9 validator, 11 leader, 13 leader-timeout). When the appeal succeeds the chain rewrites it to 8, 10 or 12 and rewrites the appealed round to 2 (SKIP); after a successful leader-timeout appeal the induced round is 7 (LEADER_TIMEOUT_150_PREVIOUS_NORMAL_ROUND). Every code we saw (1, 2, 5, 6, 7, 8, 9, 10, 11, 12, 13) matches the simulator's labels on the final assignment. Indexers that take the first assignment will mislabel successful appeals. Examples: A1 (0x63756e9f…) round 1: 11 at block 832139 (log 5, EVM tx 0xc5f75e6c…, the appeal transaction), 10 at block 832196 (log 16, EVM tx 0xc4019a97…); A2 (0xc97ef274…) round 1: 9 then 8.
