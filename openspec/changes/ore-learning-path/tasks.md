# Tasks — ore-learning-path

## 0. Design
- [ ] 0.1 Mockup of the Path tab (10 rows, banner on home, mixed variant, empty "all done" state) agreed with the operator; implement it 1-1.

## 1. Schedule
- [x] 1.1 `ore/path.py`: canonical step order per dialect/all (weaving, §4 of design), done-ness per step from the cell map; pure and unit-tested.
- [x] 1.2 Tests per spec scenario, incl. "complete step 1 → steps 2–10 unchanged" and "out of order removes only that step".
- [x] 1.3 `GET /api/v1/path?dialect=`.

## 2. Lessons
- [ ] 2.1 Round start restricted to the pairs below a level (single dialect and mixed). *(Server done: `GET /api/v1/mixed-round?...&level=&dialect=`; the client start waits for the mockup.)*
- [ ] 2.2 Step rows show `n / N pairs`; a finished round re-fetches the list.

## 3. UI
- [ ] 3.1 Path tab and navigation entry; Start on every row.
- [ ] 3.2 Home Next-up banner from the first row.

## 4. Verification
- [ ] 4.1 Each criterion in `acceptance.md`, in a browser.
