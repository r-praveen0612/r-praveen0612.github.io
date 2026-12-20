# Third-party code used on this site

Every file below is stored in this repository at a fixed version, so the site never loads code from another website.
Each file was taken unchanged from the official npm package and checked twice: against the package fingerprint published by the npm registry, and against the per-file fingerprint listed by jsDelivr.
The SHA-256 fingerprints below let anyone confirm that a file is still the published original.

| Library | Version | Licence | Source | Added |
|---|---|---|---|---|
| Three.js | 0.187.0 (r187) | MIT | https://registry.npmjs.org/three/-/three-0.187.0.tgz | 17 Dec 2026 |
| GSAP (with ScrollTrigger and SplitText) | 3.15.1 | Standard "No Charge" GSAP License | https://registry.npmjs.org/gsap/-/gsap-3.15.1.tgz | 17 Dec 2026 |

## Three.js 0.187.0
- Website: https://threejs.org · Code: https://github.com/mrdoob/three.js
- Licence: MIT, "Copyright © 2010-2026 three.js authors". The full text is in `assets/vendor/three/LICENSE` and must stay next to the code.
- This release ships no minified files; GitHub Pages compresses files when it serves them.
- Where it is used: only the 3D exploded view on the L-DED project page (`assets/js/lded3d.js`, from 20 Dec 2026), and only on large screens with a mouse, never with reduced motion. Every other page, and every phone, never loads it.

| File | Size | SHA-256 |
|---|---|---|
| `assets/vendor/three/three.module.js` | 643.5 KB | `104f56145899722094556490d787aae0617cc2fc3382f31df02d724ea1aee341` |
| `assets/vendor/three/three.core.js` | 1440.2 KB | `613e370f76638fdef83926642bf256dc9615684922de1ce1f63a8583e5d78578` |
| `assets/vendor/three/LICENSE` | 1.1 KB | `8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc` |

## GSAP 3.15.1
- Website: https://gsap.com · Code: https://github.com/greensock/GSAP
- Licence: Standard "No Charge" GSAP License, https://gsap.com/standard-license (effective 30 Apr 2025, last modified 30 May 2025, read 17 Dec 2026). The npm package has no separate licence file; each file starts with its own notice: "Copyright 2026, GreenSock. All rights reserved. Subject to the terms at https://gsap.com/standard-license."
- What the licence allows: use on any website, including commercial use, at no charge. SplitText and ScrollTrigger are included.
- What it forbids: using GSAP in a tool for building animations visually without code that competes with Webflow; reverse engineering GSAP to build such a product; **removing or changing the notices in the files** (so these files are never edited).
- Webflow may change the licence for future GSAP versions. A version already in use stays under the terms that applied to it.
- Where it is used: the home page's opening screen loads `gsap.min.js` and `SplitText.min.js` (the letters of the name move a few pixels with the mouse; large screens with a mouse only, never with reduced motion). `ScrollTrigger.min.js` is not used yet (the 3D view reads the scroll position itself, so it does not need it).

| File | Size | SHA-256 |
|---|---|---|
| `assets/vendor/gsap/gsap.min.js` | 71.6 KB | `3d1bea374ab1b703cc5c4105358eec63c4465efdc573931dc116e34a0a190c1b` |
| `assets/vendor/gsap/ScrollTrigger.min.js` | 43.6 KB | `b5bb360661f478f0ff6ffa11500d8ce5e2b6aaf6f7288237cdca3aac9548035a` |
| `assets/vendor/gsap/SplitText.min.js` | 7.8 KB | `7b299a6b26b36fd5ce1c0712f31d6d25f98f9a9860778c2d3a78ce8f880f2edf` |

## Check a fingerprint yourself
In PowerShell, from the repository folder:

```powershell
Get-FileHash assets\vendor\gsap\gsap.min.js -Algorithm SHA256
```

The long number it prints must equal the one in the table (capital or small letters do not matter).
