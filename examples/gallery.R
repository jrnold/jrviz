# Render the plot-style canonical figures with ggplot2 (>= 4.0), light and dark.
# Usage: Rscript examples/gallery.R [OUT_DIR]   (default examples/out; run from the repo root)

library(ggplot2)
source("skills/plot-style/assets/themes/theme_plot_style.R")

args <- commandArgs(trailingOnly = TRUE)
out <- if (length(args)) args[[1]] else "examples/out"
dir.create(out, showWarnings = FALSE, recursive = TRUE)

z66 <- 0.954
z95 <- 1.960
effects <- data.frame(
  arm = c("Variant C", "Variant D", "Variant B"),
  est = c(-0.3, 0.9, 1.8),
  se = c(0.41, 0.58, 0.61)
)
effects$arm <- factor(effects$arm, levels = effects$arm[order(effects$est)])
effects$focus <- effects$arm == "Variant B"

set.seed(142)
weeks <- 1:12
series <- rbind(
  data.frame(week = weeks, series = "Control", rate = 4 + cumsum(rnorm(12, 0, 0.05))),
  data.frame(
    week = weeks,
    series = "Variant B",
    rate = 4 + seq(0, 1.8, length.out = 12) + rnorm(12, 0, 0.08)
  ),
  data.frame(
    week = weeks,
    series = "Variant C",
    rate = 4 + seq(0, -0.3, length.out = 12) + rnorm(12, 0, 0.08)
  )
)

signed <- function(x) {
  prefix <- c("−", "", "+")[sign(x) + 2]
  ifelse(is.na(x), NA, paste0(prefix, abs(x)))
}
size <- plot_style_tokens$targets$web

for (mode in c("light", "dark")) {
  pal <- plot_style_colors(mode)
  txt <- plot_style_text_colors(mode)
  control <- plot_style_tokens$control
  control_text <- plot_style_tokens$control_text[[mode]]

  p_eff <- ggplot(effects, aes(y = arm, colour = focus)) +
    plot_style_null_line(0, axis = "x", mode = mode) +
    geom_linerange(aes(xmin = est - z95 * se, xmax = est + z95 * se), linewidth = 1 / .pt) +
    geom_linerange(aes(xmin = est - z66 * se, xmax = est + z66 * se), linewidth = 3.5 / .pt) +
    geom_point(aes(x = est), size = 2.6) +
    scale_colour_manual(values = c(`TRUE` = pal[[1]], `FALSE` = control), guide = "none") +
    scale_x_continuous(labels = signed) +
    labs(
      title = "Variant B raises conversion by 1.8pp",
      subtitle = paste(
        "Difference in 28-day conversion vs control (pp), new web users,",
        "Sep 2026, n = 15,000"
      ),
      x = "Difference vs control (pp)",
      y = NULL,
      caption = paste(
        "Points: estimates. Thick and thin bars: 66% and 95% confidence intervals for the",
        "mean difference (Welch t).\nSource: experiment exp-142"
      )
    ) +
    theme_plot_style(mode, base_size = size$base_size, grid = "x")
  plot_style_save(
    p_eff,
    file.path(out, sprintf("gg-effects-%s.png", mode)),
    target = "web",
    height = 330 / 96
  )

  ends <- series[series$week == 12, ]
  p_ser <- ggplot(series, aes(week, rate, colour = series)) +
    geom_line(linewidth = 2 * 96 / 72 / .pt) + # 2 pt, matching the matplotlib and Vega-Lite lines
    geom_text(
      data = ends,
      aes(label = series),
      hjust = 0,
      nudge_x = 0.25,
      fontface = "bold",
      size = size$base_size / .pt,
      colour = c(control_text, txt[[1]], txt[[2]])
    ) +
    scale_colour_manual(
      values = c(Control = control, `Variant B` = pal[[1]], `Variant C` = pal[[2]]),
      guide = "none"
    ) +
    scale_x_continuous(breaks = c(1, 4, 8, 12), limits = c(1, 14.4)) +
    scale_y_continuous(labels = function(x) sprintf("%.1f%%", x)) +
    labs(
      title = "Variant B pulled ahead from week 3",
      subtitle = "Weekly conversion rate (%), new web users, Jul to Sep 2026",
      x = "Week",
      y = NULL
    ) +
    theme_plot_style(mode, base_size = size$base_size)
  plot_style_save(p_ser, file.path(out, sprintf("gg-series-%s.png", mode)), target = "web")
}
cat("wrote ggplot2 figures to", out, "\n")
