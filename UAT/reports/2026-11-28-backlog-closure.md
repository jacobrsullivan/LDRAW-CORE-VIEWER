# Viewer backlog closure · 28 November 2026

Codex reviewed candidate `local-d2f44f28-bcbbd11896bc`. The served production assets had SHA-256 `3754ed8ef742e9b9e7b8418a9be8568d390039be538f5bfc672b98c023bd47d5`.

The final build passed 18 targeted browser attempts, six repeated starter/large rapid-switch trials, three bundled-car control trials and 40 candidate checks. The TypeScript production build, 188 Vitest tests and 18 harness tests passed. These runs cover the reported findings. Timing measurements were taken while other browsers were active. [Download the closure evidence](2026-11-28-backlog-closure-evidence.zip)

## UAT-013 · Orbit and background click

A primary-button drag between background points changed the car’s projected shape, kept one part selected and left Top enabled. A subsequent background click cleared selection and disabled Top.

| Browser | Viewport | Before/after car silhouette overlap | Passing attempt |
| --- | --- | ---: | --- |
| chromium | 1440×900 | 60.7% | [`8a544b85853f4add951ba460e1cf269f`](../runs/backlog-retest-60a8ff666393/8a544b85853f4add951ba460e1cf269f/after.png) |
| chromium | 768×900 | 57.0% | [`a9e8df0f4d3243f6bc28b50b7ae7792a`](../runs/backlog-retest-60a8ff666393/a9e8df0f4d3243f6bc28b50b7ae7792a/after.png) |
| firefox | 1440×900 | 62.6% | [`cf3fd9c152e44dfba0831f74d85fd1ab`](../runs/backlog-retest-60a8ff666393/cf3fd9c152e44dfba0831f74d85fd1ab/after.png) |
| firefox | 768×900 | 56.4% | [`99144ad917e44d319b60c393903e80c6`](../runs/backlog-retest-60a8ff666393/99144ad917e44d319b60c393903e80c6/after.png) |

## UAT-014 · Returned starter frame

Each browser held animation callbacks for 1.8 seconds on the return to default.ldr. The journey waited for reconciliation, matched the red silhouette against the same session’s original starter at 95% intersection-over-union, and retained the exact full-window PNG it checked. The four accepted frames show the single red brick. The harness also rejects the retained Firefox screenshot of the car beside the starter source.

| Browser | Viewport | Delayed callbacks | Passing frame |
| --- | --- | ---: | --- |
| chromium | 1440×900 | 2 | [`a7d2dc13d2a048cf85699845efbffa86`](../runs/backlog-retest-60a8ff666393/a7d2dc13d2a048cf85699845efbffa86/returned-default.png) |
| chromium | 768×900 | 2 | [`b369998aede3458b838fd1d0e01b9b6a`](../runs/backlog-retest-60a8ff666393/b369998aede3458b838fd1d0e01b9b6a/returned-default.png) |
| firefox | 1440×900 | 2 | [`f5a1bd0b91104c2d924d4988e55e240f`](../runs/backlog-retest-60a8ff666393/f5a1bd0b91104c2d924d4988e55e240f/returned-default.png) |
| firefox | 768×900 | 2 | [`92510e9ef3974af98da4922e539d9437`](../runs/backlog-retest-60a8ff666393/92510e9ef3974af98da4922e539d9437/returned-default.png) |

## UAT-015 · Save As keyboard focus

In Chromium the filename field received focus on opening. Escape and successful Enter both restored the visible focus outline to Save As. From that control, Tab reached Reload and Shift+Tab reached Save. The test set and read back actual browser zoom.

| Browser zoom | Passing attempt |
| ---: | --- |
| 100% | [`1b09cf6768d84723bc6be79bbcf45b09`](../runs/backlog-retest-60a8ff666393/1b09cf6768d84723bc6be79bbcf45b09/saved.png) |
| 200% | [`5d94971c5e5a46738a43d7307265617a`](../runs/backlog-retest-60a8ff666393/5d94971c5e5a46738a43d7307265617a/saved.png) |

## UAT-016 · Axial ring quarter turn

The retest used a 5° tolerance between the signed screen arc and the X rotation derived from the saved placement. Each attempt also checked the selected pieces’ matrices and positions about the pivot, the untouched control placements, the STEP record and the source reopened in a fresh session.

| Browser | Viewport | Selected | Pointer arc | File rotation | Passing attempt |
| --- | --- | ---: | ---: | ---: | --- |
| chromium | 1440×900 | 1 | 90.00° | 89.06° | [`854803fbd7084f23bd1c49318a8137c1`](../runs/backlog-retest-60a8ff666393/854803fbd7084f23bd1c49318a8137c1/curved-path.json) |
| chromium | 1440×900 | 2 | 90.00° | 89.48° | [`7cd381cdac1144d384f57e43c28000d3`](../runs/backlog-retest-60a8ff666393/7cd381cdac1144d384f57e43c28000d3/curved-path.json) |
| chromium | 768×900 | 1 | 88.96° | 87.53° | [`7be67ac586ce4e83b3f88d160eb47a6e`](../runs/backlog-retest-60a8ff666393/7be67ac586ce4e83b3f88d160eb47a6e/curved-path.json) |
| chromium | 768×900 | 2 | 88.96° | 87.94° | [`bda0dd5672b646d7bfdcd148915b1393`](../runs/backlog-retest-60a8ff666393/bda0dd5672b646d7bfdcd148915b1393/curved-path.json) |
| firefox | 1440×900 | 1 | 90.00° | 88.71° | [`52cdc726f0764783b54a06754d30886b`](../runs/backlog-retest-60a8ff666393/52cdc726f0764783b54a06754d30886b/curved-path.json) |
| firefox | 1440×900 | 2 | 90.00° | 88.96° | [`4bd026dfa93a42119999326af445a399`](../runs/backlog-retest-60a8ff666393/4bd026dfa93a42119999326af445a399/curved-path.json) |
| firefox | 768×900 | 1 | 85.76° | 83.90° | [`6da4a4166cc84f9bb6816ee25bf31b59`](../runs/backlog-retest-60a8ff666393/6da4a4166cc84f9bb6816ee25bf31b59/curved-path.json) |
| firefox | 768×900 | 2 | 88.94° | 86.88° | [`adcff3d3ca8745ee96a504f0799d5845`](../runs/backlog-retest-60a8ff666393/adcff3d3ca8745ee96a504f0799d5845/curved-path.json) |

## UAT-017 · Preset after a rapid scene switch

Each Chromium desktop trial appended a brick, saved and reopened the file, then performed three switch-back, Select All and X+90° cycles. Every cycle checked each placement matrix and the dirty indicator. The final rotation in every trial was saved under a new name, fetched from the server and reopened in a fresh browser context.

| Selected pieces | Trial | Cycles | Served and reopened SHA-256 | Passing attempt |
| ---: | ---: | ---: | --- | --- |
| 257 | 1 | 3 | `9dd5806a6a8fab2e4acdbf4652f51da6b32d5b1169fe8b2ba876dc5fcd45a04b` | [`a7c5b44410fe461d955b8a4e427c12b0`](../runs/20261128T081950Z-049e5e4a/attempts/a7c5b44410fe461d955b8a4e427c12b0/quarter-turn/comparison.json) |
| 257 | 2 | 3 | `5b113a4a936ad0b7bfde3c51a3e962a5d2ead8e681ed88a35dccb306fa9b605b` | [`3b8f1f7401ce42b68a58c168683ab3ac`](../runs/20261128T081950Z-049e5e4a/attempts/3b8f1f7401ce42b68a58c168683ab3ac/quarter-turn/comparison.json) |
| 257 | 3 | 3 | `5dd2ac6d099421bed98406533fdffb72f1892fc29d11f8142e7260893475c37a` | [`f65d4a08013146baa691b69973e43b35`](../runs/20261128T081950Z-049e5e4a/attempts/f65d4a08013146baa691b69973e43b35/quarter-turn/comparison.json) |
| 2 | 1 | 3 | `aaec42c6d780f406020673b01633c44d29e4d9e9c070ab6251c1facb752919c9` | [`3137b80e37f94733a3042f6a6f8eda2c`](../runs/20261128T081950Z-049e5e4a/attempts/3137b80e37f94733a3042f6a6f8eda2c/quarter-turn/comparison.json) |
| 2 | 2 | 3 | `73853fb76283641a838207d04f56ac24275ae86f5117a70bd4120340759fdad3` | [`6d0aa50a354f4dfd83a01b7053bbb2d0`](../runs/20261128T081950Z-049e5e4a/attempts/6d0aa50a354f4dfd83a01b7053bbb2d0/quarter-turn/comparison.json) |
| 2 | 3 | 3 | `e75f7d00a65e1ede254333f0cce800dae9b354796e9c79e543883113a33985e6` | [`e5692bc7c86142c794ddb3b2af14cb94`](../runs/20261128T081950Z-049e5e4a/attempts/e5692bc7c86142c794ddb3b2af14cb94/quarter-turn/comparison.json) |

## Regression controls

The original camera, scene, rotation and inverse-scale journeys passed in all 20 configurations. Dirty switching, viewport save fidelity, reversed reads and selection toggling passed in all 16 configurations. The extended orbit, Top, Reset and background-click journey also passed in all four configurations. Its camera comparison measures the WebGL image with the HTML controls hidden, so the mouse-position readout cannot alter the silhouette score. Three bundled-car trials separately checked the preset on mixed starting orientations. [Camera and transform attempts](../runs/20261128T081937Z-8ab9a338/summary.json) · [Document and selection attempts](../runs/20261128T082127Z-d57b1170/summary.json) · [Combined camera journey](../runs/20261128T082600Z-24a38208/summary.json) · [Bundled car trials](../runs/20261128T082156Z-4b7ab179/summary.json)
