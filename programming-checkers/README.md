# Study checkers

The six active Python checkers and their runtime helpers build on [checker release 9f0b4c2](https://github.com/HarryLuUMN/crowdsourcing-task-checker-units/tree/9f0b4c28c2dc814d60d6fef26944262af54cbf87). They run from this checkout without a second repository or a network fetch.

- [tasks.json](tasks.json) supplies task order, IDs, difficulty and titles. [descriptions.json](descriptions.json) contains the participant instructions and the two Idyll articles from the task book.
- [registry.json](registry.json) maps these IDs to the modules used by both Run and Submit. [criteria.json](criteria.json) lists the 255 checks across six complete solutions. Incomplete programs can skip checks that depend on missing parts. The trace retains every evaluated result. Participants see only the overall result after Submit.
- The server compiles once and passes the result, exact source and platform root to [integration.py](integration.py). The original source is needed for Vega-Lite data provenance and indexed Penrose statements.
- [legacy](legacy/) keeps retired rules for offline compatibility tests. Its IDs are excluded from study routes and progress.

Run `.venv/bin/python -m unittest tests.test_checker_contracts tests.test_sequential_api` from the project root. These tests use [six reference programs](../tests/fixtures/current) and deliberately incorrect submissions. Run `.venv/bin/python -m unittest discover -s tests` for individual passing and failing cases and integration tests. The original release includes [tests for the earlier criteria](https://github.com/HarryLuUMN/crowdsourcing-task-checker-units/tree/9f0b4c28c2dc814d60d6fef26944262af54cbf87/tests).
