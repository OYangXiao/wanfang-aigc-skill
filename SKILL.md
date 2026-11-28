---
name: wanfang-aigc-optimizer
description: Offline Wanfang Wencha (万方文察 2026-11-02 model) AIGC detection simulator and targeted academic rewriting skill. Use when estimating AIGC risk scores on Chinese academic papers or rewriting flagged paragraphs (>50%) to under 30% while preserving citations, formulas, and facts.
---

# Wanfang Wencha AIGC Simulator & Optimizer

This skill packages empirically calibrated rules from 10+ real Wanfang Wencha (`jc.wanfangdata.com.cn/AIGCPaper` / `wencha.wanfangdata.com.cn/aigc`) detection experiments into two workflows:
1. **Offline AIGC Risk Scoring** (simulate Wanfang paragraph-level and overall AIGC percentage without spending money).
2. **Targeted Rewriting** (rewrite only `>50%` paragraphs to `0%` green while locking safe paragraphs untouched).

For the full empirical breakdown, calibration data, and copy-pasteable prompts, see [references/guide.md](references/guide.md).

## Workflow 1: Offline AIGC Risk Scoring

Evaluate each Chinese body paragraph (skip headings, tables, English abstract, and references) starting from a **base score of 20** (clamp to `0–99.9`):

**Risk Additions:**
- `+35`: Unrendered LaTeX in body text (e.g., `$V_0$`, `$\lambda$`)
- `+28`: Symmetric logic frames (`一方面…另一方面`, `不仅…还`, `既…又`, `虽然/虽说…但`, `从…端看…`, `不是…而是`)
- `+25`: Paragraph `>250` chars with no spoken/concessive transition
- `+25`: `>=2` semicolons (`；`) in parallel clauses, or `一是…二是…三是…` / `其一…其二…其三…`
- `+25`: AI "humanized" metadiscourse or synthesis endings (`还有一点必须承认`, `值得注意的是`, `综上所述`, `定位是…而不是…`, `落点在于`, `为…提供参考/依据`)
- `+18`: Nominalized long subjects (`…的引入，缓解了…`) or standard lit-review templates (`关于…`, `在…层面`, `XXX指出/阐明/揭示`)
- `+18`: `>=2` consecutive isomorphic data sentences (`指标 + 为/达/约 + 数值 + 单位`)
- `+15`: `>=2` AI buzzwords (`锚定`, `赋能`, `构筑`, `厘清`, `剖析`, `刻画`, `印证`, `契合`, `凸显`, `依托`, `亟待`, `审慎`, `闭环逻辑`)
- `+6`: Half-width spaces between Chinese and English/numbers (Pangu spacing)

**Risk Deductions:**
- `-25`: Verb-centered loose academic Chinese with natural transitions (`算下来`, `差得不小`, `会小一些`, `能补上`, `兜住底线`, `说不通`, `前提是…到位`)
- `-15`: Short paragraph (`65–160` chars) with zero semicolons
- `-15`: Varied sentence lengths (mixing `<=15` char short judgments with `>=40` char explanations) and no synthesis ending

**Threshold Calibration (Wanfang 50% Cliff):**
- `<=50` → `0% (不标识)`
- `51–84` → `64%–84% (一般疑似)`
- `>=85` → `85%–99.9% (显著疑似)`

## Workflow 2: Targeted Rewriting (Only `>50%` Paragraphs)

Lock all `0%` paragraphs untouched. For every `>50%` paragraph:
1. **Length**: Keep each paragraph `65–155` chars; split `>170`-char paragraphs into 2–3 short paragraphs.
2. **Zero semicolons & zero symmetry**: Remove all `；` parallelisms and symmetric frames.
3. **Register shift**: Replace formal lead-ins, nominalized subjects, AI buzzwords, and synthesis endings with verb-centered, natural spoken-academic Chinese.
4. **Formatting**: Remove Chinese–English/number half-width spaces and raw LaTeX.
5. **Fidelity**: Preserve 100% of numbers, years, formulas, table/figure refs, and `[x]` citations.
