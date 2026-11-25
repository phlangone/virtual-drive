# Release process

## Policy

VirtualDrive uses versioned, immutable release tags. The package version is the single source in pyproject.toml (PEP 440); the release tag uses a SemVer-compatible spelling, e.g. 0.1.0b1 → v0.1.0-beta.1. The GUI and FC43 identity read the installed package version. Never reuse or move a published tag.

Initial target: Windows x64 portable beta. Extract the complete ZIP and run VirtualDrive.exe. No installer, separate Python or automatic network configuration. The directory-based PyInstaller build retains DLLs, Qt plugins and notices. Settings stay in the user profile, not the portable folder.

## CI/CD

- On push or PR, Tests runs the Windows/Linux suite.
- On PR to main, Windows package and release builds a ZIP and tests the extracted EXE with an offscreen Qt session. The PR also has its independent Tests check. The package artifact is downloadable for 14 days.
- On manual workflow dispatch, run tests and package, without publishing a release.
- On a version tag push, run the complete Windows/Linux tests, verify that the tagged commit is contained in main, check version/tag consistency, build and smoke-test the extracted Windows ZIP, generate SHA-256, then create a draft GitHub Release.
- Only the release job has contents: write. Tag publication does not happen on PRs.
- The maintainer reviews the draft, performs manual acceptance and publishes it. This intentional approval gate avoids distributing unreviewed binaries. If the workflow fails, investigate the Actions log; do not publish a broken draft.

## First beta

After the pipeline PR passes CI and is merged, update main locally and check its Actions status:

```bash
git switch main
git pull --ff-only
git tag -a v0.1.0-beta.1 -m "VirtualDrive 0.1.0 beta 1"
git push origin v0.1.0-beta.1
```

Use a new commit/version and new tag for any fix to a published version. Do not move existing tags. A rerun after an existing draft release was created can fail at the release creation step; inspect that draft rather than silently replacing its assets.

## Feedback and next releases

1. Collect reproducible bugs and improvement requests in GitHub Issues using the templates.
2. Triage, reproduce, prioritize, assign a milestone/version, and link relevant issues in the implementation PR.
3. Implement in feature branches. Include regression tests, update CHANGELOG.md, and bump pyproject.toml before tagging the next release.
4. Review and merge approved PRs. Push the next tag, review the generated draft and publish.

Suggested version increments: beta.2 for the next preview, 0.1.0 for its first stable release once accepted, patch for compatible bug fixes, minor for compatible features, major for incompatible changes once stable. GitHub generated release notes complement the curated changelog.

## Manual release acceptance

- [ ] Download/extract the actual ZIP on a clean Windows x64 machine without Python.
- [ ] Start the app and inspect workspace at 1366×768, both languages/themes.
- [ ] Check local operation, I/O, faults, all presets, and TCP via localhost.
- [ ] Check physical RTU/TCP as hardware becomes available; disclose outstanding validation.
- [ ] Verify SHA-256, included licenses and third-party corresponding-source obligations (especially Qt LGPL).
- [ ] Confirm distribution visibility. Private repository releases are accessible only to authorized users; public access is a separate maintainer decision.
- [ ] Review release notes and limitations. No code-signing certificate yet; Windows reputation warnings are possible.

To verify SHA-256 in PowerShell: `Get-FileHash .\VirtualDrive-v0.1.0-beta.1-windows-x64.zip -Algorithm SHA256`. Compare with the supplied .sha256 file.

## Local build

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,gui,build]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe packaging/build_windows.py
```

The script runs only on Windows x64 and writes release-assets/. The frozen smoke test exercises a real GUI session, local run/stop, TCP listener lifecycle and worker shutdown, using isolated settings and no physical equipment. It does not replace manual clean-machine testing or hardware verification.

[README](../README.md) · [Development guide](development.md)
