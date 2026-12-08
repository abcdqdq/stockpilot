# GitHub portfolio packaging check

Verified on **8 December 2026** after rewriting the public README and adding setup, architecture, project overview and portfolio documents.

## Executed from the exported source

The portable archive was extracted to an isolated source directory with no prior runtime registry, datasets or models. Verification reused the installed Python environment matching `requirements-lock.txt`, the already downloaded public M5 archive and cached npm packages. It was not a fresh operating-system installation or a new network-download test.

| Check | Result |
|---|---|
| Exported backend tests | 28 passed; three existing non-failing deprecation warnings |
| Frontend dependencies | `npm ci --offline` completed in the clean frontend directory |
| Frontend production build | TypeScript and Vite passed |
| Repository checks | Relative file links, selected public files and basic credential/personal-path patterns passed |
| Independent Git initialization | Source directory initialized successfully; generated data, runtime, dependencies, build output, environment files and ZIPs were ignored |
| M5 preparation | Recreated 300 series and 300,000 rows with the recorded dataset hash |
| Model reproduction | Completed a new run; all held-out evaluation records equal the recorded release results |
| Issued forecasts | Byte-identical to the original native forecast artifact |
| Actuals replay | Matched 8,400 observations; forecast hash unchanged |
| Report generation | Results, figures and standalone HTML generated successfully |
| Application startup | Frontend, API documentation, health and bootstrap routes returned 200; forecast and monitoring checks passed |

Machine-readable evidence is in [github-readiness.json](github-readiness.json). The original demonstration's model and runtime were not replaced by the clean-checkout experiment.

## Public repository contents

The landing README includes a real screenshot, a linked walkthrough, measured baseline comparisons, the system diagram and the Docker quick start. Detailed native commands, development instructions, custom-data rules and troubleshooting are in [RUNNING.md](../docs/RUNNING.md).

[PROJECT_OVERVIEW.md](../docs/PROJECT_OVERVIEW.md) is a technical project introduction. [PORTFOLIO.md](../docs/PORTFOLIO.md) provides an English repository description, topics, project-card copy, CV bullets and an interview introduction. [GITHUB.md](../docs/GITHUB.md) describes publishing the extracted repository root.

Original local verification metadata is retained in the ignored runtime directory. Published copies omit workspace usernames/paths and normalize test hostnames while retaining measurements and test outcomes. No external data rights or open-source code license are asserted beyond [NOTICE.md](../NOTICE.md).

## Publication status

The package is ready to add to a GitHub repository. No remote repository, push or public deployment was performed. The included Windows/Ubuntu Actions workflow has not yet run on GitHub; the local evidence must not be presented as hosted CI results.

The release script checks selected files and embeds their SHA-256 values in `RELEASE-MANIFEST.json`. Rebuilding produces identical-content source/results and GitHub ZIPs. The pattern scan is a focused packaging check, not a complete security audit.
