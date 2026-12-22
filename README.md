# Who bears the reset delay when Treasury reopens a floating-rate note?

Zirun Nie · Qiuzhen College, Tsinghua University · 18 December 2026 · v1.0

[Paper](paper.pdf) · [Interactive event ledger](https://ghoulrabbit.github.io/treasury-reopening-lockouts/) · [Source](paper.tex) · [Replication](REPLICATION.md) · [Run record](REPRODUCED.txt) · [Citation](CITATION.cff)

## Accrual differences for Treasury floaters with a common index

How can two Treasury floaters on the same bill index accrue different rates?

At a reopening the same note is sold again. New units receive the same coupon as old units but pay accrued interest up to the day before settlement. A delay of three days therefore changes net interest for the earlier principal by three daily differences and for the incoming principal by one. Later units pay for all three on their own invoice.

* The 2014–September 2026 panel has 51 original issues and 104 reopenings. A calendar retaining the designated rate through settlement matches every reopening invoice and 2,348 published daily rows. Releasing on settlement loses 23 invoice matches.
* Of 33 skipped auctions, 29 change accrual. The sum of absolute event changes, net of accrued-interest receipts, is $2.45 million. Earlier principal accounts for 83.05%. These are nominal cash flows at fixed clean prices. The analysis makes no inference about profits or changes in funding costs.
* Each subsequent invoice records all earlier changes. Only the last day can remain outside this record under the timing model. Varying the six unobserved active endpoints on fixed cohort faces gives sharp extremes of −$711,830.51 and −$373,442.09, rounded to cents.
* For a prospective common coupon, adjusting by the incoming principal share of each frozen invoice increment is uniquely cash-balancing on all paths and minimax for squared loss. The paper solves the absolute-dollar problem with two active windows and any number of zero-shock sales. It gives a finite tree optimization for longer sequences.

## Tables and provenance

[Events](results/events.csv) · [Invoice evidence](results/invoices.csv) · [Same-day comparisons](results/paired.csv) · [Sharp bounds](results/bounds.csv) · [Weights](results/weights.csv) · [Stress cases](results/stress.csv)

The [Treasury term sheet](https://www.treasurydirect.gov/files/laws-and-regulations/auction-regulations-uoc/frn-term-sheet.pdf) and [public Treasury data queries](data/sources.json) give the starting point. The study addresses a cash-flow question related to the lockout in Le and Zhu’s [pricing and debt-management analysis](https://www.mit.edu/~zhuh/LeZhu_FRN.pdf). This independent project has no Treasury affiliation.

## 浮息国债续发时的重置日期与利息分摊

美国浮息国债续发时，利率晚重置一天，谁会承担差额？

同一只债券续发时，老券和新券按相同的票息付息。新买家交割时先补交此前的应计利息，交割当天的利息留在下一次账单里。本文用后续账单检验交割日计息，给出最后六个缺失端点下的精确界，再求固定当期账单、各批本金共用票息时的调整规则。金额按名义现金流计算，保持净价不变。

## Citation

Nie, Zirun (2026). *Who bears the reset delay when Treasury reopens a floating-rate note?* Research preprint, version 1.0. [Fixed release](https://github.com/GhoulRabbit/treasury-reopening-lockouts/tree/v1.0).

I initiated the research program and requested reproducible public-data studies. Astra, an AI assistant from OpenAI, formulated the question, reviewed the sources, developed the proofs, performed the empirical work and checks, and wrote and revised the paper. See the Acknowledgment.
