# HarivilluPix

A standalone filmmaking library for GitHub Pages. GitHub Pages serves the root of the `gh-pages` branch with no build step. After testing changes on `main`, publish with `git push origin main:gh-pages`.

- [Library home](https://sai-kumar-reddy-korsapati.github.io/harivillupix/index.html)
- [The Kitiki walkthrough](https://sai-kumar-reddy-korsapati.github.io/harivillupix/thekitiki/index.html)
- [Search the files](https://sai-kumar-reddy-korsapati.github.io/harivillupix/thekitiki/library.html)
- [Offline ZIP](https://sai-kumar-reddy-korsapati.github.io/harivillupix/thekitiki/thekitiki.zip)

For local testing run `python3 -m http.server 8000 --bind 127.0.0.1` and visit http://127.0.0.1:8000/.

The walkthrough is adapted from The Kitiki by Akhil and Aisarva Labs, toolkit revision f3ac57f5461e5a8c19158a7fb1e7806ff168ebed. The [six skills](thekitiki/skills) and [tower crane example](thekitiki/examples/tower-crane) are available under [GPL-3.0-or-later](thekitiki/LICENSE). The site uses local media and relative paths. Its archive includes original source files and a separate offline entry point.

## Keeping the archive independent

Run `python3 build_archive.py` after editing the walkthrough, toolkit or examples. It rebuilds the reading guide, embedded library text and ZIP from local files. Run `python3 check_archive.py` to validate local navigation in the web and extracted versions.

The ZIP includes upstream snapshots as plain text under `source/` for historical reference. Open `website/index.html` to use the local edition. The walkthrough and project files need no external website. Installing software, using a hosted coding agent or speech API, and checking independent citations may still require internet access.
