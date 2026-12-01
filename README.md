# RebuttalAtlas

Find ICLR 2024–2025 papers with similar reviewer scores and concerns, then read the individual cases. RebuttalAtlas covers **18,593 sampled papers** and gives every paper a link to its OpenReview forum. The interface supports English, 简体中文 and 繁體中文.

[Open the archive](https://davidlee1115.github.io/rebuttal-atlas/) · [Public overview JSON](https://davidlee1115.github.io/rebuttal-atlas/data/overview.json) · [2024 paper records](https://davidlee1115.github.io/rebuttal-atlas/data/papers_2024.json) · [2025 paper records](https://davidlee1115.github.io/rebuttal-atlas/data/papers_2025.json)

## Try a historical group

Open **Historical Cohort Calculator** and keep the default settings for both years. The scores `5, 5, 6, 6` place the query in the **5.5 mean-score bucket**. With **LLM & Alignment** and **Weak or Missing Baselines** selected, **28 of 157 papers with a corroborated decision were accepted (17.8%)**. Choose **Inspect Matching Accepted Cases** to browse all 28.

One match is *From Tokens to Lattices*. Its reviewer scores averaged 5.4 and round to the 5.5 bucket. Its ICLR poster page links to the same OpenReview forum ID as the archive. Some OpenReview visits require browser verification. [ICLR poster](https://iclr.cc/virtual/2025/poster/28457) · [Original discussion](https://openreview.net/forum?id=md9qolJwLl)

![Live desktop calculator showing the selected group and 28 accepted out of 157](docs/launch/desktop.png)

## What counts toward a rate?

| Year | Sampled papers | Accepted | Rejected | Decided | Withdrawn | Desk rejects | Accepted / decided |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2024 | 7,193 | 2,246 | 3,404 | 5,650 | 1,524 | 19 | 39.8% |
| 2025 | 11,400 | 3,677 | 4,862 | 8,539 | 2,861 | 0 | 43.1% |
| Both years | **18,593** | **5,923** | **8,266** | **14,189** | **4,385** | **19** | **41.7%** |

These figures describe this archive’s sample. Each decided case has an acceptance or rejection supported by the source mirror and the Paper Copilot status list, joined by forum ID. Withdrawals and desk rejects appear separately. Historical groups use the selected year, score bucket, domain and concern together. With fewer than five decisions, the calculator shows the counts and withholds the percentage.

The review scores are those in the mirrors. The archive has no series of before-and-after rebuttal scores. A model labelled domains and concerns with access to the recorded outcome, so the rates cannot estimate the probability of acceptance for a new paper or the effect of a suggested revision.

## 中文使用示例

如果审稿人质疑基线，先找到被提出类似问题的论文，再看作者和评审具体讨论了什么。打开「历史分组计算器」，保留默认的两年样本和评分 `5, 5, 6, 6`，选择 LLM & Alignment 和基线偏弱或缺失。该组有 157 篇能核对录取或拒稿，其中 28 篇录取。点「查看该分组的录取论文」，即可逐篇看评分、模型标注和原论坛链接。[移动端案例截图](docs/launch/mobile.png)

两年共有 18,593 篇样本。14,189 篇有可交叉核对的录取或拒稿决定，4,385 篇撤稿、19 篇桌拒另计。41.7% 的分母是这 14,189 篇，不能代表全会录取率。领域和审稿意见由模型标注，分析也没有答辩前后的连续评分，因而不能由此推断改写答辩对一篇论文的作用。

## Sources and reuse

- **ICLR 2024.** The archive uses the `raw` split of smallari’s OpenReview mirror. The dataset card does not specify a licence for the compilation. Public case records carry metadata, model annotations and original forum links. Read the 2024 review passages at the source. [2024 dataset](https://huggingface.co/datasets/smallari/openreview-iclr2024-peer-reviews-RAW)
- **ICLR 2025.** The source is demfier’s ReviewerToo `iclr2025_full/train` mirror, labelled CC BY 4.0. The archive normalizes scores and whitespace, checks decisions, adds model annotations and includes short passages matched against the source. Each case links back to its discussion. [2025 dataset](https://huggingface.co/datasets/demfier/reviewertoo-iclr2025) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Paper status and original rights.** The status cross-check uses a pinned snapshot of Paper Copilot. OpenReview’s terms distinguish comment licensing, metadata dedication and article-specific rights. Check the relevant source when reusing material. [Status snapshot](https://github.com/papercopilot/paperlists/tree/6a411a913f80d4ddca813ce35e479949357b2f73/iclr) · [OpenReview terms](https://openreview.net/legal/terms)

## Run the published edition locally

The `gh-pages` branch contains the deployed application and the public JSON. To run the verified edition, serve the frozen Pages commit below with Python 3. This requires no API key. The historical pipeline in `main` predates the deployment’s revised denominator and case loader. [Frozen site files](https://github.com/DavidLee1115/rebuttal-atlas/tree/cfecd079032e16f0078c04358fb79b8817af6ceb)

```sh
git clone --single-branch --branch gh-pages https://github.com/DavidLee1115/rebuttal-atlas.git rebuttal-atlas-site
cd rebuttal-atlas-site
git switch --detach cfecd079032e16f0078c04358fb79b8817af6ceb
python3 -m http.server 8000 --bind 127.0.0.1
```

Open `http://127.0.0.1:8000/`. Browsing uses compact year indexes and loads case details on demand. The full-text checkbox loads the selected yearly JSON when you enter a query. [Chinese and English launch copy](docs/LAUNCH_POST.md)
