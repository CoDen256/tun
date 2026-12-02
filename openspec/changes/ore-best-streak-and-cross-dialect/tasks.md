# Tasks — ore-best-streak-and-cross-dialect

## 1. Best streak (server)
- [x] 1.1 `mastery.py`: `streak()` = longest run capped at 3; `is_done` = best ≥ 3; `pair_x` = mean of best/3; keep the 100-only-when-all-done clamp. Update docstrings and the existing tests that encode "a miss resets".
- [x] 1.2 Tests for every scenario in the ore-progress delta, including reset/undo.

## 2. Best streak (UI)
- [x] 2.1 `ui/app.js`: the same cell value and pair fraction; pair cells show the streak that never drops; Done list and ✓ use best ≥ 3.
- [x] 2.2 Check server and UI percentages agree to the unit (the existing parity check).

## 3. Cross-dialect trials
- [x] 3.1 Read how mixed Match currently picks A/B/X takes (`takeFor`, `mixedCells`, `mastery.mixed_round`).
- [x] 3.2 Alembic migration: nullable `ref_dialect`; accept and store it in `POST /answers`.
- [x] 3.3 Mixed Match rounds: ~⅓ of items cross (target dialect ≠ reference dialect, both words recorded in both); credit still by `played_dialect`.
- [x] 3.4 Tests: cross trial credits only the target dialect; no full product generated.

## 4. Phone fix
- [x] 4.1 `.sum-hero` `minmax(0, 1fr)`, shrinkable `.sum-bar` boxes, numbers hidden above 20 items.

## 5. Verification
- [x] 5.1 Each criterion in `acceptance.md`, in a browser, incl. a 390 px viewport.
