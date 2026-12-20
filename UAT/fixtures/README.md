# Viewer UAT source fixtures

The harness pins SHA-256 for all declared input documents in the scenario catalogue. The production car and starter come from `public/scenes/`. The car includes 64 ordered placements and 63 STEP lines. Keep the original bytes, including mixed line endings. The retained November coverage audit provides examples of stripped steps, a one-brick stale save, and a settled .dat write that the fresh picker omitted.

The small documents in this directory are harness-authored. Their exact text and deterministic geometry are the reference used to judge the returned document.

| Fixture | Observable features |
| --- | --- |
| `equal-a.ldr`, `equal-b.ldr` | Each has one piece. Colour, part, position, comment and step placement distinguish them during reversed loads. |
| `triad.ldr` | Red and blue 3001 bricks have origins at (−90,0,0) and (60,0,0). The green rotated 3003 at (0,0,100) is the untouched control. A comment and a STEP separate the records. |
| `mixed.ldr` | A red uppercase 3001.DAT and blue 3003.dat. The official 3001 references a subpart, with colour inheritance and studs visible on the assembled part. |
| `missing.ldr` | A red 3001 remains alongside a reference to a deliberately unavailable blue part. |
| `empty.ldr`, `malformed.ldr` | An empty line and an incomplete placement exercise recovery. |
| `large.ldr` | A deterministic 16×16 field of 256 placements with repeated colours and positions 90 LDraw units apart. |
| `direct.ldr`, `multipart.mpd` | A line, triangle and quad, and an embedded submodel referenced by an MPD assembly. Record load, preservation and owner decision for each format. |

The ordered comparator permits CR/LF normalization, an optional final terminator, an intended Name replacement and absolute placement/matrix tolerance of 0.000001. It retains comments, blank records, STEP placement, filename case, colours and all nine transform components. The expected source comes from the fixture or specified user edit. [Comparator](../document_oracle.py) · [Retained controls](../reports/2026-11-27-coverage/audit.json)
