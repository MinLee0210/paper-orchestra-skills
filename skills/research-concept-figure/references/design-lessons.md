# Design lessons

## Habits seen in widely read figures

Each row was observed in the figure named. Open the figures again for the current task; this table is a prompt for looking, not a replacement.

| Habit | Seen in | Why it helps |
|---|---|---|
| Real input at one end, real output at the other | YOLO Fig. 2, DETR Fig. 1 and 2, SAM Fig. 4 | The reader sees what the method does before learning how |
| Shape size shows cost: a large encoder beside a small decoder | SAM Fig. 4 | The design argument is visible without a number |
| Labels of one to three words inside blocks | Transformer Fig. 1, SAM Fig. 4 | Blocks are scanned, not read |
| Learned queries or tokens drawn as small coloured squares | DETR Fig. 2, ViT Fig. 1 | Sets and sequences look like sets and sequences, and colour links them to outputs |
| Titled column groups (backbone, encoder, decoder, heads) | DETR Fig. 2 | Gives a map before the detail |
| One colour per module type or modality | Transformer Fig. 1, CLIP Fig. 1 | Repetition becomes recognisable |
| Numbered panels when the idea has stages | CLIP Fig. 1 | Sets the reading order for more than one flow |
| The raw signal drawn as itself | wav2vec 2.0 Fig. 1, AST Fig. 1 | The modality is clear at a glance |
| A detail panel for the one repeated block | ViT Fig. 1 | Keeps the overview clean |

## Layout patterns

**Left-to-right pipeline** (full width). Best when data is transformed in stages.

```text
[input] -> [ frozen ] -> [repr] -> [trained] -> [signals] -+-> [output A]
           encoder                  head                    +-> [output B]
```

**Two paths over one input** (comparison is the idea). Align the paths vertically so differences line up.

```text
              +-> [ old path ] -> [result]
[shared input]|
              +-> [ new path ] -> [result]     [reference under both]
```

**Training and inference** (the idea differs between them). Two numbered panels, same positions for shared modules.

**Column-width vertical stack.** For a single column, flow top to bottom and keep at most four stages.

Rough full-width budget at 7 in: input 0.8, encoder 0.85, representation 0.4, head 1.0, signals 1.0, outputs 2.0, gaps 0.15 each.

## Failures to avoid

| Failure | What to do instead |
|---|---|
| Boxes holding sentences or parameter lists | Few words in the box, detail in the caption |
| A legend explaining box styles | Label the groups directly |
| Connectors that wrap back across the figure | Reorder so flow goes one way |
| A decorative squiggle or hand-drawn curve standing for data | Plot the real signal, or draw no signal |
| The same number in the figure, the caption, and the text | Keep it where it is needed once |
| A wide drawing shrunk into one column | Redraw at the column size, or make it full width |
| Every module the same size and weight | Let size and fill carry the contrast |
| An example picked because the method wins | State the selection rule; show errors too |
| Threshold or decision lines crossing labels | Move the label to a panel title |

## Printed text

Body labels 7 to 8 pt, panel titles about 8 pt, nothing below 6.5 pt, sub- and superscripts no smaller than about 4.5 pt. Match the paper's typeface (Times for IEEE) and keep text horizontal.

## Caption

1. What flows from left to right.
2. Which parts are trained and which are fixed.
3. Where the shown data comes from.
4. How the example was chosen.
5. One takeaway visible in the figure, with no claim the figure does not show.

## Placement

Full width, top of a page:

```latex
\begin{figure*}[t]
  \includegraphics[width=\textwidth]{figures/fig_overview.pdf}
  \caption{...}\label{fig:overview}
\end{figure*}
```

`figure*` cannot appear on the first page of a two-column paper. For a teaser under the authors in IEEEtran, attach it to the title block. Check that the venue allows a teaser, and compile to confirm the figure is numbered 1: the title block can be typeset more than once, which advances the counter.

```latex
\usepackage{capt-of}
\usepackage{etoolbox}
\makeatletter
\apptocmd{\@maketitle}{%
  \centering\includegraphics[width=\textwidth]{figures/fig_overview.pdf}
  \setcounter{figure}{0}%
  \captionof{figure}{...}\label{fig:overview}\par\vspace{6pt}
}{}{\errmessage{teaser figure not attached}}
\makeatother
```
