# Portfolio previews

Regenerate the GIFs with `python tools/make_publication_previews.py artifacts examples/publication` after reproducing [Baseline](../../BASELINE_REPRODUCTION.md) and [Robustness](../../ROBUSTNESS_REPRODUCTION.md). Every GIF uniformly samples the complete measured interval, with elapsed source time displayed. All panels use a centered 1.12× crop. The synthetic input and intended reference receive that crop during GIF generation. Robustness inputs already have the crop applied in the archived encodes. No source audio is used.

| Preview | Source and comparison |
|---|---|

The handheld panel is cropped from the public-domain source and the riding excerpt is transcoded, cropped and annotated. See [attribution and license links](../../ATTRIBUTION.md).

| Preview | Source and comparison |
|---|---|
| [Synthetic](synthetic.gif) | Shaken input, Gaussian baseline, and intended reference |
| [Foreground](foreground.gif) | Held-out static-camera fixture, original, Gaussian baseline, and edge + confidence |
| [Handheld](handheld.gif) | Oggencoder?s public-domain original panel and the two stabilization outputs |
| [Riding](riding.gif) | Rose Abrams, CC BY 4.0, original and the two stabilization outputs |

See [media attribution](../../ATTRIBUTION.md) for sources and licenses.
