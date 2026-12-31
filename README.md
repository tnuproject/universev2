# universev2

The default package repository of [FreeTNU](https://github.com/tnuproject/freetnu)'s `tpkg`.

The build tools and recipes are under the [BSD-2-Clause license](LICENSE).
Each package keeps its own upstream license (shown in its `License:` field).
FreeTNU's build clones this repository into its `universev2/` directory
(`make universe`), and that directory is git-ignored in FreeTNU.

Layout (what `tpkg` expects):

- `dists/stable/Packages` and `dists/stable/Packages.sig`: the package index and
  its Ed25519 signature. They are committed to git and served from
  `raw.githubusercontent.com/tnuproject/universev2/main/...`.
- The `.tpkg` files are assets of the GitHub release with the tag `stable-x86_64`.
  The index `Filename:` field is `stable-x86_64/<asset>`.

Build:

```bash
python3 tools/build.py          # fetches the packages of CachyOS and Arch Linux, builds recipes, signs the index
```

Outputs: `out/stable-x86_64*/*.tpkg` (the release assets) and
`dists/stable/Packages(.sig)` (commit these). GitHub allows 1000 files in a
release, so the packages are spread over the releases `stable-x86_64`,
`stable-x86_64-2`, ...; a package stays where the index says it is.

For 64-bit ARM set `UNIVERSE_ARCH=aarch64` for both tools: the packages of
`packages-aarch64.list` (servers and development; no desktop yet) go to
`out-aarch64/`, the releases `stable-aarch64*` and `dists/stable-aarch64/`,
which is the suite FreeTNU's ARM images ask for. The key is the same.

Publish, in this order, so the index never names a file that is not there:

```bash
python3 tools/publish.py        # uploads new and changed files, checks them, deletes old versions
git add dists packages.list && git commit && git push
```
 `keys/universev2.pub` is the public
key shipped in FreeTNU as `/etc/tpkg/keys/universev2.pub`. **`keys/universev2.key`
is the secret signing key: it is git-ignored, keep it private and back it up.**

Contents: `packages.list` (packages of CachyOS and Arch Linux and their dependencies:
xorg, nano, git, curl, wget, bash, python3, gcc, firefox, ...) and `recipes/`
(native packages: doomgeneric + freedoom, tuxjail, sample apps).

`recipes/calamares` (the graphical installer) needs compiled files that GitHub
Actions builds and tests in an Arch Linux container (`.github/workflows/calamares.yml`)
and publishes as the release `calamares-VERSION-rREL`; the recipe downloads them
and checks their SHA-256.
