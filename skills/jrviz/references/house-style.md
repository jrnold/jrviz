# House style (house-v1)

Quiet editorial: white paper, light value-axis gridlines, no frame, left-aligned
title block, direct labels, one accent colour. Values are in
`assets/tokens.yaml`; the themes in `assets/themes/` apply them.

## Layout

- No panel border, no axis lines, no ticks. Gridlines on the value axis only
  (`#CCCCCC`, 0.5 pt / 1 px), never minor gridlines.
- The zero or null line is drawn under the data in `#949494` (3:1), 1 pt.
- Title block flush left with the whole figure: headline (1.4×, semibold),
  descriptive subtitle (1.1×), caption and source at the bottom left (0.85×,
  `#595959`).
- Legends only when direct labels will not fit: top left, horizontal, no title.
- Sentence case everywhere. True minus sign (−). Signed effects (+1.8pp).

## Colour

  | Role           | Light     | Dark      | Use                                                |
  | ---            | ---       | ---       | ---                                                |
  | Paper          | `#FFFFFF` | `#121212` | Background                                         |
  | Ink            | `#222222` | `#E6E6E6` | Titles, labels                                     |
  | Secondary ink  | `#595959` | `#A6A6A6` | Axis titles, captions                              |
  | Gridline       | `#CCCCCC` | `#2E2E2E` | Value-axis gridlines                               |
  | Reference line | `#949494` | `#6B6B6B` | Zero / null line                                   |
  | Context grey   | `#B3B3B3` | `#4A4A4A` | De-emphasised series in highlight designs          |
  | Control        | `#767676` | `#767676` | Control or baseline arm (labels `#7F7F7F` on dark) |
  | Accent         | `#0072B2` | `#0072B2` | The one series the figure is about                 |

Categorical sequence, in order (Okabe-Ito positions 1--6): blue `#0072B2`,
vermillion `#D55E00`, bluish green `#009E73`, reddish purple `#CC79A7` (dark
`#C2709E`), sky blue `#56B4E9`, orange `#E69F00`. At most 6; beyond that, facet,
highlight or group into "Other". Yellow only as a highlight on dark paper or
with an outline: at CIELAB L\* 89 it is above the L\* 85 ceiling for marks on
white (PAL-1).

Direct labels use the text-safe colour for their series (≥ 4.5:1): on white,
vermillion `#C35602`, green `#008762`, purple `#AD5A89`, sky `#057EAD`, orange
`#9D6C06`; on dark, blue `#2484C6`. Positions 4--6 always need direct labels or
shapes: sky blue and orange are below 3:1 on white, and purple is the closest
pair to bluish green under deuteranopia (COL-3, COL-4).

Sequential: viridis (cividis when red--green CVD matters most; Blues for few
ordered classes). Diverging: RdBu with the midpoint at the null, only when the
midpoint means something. Good/bad is blue/vermillion, never red/green.

## Type

IBM Plex Sans (fallbacks Source Sans 3, Helvetica, Arial). Tabular figures.

  | Target                                               | Base  | Title   | Floor |
  | ---                                                  | ---   | ---     | ---   |
  | Document (`doc_full` 6.5×4 in, `doc_half`, `square`) | 9 pt  | 12.6 pt | 7 pt  |
  | Web (`web` 760 px, `mobile`, `social`)               | 14 px | 20 px   | 12 px |
  | Slides (`slide` 1920×1080)                           | 18 px | 25 px   | 14 px |

In documents (`title_mode: document`), the headline and subtitle go in the
caption and the image carries no title. Slides and standalone images carry the
title block.

## Estimates

Points with nested 66% (thick) and 95% (thin) intervals, sorted by estimate,
horizontal, the null line drawn and labelled on the axis. The accent colour
marks the arm the headline is about; the rest are control grey. The caption
names the interval: "Points: estimates. Thick and thin bars: 66% and 95%
confidence intervals for the mean difference (Welch t)." Say credible interval
when the analysis is Bayesian; the label follows the method.

## Dark mode

Generated from the same tokens: swap paper and inks, use the `dark` categorical
values and `dark_text_safe` label colours. Check sequential maps by eye in dark
mode; they are not inverted automatically.
