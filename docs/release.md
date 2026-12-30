# Maintainer release checklist

1. Confirm asset provenance and permission to redistribute every included component.
   Check the chosen license, private reporting, and identity settings before creating a public remote.
2. Build from a clean checkout following BUILDING.md. Check the packaged version, run the unit
   tests and inspect SHA256SUMS.txt. Verify a fresh install and repair on an isolated Windows runner.
3. On approval, publish the reviewed main commit and its matching v1.0.8 tag. The workflows use
   read-only repository access. Tagged builds produce a candidate artifact for review, never a deployment.
4. Choose one validated build. Attach its three Windows packages, Corresponding-Source.zip
   and SHA256SUMS.txt to that tag's release using CHANGELOG.md as notes. Keep the matching
   tagged source and all required component sources available for as long as binaries are offered.
5. Verify the uploaded files against SHA256SUMS.txt before announcing the release.
