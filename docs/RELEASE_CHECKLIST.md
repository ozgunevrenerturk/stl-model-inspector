# Release checklist

## Owner decisions — release blockers

- [ ] Confirm rights to every source file, fixture, screenshot and other asset, including any source derived from external projects.
- [ ] Review direct and transitive dependency licenses and notices for the exact release artifacts.
- [ ] Explicitly choose and approve an open-source license; add the matching `LICENSE` file and package metadata. Do not infer MIT or Apache-2.0 permission from this archive.
- [ ] Review active applications, unreleased/exclusivity/IP/patent/public-disclosure conditions with qualified counsel where appropriate.
- [ ] Approve publication and external contributions.

## Evidence required before announcing a release

- [ ] Run hosted CI and inspect every OS/Python result and skip reason.
- [ ] Validate clean installation and actual model rendering on macOS and Windows.
- [ ] Run the large-model benchmark on documented hardware and record process RSS and elapsed time.
- [ ] Expand the current three-fixture synthetic STL dataset toward at least 50 diverse, rights-cleared real-world models; sanitize and document permission for every model.
- [ ] Run independent tests for topology, support coverage and collision/containment on representative models.
- [ ] Perform physical print trials and report measured strength, material use, print time, support removal and surface effects. Keep unperformed measurements as `not tested`.
- [ ] Add real, sanitized application screenshots and a reproducible installation walkthrough.
- [ ] Enable GitHub Issues, private vulnerability reporting and optional Discussions; create starter issues and labels.
- [ ] Review the release archive for secrets, local paths and confidential data.
- [ ] Create a tagged release only after all owner decisions and evidence gates are satisfied.

The software cannot independently verify ownership, legal eligibility, physical print performance, hosted workflow success or platform-specific GUI behavior. A green unit-test suite is not a substitute for these external checks.
