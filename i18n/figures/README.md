# English figures

The English site uses English versions of seven figures. They are in `assets/en/` and have the same
file names as the Korean originals in `assets/`.

How they are made:
- The tool starts from the Korean PNG.
- It removes the Korean text and draws English text in the same place.
- It uses the fonts embedded in the editable PowerPoint originals: Paperlogy and Freesentation.

The English text is hand-written in `labels.en.json`. Everything else in the figures (shapes,
icons, arrows) is the original image.

| Slide | Figure | Used in |
|---|---|---|
| `doc1_slide1` | `35d0846a…` lifecycle and protection areas | Chapter 1, preview card |
| `doc2_slide1` | `4e03…`, `dfd-overview` serving architecture | Chapter 2, threat map |
| `doc3_slide2` | `d75f…`, `dfd-models` model lifecycle | Chapter 2, threat map |
| `doc3_slide3` | `bd54…`, `dfd-requests` request execution | Chapter 2, threat map |
| `doc3_slide4` | `2579…`, `dfd-operations` operations and observability | Chapter 2, threat map |
| `doc3_slide5` | `6f2b…` security evaluation | Chapter 6 |
| `doc4_slide1` | `32a5…` framework and solution | Appendix E |

## Files

- `slides/*.json`: Korean text boxes of each slide, with position, alignment, font, size and colour.
  They were extracted from `BBLS_프레임워크_그림_편집원본.pptx` with `pptx_text.py`.
- `figs.json`: the PNG for each slide, and how slide coordinates map to its pixels.
- `labels.en.json`: the English text of each text box. Use `\n` for a line break. A list such as
  `[["Serving Engine ", 0], ["Security Framework", 1]]` keeps the run colours.
- `overrides.json`: per-box layout fixes. Examples are `scale`, `at`, `left`, `right`, `dx`, `dy`,
  `rot`, `lh` and `align`. Erase fixes are `keep`, `clip`, `grow` and `fill`. Per figure, `moves`
  shifts an icon and `overlays` puts a semi-transparent arrow back over new text.
- `page.html` and `page.js` do the work in the browser. `render.mjs` drives headless Chrome and
  writes size-optimized PNGs.

## Rebuilding

The embedded fonts are not committed. Extract them from the PowerPoint file once:

```bash
for i in "" 2 3 5 6; do python3 -I i18n/figures/eot_extract.py PATH/TO/BBLS_프레임워크_그림_편집원본.pptx "ppt/fonts/doc4_font$i.dat" "i18n/figures/work/fonts/font$i.ttf"; done
```

Then build the specs, render, look at `i18n/figures/work/out/*.final.png`, and install:

```bash
python3 i18n/figures/make_spec.py
node i18n/figures/render.mjs final
node i18n/figures/render.mjs final --install
```

`node i18n/figures/render.mjs debug` draws the text boxes over the original. `erase` shows the
figure with the Korean removed and no English.

If the Korean figure changes, extract the slide again with `pptx_text.py`. Then check that the
English labels still fit.
