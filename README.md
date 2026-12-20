# r-praveen0612.github.io

Source of the personal website of Praveen Radhakrishna: https://r-praveen0612.github.io

Status: under construction.

## How the site works
- Every word on the site comes from one file: `content/site.toml`.
- `tools/build_site.py` (Python 3.11 or newer, standard library only) turns that file into the HTML pages.
- The finished HTML pages are stored in this repository. GitHub Pages serves them exactly as they are: there is no build step on GitHub, and the empty `.nojekyll` file switches GitHub's Jekyll processing off.
- Pictures: each `photo`/`image` line in `site.toml` is `""` (nothing shown), `"placeholder"` (a "Picture to come" drawing) or the address of a real photo in `assets/photos/`.
- Official links: the `[[official_links]]` list in `site.toml` pairs a name, written exactly as it appears in the texts, with the official website of that person or institution. The generator links the first mention of each name on every page.
- Animations are an add-on. Every page is complete and readable without JavaScript, and visitors who ask their system for reduced motion see still images.
- Opening screen (home page): `assets/js/hero.js` lets powder swirl in (curl noise) and settle into the layered part drawn by the generator. It is loaded only on large screens with a mouse and without reduced motion; everyone else sees the same drawing, standing still.

## Preview on your own computer
In PowerShell, from this folder:

```powershell
py -m http.server 8000
```

Then open http://localhost:8000 in a browser. Stop the preview with Ctrl+C.

## Third-party code
Libraries are stored in `assets/vendor/` at fixed versions; nothing is loaded from other websites. Versions, sources, licences and file fingerprints are listed in [THIRD_PARTY.md](THIRD_PARTY.md).
