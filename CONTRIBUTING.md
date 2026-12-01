# Contributing to EPSM Data

Thank you for helping improve the catalogue. You do not need to write code to help:
reporting a wrong value with a source is just as useful.

## Report a problem

Open an issue and choose a template:

- **Wrong or missing value**: an archetype value that does not match a source, or a
  building type or era that needs a value. Please give the archetype (type, era, state),
  the element, the current value, the value you suggest, and the source (with page or
  table).
- **Bug in the library**: code that fails or gives a wrong result. Please give the
  version, a short example and the error.

## Propose a change

1. Fork the repository and branch from `dev`. `main` holds releases only.
2. Install the development tools and run the checks:

   ```sh
   python -m pip install -e '.[dev]'
   python -m pytest -q
   python -m ruff check src tests examples tools
   epsm-catalogue --sanity --check
   ```

3. Open a pull request into `dev` and fill in the checklist.

## Rules for catalogue values

- Every new or changed value needs a source locator: a publication with page or table,
  a product declaration, or a note in `evidence/` that explains the choice. See
  [evidence/README.md](evidence/README.md).
- Do not fit fabric values (U-values, layers, glazing) to measured energy use. The rules
  for when measured data may change a value are in
  [docs/validation.md](docs/validation.md#changing-the-catalogue).
- Keep units, layer order, fractions and IDs. Reuse an ID only for an identical
  composition, and check every construction that shares a changed definition.
- After a deliberate physical change, refresh the snapshot
  `tests/fixtures/lod2-physics.json` with `python tests/test_catalogue_physics.py` and
  review both diffs together.
- If you edit a file in `src/epsm_data/datasets/sources/`, update its `sha256` in
  `datasets/sources/manifest.json`; the tests check it.
- Write docs and notes in plain British English. Describe what a value is and where it
  comes from; keep study results and dates out of data files.

More detail on writing constructions is in [docs/authoring.md](docs/authoring.md).

## Releases

Maintainers merge `dev` into `main` for a release, update
[RELEASE_NOTES.md](RELEASE_NOTES.md), the version in `src/epsm_data/_version.py` and the
version and date in [CITATION.cff](CITATION.cff), and run the manual
[release verification](.github/workflows/tests.yml) workflow.
