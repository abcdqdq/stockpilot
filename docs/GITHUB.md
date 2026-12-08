# Publish the portfolio repository

The published portfolio is [abcdqdq/stockpilot](https://github.com/abcdqdq/stockpilot). [Hosted CI runs](https://github.com/abcdqdq/stockpilot/actions/workflows/ci.yml) are separate from the historical local verification records. The instructions below also apply to publishing your own separate copy.

The portable archive contains a standalone `stockpilot/` repository layout. Publish that directory's **contents**, so `README.md`, `app/`, `frontend/` and `.github/` are at the repository root. Do not upload the surrounding workspace or only the ZIP file.

## Repository presentation

- Repository name: `stockpilot`.
- Copy the English About description and topics from [PORTFOLIO.md](PORTFOLIO.md).
- Use the README as the landing page; it includes a screenshot, results table, architecture diagram and setup link.
- The walkthrough is `reports/StockPilot-demo.mp4`; an image preview and English narration script are included.
- No open-source license has been selected. The current licensing status is documented in [NOTICE.md](../NOTICE.md); no license badge is claimed.

## Upload from a new local checkout

Extract the portable archive into a new location outside any existing Git repository. Open a terminal in its `stockpilot/` directory. Create an empty GitHub repository without adding a generated README, license or ignore file.

```sh
git init -b main
git add .
git status --short
git commit -m "Add StockPilot forecasting portfolio"
```

Confirm the staged files contain source, documentation and recorded results. Generated `data/`, `runtime/`, dependencies, credentials, build output and ZIP archives should be absent.

Use the remote URL shown by your own GitHub repository, then push:

```sh
git remote add origin YOUR_GITHUB_REPOSITORY_URL
git push -u origin main
```

`YOUR_GITHUB_REPOSITORY_URL` is the actual HTTPS or SSH URL of the repository you created. Git may ask for your existing author identity and GitHub authentication. No account, author identity or remote is assumed by this package.

The same source directory can be added through GitHub Desktop. Preserve the hidden `.github` directory so the workflow is included.

## Checks after the first push

Open the README and follow its relative documentation/image links. GitHub can display repository images and Mermaid diagrams; see [GitHub's file-rendering documentation](https://docs.github.com/en/repositories/working-with-files/using-files/working-with-non-code-files). The MP4 is linked as a repository asset rather than relying on an embedded player.

The included Actions workflow runs backend tests on Windows and Ubuntu, documentation/package checks and the frontend build. Inspect the actual run before describing hosted CI as passing. Existing verification files describe local executions, not a GitHub-hosted run.

## Rebuild the portable archive

From an installed native checkout:

```sh
python scripts/check_repository.py
python scripts/package_project.py
```

Use the virtual environment's Python. Packaging creates `StockPilot-source-and-results.zip` and `StockPilot-GitHub.zip` with identical contents, including an embedded file-hash manifest. The manifest describes the ZIP's exact bytes and is ignored by Git, whose text normalization can change line endings. A directory allowlist excludes raw data, runtime artifacts and dependencies. Neither packaging nor the repository check publishes anything to GitHub.
