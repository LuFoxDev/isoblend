# Documentation website

The website shows the same files as GitHub: every guide is a Markdown file in
[docs](../docs). Change a guide there, and both GitHub and the website change.

| File | What it is |
|---|---|
| `docs/*.md` | the guides, for GitHub and the website |
| `website/theme/home.html` | the landing page, only for the website |
| `zensical.toml` | menu, theme and other settings of the website |
| `.github/workflows/pages.yml` | checks the website and publishes it from `main` |

## Preview on your computer

```bash
python -m pip install -r website/requirements.txt
zensical serve --open
```

Before you commit, check all links with `zensical build --clean --strict`.

## Rules for the guides

- **New guide:** add it to `nav` in `zensical.toml` and to the table in the main README.
- **Links and images:** use relative paths that stay inside `docs`. Link to other files of
  the repository with their full GitHub address.
- **Nested lists:** indent them by 4 spaces.
- **Headings:** don't link to a heading whose text appears twice in a file. GitHub and the
  website number them differently.
- **Notes:** use a normal quote (`> `). The website does not know `> [!NOTE]`.

## Adding to the gallery

The gallery is in [docs/gallery](../docs/gallery). Put the image into its `images` folder and
copy the block described at the top of its `README.md`. GIFs play on GitHub and on the
website; for an `.mp4`, use a still image that links to the video.

## Publishing

The website is published only while the repository is public. In the settings of the
repository, under *Pages*, set *Source* to *GitHub Actions* once.
