---
type: llm
weight: 3
focus: {source: file, path: out/tickets.vl.json}
---
This is a Vega-Lite spec. PASS only if ALL hold: (1) it is valid-looking Vega-Lite v5 JSON with inline data for six areas; (2) bars are horizontal (area on y, count on x) and sorted by count, largest first; (3) the count axis is not truncated (no scale domain or zero:false that starts above 0); (4) a title or subtitle states what is counted, the period and n (2,113); (5) no legend is used for a single series. FAIL naming the first condition that fails.
