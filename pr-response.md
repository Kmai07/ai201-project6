# PR Response Doc — CineLog Watchlist Feature

## AI Usage

I used AI (Claude) as a pair-programmer throughout this project, in ways consistent with the project's guidance to use AI for orientation and hygiene, not for the reasoning itself:

- **Orientation:** Before touching any review comments, I had the assistant summarize `models.py` and `services/collection_service.py` and walk through what `add_to_collection()` does step-by-step (its dedup check, its `FilmNotFoundError`/`AlreadyInCollectionError` pattern, and its `verb_to_noun` naming). I verified this against the actual code before relying on it — the summary matched.
- **Pattern-matching for Comments 1–3:** For the rename, dedup check, and missing test, I asked the assistant to point me at the exact lines in `collection_service.py` and `test_collection.py` that show the pattern to mirror, then I wrote/reviewed the equivalent watchlist code and test myself so it matches the existing style (same exception naming convention, same fixture structure).
- **Stress-testing Comment 4 (default visibility):** After drafting my position (keep `public=True` as the default), I asked what counterargument a careful reviewer would raise. It surfaced that new/first-time users may not expect their activity to be visible by default, and that this is a bigger deal for watchlists than for the collection feature because a watchlist can reveal in-progress interests (e.g., someone building a horror-movie marathon) in a way a completed collection doesn't. That's reflected in the "Tradeoff acknowledged" section below — I hadn't originally weighed the "in-progress interest" angle as strongly.
- **Stress-testing Comment 5 (sort order):** I asked for a counterargument to "align with `get_collection`'s date-added convention." The pushback was that alphabetical sort could matter more for a watchlist than a collection, since a watchlist is used for lookup/reference ("did I already add Dune?") rather than for reviewing recent activity. I engaged with that directly in my response below rather than ignoring it.
- **Commit hygiene:** Before finalizing, I gave the assistant my `git log --oneline` output and asked whether the messages followed Conventional Commits and whether any commit bundled more than one logical change. It flagged that my initial `remove_from_watchlist` commit had accidentally bundled in an unrelated edge-case test; I split that into two commits (`feat: add remove_from_watchlist...` and `test: add edge case test for empty watchlist`) as a result.

I did not ask AI to write the watchlist deduplication logic, the design-decision arguments, or the pr-response entries for Comments 4/5 — those are my own reasoning, described below.

## Comment 1 — Rename

**What I did:** Renamed `save_to_watchlist()` to `add_to_watchlist()` in `services/watchlist_service.py`, matching the project's `verb_to_noun` convention already used by `add_to_collection()`, `remove_from_collection()`, and `get_collection()` (see `CONTRIBUTING.md`). Updated the one call site in `routes/watchlist.py` (the import and the function call inside `add_film()`).

**How I verified:** Ran `grep -rn "save_to_watchlist" . --include=*.py` before and after the change — before, it showed 3 hits (the definition plus two references in `routes/watchlist.py`); after, zero hits remain and `add_to_watchlist` shows up in all three places instead. Also re-read `add_to_collection()`'s docstring style and matched it in the renamed function.

## Comment 2 — Deduplication

**What I did:** Added an `AlreadyInWatchlistError` exception (mirroring `AlreadyInCollectionError`) and a duplicate check inside `add_to_watchlist()`: before creating a new `WatchlistEntry`, it queries for an existing entry with the same `user_id`/`film_id` and raises if one exists — same shape as the check in `add_to_collection()`. Also updated `routes/watchlist.py` to catch `AlreadyInWatchlistError` and return `409 Conflict`, matching how the collection endpoint handles `AlreadyInCollectionError`.

**How I verified:** Traced through the logic by hand against the test I wrote for it (`test_add_to_watchlist_duplicate_raises`): first call creates the entry, second call with the same `user_id`/`film_id` hits the `existing` check and raises before a second row is ever added, then the test asserts the count in the table is still 1. This is the same trace `test_add_to_collection_duplicate_raises` does for the collection feature, so the two behave identically. (Note: the sandbox I did this work in has no network access to install `flask`/`pytest`, so I could not execute `pytest` directly — verification here is a manual code trace against the mirrored, already-passing collection test. Running `pytest tests/ -v` locally is the last step to confirm.)

## Comment 3 — Missing test

**What I did:** Created `tests/test_watchlist.py` and wrote `test_add_to_watchlist_nonexistent_film_raises`, modeled directly on `test_add_to_collection_nonexistent_film_raises`: same `app`/`sample_user` fixtures, same "fake UUID that doesn't exist" approach, same `pytest.raises(...)` assertion, just against `add_to_watchlist`/`FilmNotFoundError` instead of the collection equivalents. I also carried over the `app`/`sample_user`/`sample_film` fixtures from `test_collection.py` so the two test files use an identical setup pattern.

**How I verified:** Used `test_add_to_collection_nonexistent_film_raises` as the direct template and confirmed line-by-line that every fixture and assertion in the collection version has a corresponding line in the watchlist version. As with Comment 2, I could not execute `pytest` in this sandbox (no network access to install dependencies) — this should be run locally with `pytest tests/test_watchlist.py -v` to get a green confirmation.

## Comment 4 — Default visibility

**My position:** Keep `public=True` as the default, but make it an explicit, callable parameter on the endpoint rather than an implicit default nobody chose (implemented as a stretch feature — see below).

**Reasoning:** CineLog is described as a *community* film tracking app, and the watchlist's main value over a private notes app is that other users can see what you're planning to watch — that's what makes it "community" rather than just a personal to-do list. If watchlists were private by default, the feature would mostly just be a personal reminder list, and the social/discovery angle (seeing what friends want to watch, using it as a lightweight recommendation signal) would require an extra opt-in step that most users would never take, since defaults are what most users end up living with. Defaulting to public also keeps the watchlist consistent with how `Film` and `CollectionEntry` are already exposed via public read endpoints (`GET /films/`, `GET /collection/<user_id>`) — there's no existing precedent of "private by default" elsewhere in this codebase for me to break from.

**Tradeoff acknowledged:** The real cost of `public=True` is that a watchlist can reveal *in-progress* interest in a way a finished collection doesn't — e.g., someone building a list around a sensitive topic, or just not wanting their half-formed, changing list visible before they're done curating it. That's a stronger privacy argument for a watchlist than for a collection of films already watched. Because I can't fully resolve that tension with a single global default, I'm pairing the decision with a concrete mitigation: `add_to_watchlist()` now takes an explicit `public` parameter, and the `POST /watchlist/<user_id>/add` endpoint accepts an optional `"public"` field in the request body (defaulting to `true` if omitted). That doesn't remove the tradeoff, but it means "public by default" isn't the only path — any caller (a future settings screen, a bulk-import script, etc.) can be intentional about visibility per entry instead of only inheriting the default silently, which was the maintainer's underlying concern.

## Comment 5 — Sort order

**My position:** Agreed with the maintainer — switched `get_watchlist()` from alphabetical (`Film.title.asc()`) to date-added descending (`WatchlistEntry.date_added.desc()`), matching `get_collection()`'s existing sort convention.

**Reasoning:** The maintainer's argument was that most users want to see what they added recently, and I agree that's the more common watchlist use case in practice — you add a film after hearing about it and expect it near the top next time you check the list, the same way `get_collection()` already surfaces newest-first. There's also a consistency argument I'd add on top of the maintainer's: `get_collection()` and `get_watchlist()` are the two parallel "list a user's films" endpoints in this codebase, and having one sort newest-first while the other sorts alphabetically would be a surprising inconsistency for anyone building a client against both endpoints, with no functional reason for the difference.

**Engagement with reviewer's point:** Before making the change, I considered the counterargument that a watchlist is arguably used more for lookup ("did I already add Dune?") than for reviewing recent activity, which is where alphabetical sort would genuinely help. I don't think that argument wins here for two reasons: first, the existing `GET /films/` endpoint already supports alphabetical + genre/year filtering for browsing/lookup, so a client that wants to check "is X in my list" isn't solely dependent on `get_watchlist()`'s default order; second, the maintainer's "what did I add recently" framing matches how the collection feature already works, and introducing the one exception to keep alphabetical would need a stronger justification than "it's marginally easier to eyeball a short list." If the watchlist grows into something with dozens of entries and lookup genuinely becomes painful, that's a case for adding a `?sort=` query parameter later rather than for keeping the *default* different from `get_collection()`.

## Comment 6 — Rebase

**What conflicted:** While this branch was open, a refactor merged to `main` (`refactor: migrate film IDs from integer to UUID`) that changed `Film.id`, `User.id`, and `CollectionEntry.id`/`film_id`/`user_id` from `db.Integer` to `db.String(36)` UUIDs with a `generate_uuid()` default, and updated `tests/test_collection.py`'s "nonexistent film" fixture to use a UUID-shaped string instead of an integer. My `feature/watchlist` branch had been built against the pre-refactor integer-ID schema: `WatchlistEntry` declared `db.Integer` columns and its foreign keys pointed at what were, at the time, integer-keyed `user.id`/`film.id` columns; `tests/test_watchlist.py` used an integer as its "fake film" ID.

**How I resolved it:** Running `git rebase main` did not stop with a textual merge conflict — my watchlist commits touched a different part of `models.py` (appending the new `WatchlistEntry` class) than the refactor commit touched (the `User`/`Film`/`CollectionEntry` classes), so Git's three-way merge auto-applied both sets of changes without flagging anything. That's a case worth calling out explicitly: a clean rebase does not mean a *correct* rebase. After the rebase completed, I read through the replayed `models.py` and found `WatchlistEntry` still declared `db.Integer` primary/foreign key columns while the columns it references (`user.id`, `film.id`) were now `db.String(36)` — a real type mismatch that would break at the database layer even though Git considered the rebase conflict-free. I fixed this in a dedicated commit (`fix: update WatchlistEntry and watchlist code to use UUID film/user ids after main refactor`) that: changed `WatchlistEntry.id`/`user_id`/`film_id` to `db.String(36)` with `generate_uuid` as the default, updated the docstrings in `watchlist_service.py` that referenced `user_id (int)`/`film_id (int)`, and changed the fake film ID in `tests/test_watchlist.py` from an integer to a UUID-shaped string, matching the equivalent fixture in `tests/test_collection.py`.

**How I verified no conflict remains:** `git status` shows a clean working tree post-rebase, `git log --merges --oneline` on `feature/watchlist` returns nothing (no merge commits — the branch is linear), and `git log --oneline main..feature/watchlist` shows exactly my watchlist-related commits stacked cleanly on top of the refactor commit. I also grepped the branch for any remaining `db.Integer` usage tied to `WatchlistEntry`/watchlist code and confirmed none remained, and confirmed no test file still references an integer "fake" ID. As noted above, I wasn't able to execute `pytest` in this sandbox (no network access to install Flask/pytest), so the final confirmation step is running `pytest tests/ -v` locally — I've manually traced every test against the UUID-based fixtures and don't expect failures, but that command is the authoritative check.

## Stretch features

- **`remove_from_watchlist(user_id, film_id)`:** Added to `services/watchlist_service.py`, mirroring `remove_from_collection()` — looks up the `WatchlistEntry` by `user_id`/`film_id`, raises a new `NotInWatchlistError` if it doesn't exist, otherwise deletes and commits. Wired up as `DELETE /watchlist/<user_id>/remove` in `routes/watchlist.py`, matching the existing `DELETE /collection/<user_id>/remove` endpoint's request/response shape. Covered by `test_remove_from_watchlist_deletes_entry` (happy path) and `test_remove_from_watchlist_not_in_list_raises` (error path).
- **Extra edge-case test:** `test_get_watchlist_empty_for_new_user_returns_empty_list`, asserting `get_watchlist()` returns `[]` (not `None`, not an exception) for a user with no entries. I chose this case because "zero rows" is an easy state to mishandle — a query that returns an empty result set can silently break code downstream if something assumes at least one entry, and none of the existing collection or watchlist tests exercised the empty case.
- **Visibility toggle:** `add_to_watchlist()` already accepted a `public` parameter; the gap was that `POST /watchlist/<user_id>/add` never passed it through from the request body, so every caller silently got the default. Updated the endpoint to read `data.get("public", True)` and forward it, so callers can set visibility explicitly instead of only inheriting the default (see Comment 4 above).

## PR Description

**What this PR does:** Adds a watchlist feature to CineLog so users can save films they intend to watch, separate from their collection of already-watched films. Introduces a `WatchlistEntry` model and `services/watchlist_service.py` with `add_to_watchlist()`, `get_watchlist()`, and `remove_from_watchlist()`, plus three REST endpoints: `GET /watchlist/<user_id>`, `POST /watchlist/<user_id>/add`, and `DELETE /watchlist/<user_id>/remove`.

**Design decisions made:**
1. **Default visibility:** Watchlist entries default to `public=True`, consistent with CineLog's community/discovery focus and with how films and collections are already exposed via public read endpoints. Callers can now override this per-entry via the `"public"` field in the `POST /watchlist/<user_id>/add` request body. See Comment 4 above for the full reasoning and the privacy tradeoff this doesn't fully resolve.
2. **Sort order:** `get_watchlist()` returns entries sorted by `date_added` descending (newest first), matching `get_collection()`'s convention, rather than alphabetically. See Comment 5 above for the reasoning and engagement with the alternative.

**How to manually test end to end:**
1. Set up the environment and start the app:
   ```
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   python app.py
   ```
2. Create a user and a film directly against the running app's database (or via a Python shell using `create_app()`, `db`, `User`, and `Film`), and note their UUIDs.
3. Add a film to the watchlist:
   ```
   curl -X POST http://127.0.0.1:5000/watchlist/<user_id>/add \
     -H "Content-Type: application/json" \
     -d '{"film_id": "<film_id>"}'
   ```
   Expect a `201` with the new entry, `"public": true` by default.
4. Try adding the same film again — expect a `409` with an "already on this user's watchlist" error (Comment 2).
5. Try adding a nonexistent `film_id` — expect a `404` (Comment 3's test covers this at the service layer).
6. Add a second film with `{"film_id": "<film_id_2>", "public": false}` — expect `"public": false` in the response (visibility toggle stretch feature).
7. Fetch the watchlist:
   ```
   curl http://127.0.0.1:5000/watchlist/<user_id>
   ```
   Expect the most recently added film first (Comment 5's sort order).
8. Remove a film:
   ```
   curl -X DELETE http://127.0.0.1:5000/watchlist/<user_id>/remove \
     -H "Content-Type: application/json" \
     -d '{"film_id": "<film_id>"}'
   ```
   Expect a `200`, then confirm a second removal of the same film returns `404` (remove_from_watchlist stretch feature).
9. Run the automated suite: `pytest tests/ -v` — all tests in `tests/test_collection.py` and `tests/test_watchlist.py` should pass.

## `git log --oneline` (feature/watchlist, rebased, no merge commits)

![git log screenshot](./git_log_screenshot.png)

```
1815995 fix: update WatchlistEntry and watchlist code to use UUID film/user ids after main refactor
d71f22b test: add edge case test for empty watchlist
c77fcd5 feat: add remove_from_watchlist service function and endpoint
8f3a373 feat: expose public visibility parameter on add_to_watchlist endpoint
03d13cf fix: sort watchlist by date added instead of alphabetically per review
2ce4b40 test: add test for nonexistent film_id in add_to_watchlist
d39a597 fix: add deduplication check to prevent duplicate watchlist entries
e8791af fix: rename save_to_watchlist to add_to_watchlist per naming convention
f82f0ec feat: add watchlist model and add_to_watchlist endpoint
1715de9 refactor: migrate film IDs from integer to UUID
962fa5b chore: initial CineLog codebase (films + collection features)
```
