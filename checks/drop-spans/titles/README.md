# Can the same answer text describe two different lists?

[Try all 24 pairs](https://velvet8418.github.io/ai-eval-replays/checks/drop-spans/?lang=en) · [Fixed-input DROP study](../) · [Prompts](study.py) · [Responses and usage](responses.json) · [Grades](scores.json)

One selected book has the title `Amber, Indigo`. Another panel selects two books, `Amber` and `Indigo`. When the instruction requires comma-separated titles without quotes, both panels can return exactly the same answer. A parser with only the reply has no way to tell which list it came from. The question or passage can still carry that information.

This follow-up used **new synthetic passages**, separate from the fixed validation replay. Eight vocabulary sets and three ways to place boundaries give 24 pairs. Within a pair, the two lists differ but joining them with `", "` gives the same text. Each of the 48 questions received three instructions, once each, in a shuffled four-worker batch. The open condition asks for exact titles in order without specifying punctuation.

| Requested format | Pairs with identical text out of 24 | Base EM / 48 | DROP, one string / 48 | DROP, split on comma-space / 48 | DROP, decoded array / 48 |
|---|---:|---:|---:|---:|---:|
| Open | 5 | 25 | 8 | 15 | — |
| Comma and space | 24 | 48 | 8 | 16 | — |
| JSON array | 0 | 0 | 8 | 16 | 48 |

All 48 JSON arrays decoded to the expected titles in order. Passing the untouched JSON string to a plain text scorer discards that advantage. The splitter column literally applies `text.split(", ")` even to JSON. It is a diagnostic for a format-blind parser. The final column instead uses `json.loads` on array replies before giving one element per title to the DROP callback. The fixed reference strings in the base comparison always use comma and space.

## Provenance and limits

On 28 December 2026 UTC the Zhipu Coding Plan endpoint received 144 English prompts. The requested identifier was `glm-4.7`. **All responses reported `glm-5.3-flash`.** The record preserves both identifiers. The first call was retained in the sample, followed by the remaining 143. There were no retries or missing responses. All completions reported `stop`. Reported usage was 15,123 input and 8,338 completion tokens, 23,461 in total. Temperature was 0, maximum tokens 512 and streaming was off. Only final answers and token counts are retained per ID.

The two hosts regraded the same responses. They did not independently generate them. The isolated LightEval callbacks, versions and import substitutions are described in the [parent study](../). Each synthetic question has one structured reference with no alternatives. These deliberately ambiguous cases measure information lost in formatting. They cannot estimate collision rates on DROP or compare model quality. Only the synthetic prompts were sent to the model.

Use the standard library to reconstruct the prompts, validate response pairing and calculate all grades independently. The vocabulary has no numbers or articles. The independent scorer can therefore try every alignment directly. To compare with the actual pinned callbacks, use the parent's optional dependencies and third-party code in a disposable environment. No replay needs API access.

```sh
python -I -B -S -X utf8 audit_titles.py
python -I -B -S -X utf8 test_titles.py
python -I -B -S -X utf8 grade.py --fetch --site ../site
```

Replace `--fetch` with `--sources DIR` to use the three source trees described in the parent study.

## 中文摘要

24 对题目分别对应两份不同的书名列表。要求用逗号加空格连接时，24 对回答都完全相同。没指定分隔符时有 5 对相同。要求 JSON 数组时没有一对相同，48 条都能解码回原书名。若把数组当原始文本交给通用精确匹配器，48 条都会失分。这组题有意让书名内部的逗号和分隔符重合，不能外推真实数据中的出现比例。
