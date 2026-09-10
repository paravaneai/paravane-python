# Releasing `paravane` to PyPI

Publishing uses PyPI Trusted Publishing. No PyPI password or long-lived API token belongs in
this repository or in GitHub Actions secrets.

## One-time PyPI setup

In **PyPI → Account → Publishing**, add a pending GitHub publisher with these exact values:

| Field | Value |
| --- | --- |
| PyPI project name | `paravane` |
| Owner | `paravaneai` |
| Repository | `paravane-python` |
| Workflow | `publish.yml` |
| Environment | Leave blank |

The pending publisher does not reserve the project name. It becomes the project's trusted
publisher after the first successful upload.

## Prepare a release

1. Install the development and release tools:

   ```bash
   python -m pip install -e ".[dev]"
   ```

2. Update `pyproject.toml` and `src/paravane/_version.py` together with Bump My Version:

   ```bash
   bump-my-version bump patch
   ```

   Use `minor` or `major` instead of `patch` when appropriate. This command updates the files
   only; it does not create a commit or Git tag.

3. Add the release notes to `CHANGELOG.md`.
4. Rehearse the release while the version and release-note edits are still uncommitted:

   ```bash
   python scripts/prepare_release.py --allow-dirty
   ```

   If an offline or proxied development environment cannot create an isolated build
   environment, use `python scripts/prepare_release.py --no-isolation`. CI always uses the
   default isolated build.

5. Commit the release changes, then run `python scripts/prepare_release.py` again to validate
   the clean release commit.
6. Push and merge the release changes into `main`.
7. Create and publish a GitHub Release whose tag exactly matches the version, prefixed with `v`
   (for example, `v1.0.2`).

Publishing the GitHub Release runs `.github/workflows/publish.yml`. The workflow repeats the
tests and artifact checks, then uploads the wheel and source distribution to PyPI using a
short-lived identity credential. PyPI renders the project page from `pyproject.toml` and
`README.md`.
