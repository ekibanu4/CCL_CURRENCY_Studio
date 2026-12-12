# Source-review repository

Read README.md, NEXUS_REVIEW.md and release-provenance.json first.
release-provenance.json describes the immutable Currency Studio 2.0.1-beta snapshot.
Main may contain reviewed unreleased changes; use --development for checks/builds
of those changes, and the release tag for exact source review of the published EXE.
Keep release hashes accurate; do not claim byte-identical EXE rebuilds without proof.
Do not commit executables, DLLs, packaged containers, release ZIPs, local projects,
saves, build outputs, private paths, credentials or reviewer caches.
The checked-in non-executable Unreal resource inputs are required build assets.
Retain reusable checks in Tools. Keep run outputs and failed checks under ignored
Build/Tests or Build/Logs; preserve earlier script versions there before replacing.
No testing may install into or clean a real game without an explicit user request.
Do not change application behavior merely to alter an antivirus result. This repo
exists for transparent manual review and rebuilding of the submitted application.
