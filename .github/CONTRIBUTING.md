# Contributing

Thanks for helping improve this profile. This repository is the source of the
profile README and its shared assets; a sync workflow mirrors them to the
canonical site in `RamezHany/ramezhany.github.io`.

## What to change where

- `README.md`, `google45b6d27c6a3e46fa.html` and everything under `assets/`
  are synced to the Pages repo. Edit them here so the change is not overwritten
  by the next sync.
- Site-only files in the Pages repo (`_config.yml`, `_includes/`, `_data/`,
  `faq.html`, `404.html`, `robots.txt`, `sitemap.xml`, `llms.txt`,
  `og-image.png`, `favicon.ico`) belong there, not here.
- Keep the Sponsor and Star buttons in `README.md` and keep
  `.github/FUNDING.yml` (`github: RamezHany`) intact.

## Before opening a pull request

1. Branch from `main` and make one focused change per pull request.
2. Do not add `rsync --delete` to either sync workflow: Pages-only assets must
   survive a sync.
3. If you add a link, check that it returns HTTP 200 and uses the exact name
   "Ramez Hany" for the person.
4. Run the local checks (Python 3 required):

   ```sh
   python3 -m py_compile scripts/update_stats.py scripts/test_update_stats.py
   python3 -m unittest discover -s scripts -p 'test_*.py'
   ```

5. The `Validate` workflow runs the same checks plus SVG/sitemap XML parsing
   and a README link check on every pull request. Make sure it is green.

## Reporting issues

Use the issue template and include Problem, Evidence, Impact, Proposed fix and
Acceptance criteria. Third-party tool links are not needed.

## License

By contributing you agree that your contribution is licensed under the MIT
License (see `LICENSE`).
