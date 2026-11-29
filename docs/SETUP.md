# Profile README maintenance

The profile is a static GitHub README with locally stored artwork. It does not depend on JavaScript, iframes, contribution-stat websites, or third-party GitHub Actions that rewrite the README.

## Automated updates

`.github/workflows/update-profile.yml` runs daily and can also be started with **Actions → Update profile data → Run workflow**. It uses the repository-scoped `GITHUB_TOKEN` supplied by GitHub Actions; no personal access token or secret setup is required.

The workflow has `contents: write` permission so it can commit generated SVG cards and update the recent-repository block. The Python script uses only the standard library and fetches public profile/repository data plus the public contribution calendar. It writes new assets only after the API responses and README markers have been validated. If fetching or parsing fails, the workflow stops and keeps the last committed files.

Repository totals cover public repositories. Stars are summed across owned, non-fork repositories returned by GitHub. The activity chart is built from the weekly counts GitHub displays on the public profile. GitHub may expose only aggregate counts for private activity; private repository details are never queried. The workflow does not infer totals for commits, pull requests, or issues from incomplete event feeds.

## Editing profile content

- Edit the English copy and project descriptions in `README.md`.
- Keep `<!-- RECENT_REPOSITORIES:START -->` and `<!-- RECENT_REPOSITORIES:END -->` exactly once; only their contents are generated.
- Replace the banner artwork in `assets/banners/` to change the visual identity. Light and dark variants are selected with `<picture>`.
- Project covers and logos in `assets/projects/` and `assets/logos/` were copied from the portfolio repository. Update these files when portfolio artwork changes.
- Technology logos are local SVG files in `assets/icons/skills/` for reliable rendering.
- To remove automation, delete the workflow and the generator script; the last committed SVGs remain usable as static images.

## Notes

The profile links the CV PDF published by the portfolio's Google Docs document. If its sharing settings change, update the resume links in the README. The public project descriptions are based on the portfolio; confidential operational details are intentionally omitted.
