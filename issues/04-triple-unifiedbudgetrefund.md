# Draft issue (not opened): UnifiedBudgetRefund emitted three times with identical values on validator-appeal paths

**Network:** Bradbury, 5 Dec 2026 · **Severity guess:** low (indexers that sum the event triple-count refunds).

On every successful validator appeal (txIds 0xc97ef274…5edff, 0x264423f9…a773, 0x4200a716…1de) `UnifiedBudgetRefund` appears three times with identical arguments (totalUnifiedRefund 2995043250000000, …), e.g. A2 in EVM txs 0x1fc509b4… (832637, log 56), 0xcd186e1a… (832639, log 0) and 0xee848eb6… (832642, log 0). Mutu-s reported it twice on an unsuccessful leader appeal (F7, 3 Dec). The simulator does not model refunds; this concerns the contracts' events.
