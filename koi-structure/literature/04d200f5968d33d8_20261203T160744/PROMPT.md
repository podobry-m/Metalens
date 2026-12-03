Use the skill `literature-cluster-orchestrator` (.cursor/skills/literature-cluster-orchestrator/SKILL.md).

Run the full multi-agent protocol (partition → worker findings → cross-judgments → orchestrator clusters + Related Work) for this staged literature job.

## Research question
How can high-numerical-aperture metalenses be improved?

## Staged inputs (already selected by the user)
- Papers JSON: `C:\Users\podob\Documents\tree\Metalens\koi-structure\literature\04d200f5968d33d8_20261203T160744\input.json`
- Output directory: `C:\Users\podob\Documents\tree\Metalens\koi-structure\literature\04d200f5968d33d8_20261203T160744/`
- run_id: `04d200f5968d33d8_20261203T160744`
- query_hash: `04d200f5968d33d8` (question fingerprint only — not the directory name)

## Selected papers (9)
1. A Metalens with a Near-Unity Numerical Aperture
   2018 · Ramón Paniagua-Domínguez, Ye Feng Yu, Egor Khaidarov, Sumin Choi, Victor Leong, Reuben M. Bakker, Xinan Liang, Yuan Hsing Fu, Vytautas Valuckas, Leonid A. Krivitsky, Arseniy I. Kuznetsov
   https://doi.org/10.1021/acs.nanolett.8b00368
2. Immersion Meta-Lenses at Visible Wavelengths for Nanoscale Imaging
   2017 · Wei Ting Chen, Alexander Y. Zhu, Mohammadreza Khorasaninejad, Zhujun Shi, Vyshakh Sanjeev, Federico Capasso
   https://doi.org/10.1021/acs.nanolett.7b00717
3. Metalenses with Polarization‐Insensitive Adaptive Nano‐Antennas
   2022 · Jianchao Zhang, Haowen Liang, Yong Long, Yongle Zhou, Qian Sun, Qinfei Wu, Xiao Fu, Emiliano R. Martins, Thomas F. Krauss, Juntao Li, Xue‐Hua Wang
   https://doi.org/10.1002/lpor.202200268
4. Anti-aliased metasurfaces beyond the Nyquist limit
   2025 · Seokwoo Kim, Joohoon Kim, Kyungtae Kim, Minsu Jeong, Junsuk Rho
   https://doi.org/10.1038/s41467-024-55095-z
5. Shape optimization for high efficiency metasurfaces: theory and implementation
   2024 · Paulo Dainese, Louis Marra, Davide Cassara, Ary Portes, Jaewon Oh, Jun Yang, Alfonso Palmieri, Janderson Rocha Rodrigues, Ahmed H. Dorrah, Federico Capasso
   https://doi.org/10.1038/s41377-024-01629-5
6. Toward High‐Efficiency Ultrahigh Numerical Aperture Freeform Metalens: From Vector Diffraction Theory to Topology Optimization
   2022 · Di Sang, Mingfeng Xu, Mingbo Pu, Fei Zhang, Yinghui Guo, Xiong Li, Xiaoliang Ma, Yunqi Fu, Xiangang Luo
   https://doi.org/10.1002/lpor.202200265
7. Large-Scale Parametrized Metasurface Design Using Adjoint Optimization
   2021 · Mahdad Mansouree, Andrew McClung, Sarath Samudrala, Amir Arbabi
   https://doi.org/10.1021/acsphotonics.0c01058
8. Ultrahigh Numerical Aperture Metalens at Visible Wavelengths
   2018 · Haowen Liang, Qiaoling Lin, Xiangsheng Xie, Qian Sun, Yin Wang, Lidan Zhou, Lin Liu, Xiangyang Yu, Jianying Zhou, Thomas F Krauss, Juntao Li
   https://doi.org/10.1021/acs.nanolett.8b01570
9. Inverse design enables large-scale high-performance meta-optics reshaping virtual reality
   2022 · Zhaoyi Li, Raphaël Pestourie, Joon-Suh Park, Yao-Wei Huang, Steven G. Johnson, Federico Capasso
   https://doi.org/10.1038/s41467-022-29973-3

## Required outputs (write under the output directory)
Follow the skill storage contract exactly:
- `input.json` is already written — read papers + abstracts from it (fetch PDF/HTML text when useful)
- `workers/wXX_findings.json`, `workers/wXX_judgments.json`
- `findings.json`, `similarity.json`
- `related_work.draft.md`, then critic→revise → `related_work.md`, `rw_critique.json`, `report.md`
- In `report.md` / cluster UI: each paper under a cluster must show **TLDR**, **answer to the question**, and **quotes** (from findings)
- `index.json` (machine-readable manifest for the UI; include both `run_id` and `query_hash`)
- Upsert this run into `../index.json` keyed by **`run_id` only** (never replace other history rows that share the same question / query_hash)

Do not invent paper titles. Every selected paper must land in a primary cluster.
Related Work must be continuous survey prose with contrast across groups
(`[1, 2, 3]` vs `[4, 5]`), never one paragraph/heading per cluster.
After the draft Related Work, run the RW Critic (does it answer the research question?)
and revise from the comments (up to 2 rounds) before finalizing `report.md`.
When finished, leave `report.md` ready for the Literature page to poll and render.
