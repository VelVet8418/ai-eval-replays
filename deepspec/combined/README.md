# DeepSpec · both converter changes in a complete checkout

[PR #100](https://github.com/deepseek-ai/DeepSpec/pull/100) stops reading at a positive row limit. [PR #101](https://github.com/deepseek-ai/DeepSpec/pull/101) cleans up the output of a failed conversion. **Both local merge orders produced the same 94-file tree and passed all five regression methods.** Windows and Linux agreed on the exact method that failed or passed in every row.

| Converter under test | Tracked files | Tests copied in for the comparison | Limit tests | Output tests | Total passed |
|---|---:|---|---:|---:|---:|
| [Base 005e03b](https://github.com/deepseek-ai/DeepSpec/commit/005e03b81cec38b7da6399833d609ee89a2587f2) | 92 | Both files | 0/2 | 1/3 | 1/5 |
| [#100 at 8515edd](https://github.com/deepseek-ai/DeepSpec/commit/8515eddcdefc31f4dbdbd4cebd9a47266d029b4c) | 93 | Output tests | 2/2 | 1/3 | 3/5 |
| [#101 at c033f0d](https://github.com/deepseek-ai/DeepSpec/commit/c033f0dd0c322166133e2ba84c1816fcb510a232) | 93 | Limit tests | 0/2 | 3/3 | 3/5 |
| #100 then #101 | 94 | None | 2/2 | 3/3 | 5/5 |
| #101 then #100 | 94 | None | 2/2 | 3/3 | 5/5 |

The passing baseline test protects a pre-existing file. The limit tests check the unread part of an iterator and the first record of a second shard. The two other output tests check a failure before the first row and a retry after an invalid second row. Each PR passed all the tests it shipped. The single-PR rows above also include the other PR's test file to make the denominator constant.

## Try it offline

Run in the [repository root](../../) with Python 3.11 or newer and Git 2.28 or newer. Use the full source ZIP or a checkout. No model, site packages, dataset download or GPU is required.

~~~sh
python -I -B -S -X utf8 deepspec/combined/verify.py
python -I -B -S -X utf8 deepspec/combined/test_offline.py
~~~

The first command should report **1, 3, 3, 5, 5**. The second changes the records in memory and checks that 23 discrepancies are rejected. The [MIT license](../inputs/LICENSE) covers the original DeepSpec converter. The two test fixtures are the exact files submitted in [#100](test_eval_dataset_limit.py.txt) and [#101](test_eval_dataset_output.py.txt), stored as text to keep them out of unrelated test discovery.

1. [Rebuild the converter](../merge-orders/verify.py) from its original file and two patches. Both three-way merges produce an identical 12,212-byte converter. Applying the second standalone patch with no merge base fails in either order because its surrounding lines have changed.
2. Reconstruct the five Git tree IDs with the converter, the test files and [blob IDs of the original 92 paths](base.json). The index records the unchanged files by ID. Their contents are unnecessary for this step. The merged tree ID is `89c5c3c966e0d2e7dc3f9cd1b96c9dafb10f2db3` in both orders. Local merge commit IDs differ because the order and commit metadata differ.
3. Run the five test methods for each converter in a fresh Python process, including subtests for limits 1, 2, 3 and None. Compare the outcomes with [Windows](windows.json) and [Linux](linux.json). The Windows record includes each subtest result. The Linux record reports the enclosing method. Only limit 1 failed within that method on the base and #101.
4. The offline run reconstructs tree identities and runs the tests against the relevant three files. The original captures used complete worktrees. The offline checker does not fetch the rest of DeepSpec or rerun the unrelated imports described below.

## A discovery check that matters

In either complete merge checkout, run the tests from the DeepSpec root.

~~~sh
python -B -S -X utf8 -m unittest discover -s tests -v
~~~

The final five method names must match both fixtures. Omitting `-s tests -v` also printed `Ran 5 tests` on both hosts. That command exited 1 and executed **zero** converter methods. With site packages disabled, four DeepSpec package imports required torch and one required numpy. Each import failure counted as a discovery error. Explicitly naming the tests directory gave five converter methods and exit 0. The tests use temporary JSONL files and local substitutes for dataset requests.

The [Windows capture](windows.json) used Python 3.12.4 and Git 2.48.1. The [Linux capture](linux.json) used Git 2.34.1 and Python 3.11.14, 3.12.4, 3.13.11 and 3.14.2. Linux ran both discovery commands across all five trees. Windows used a method-level runner on all five and checked both commands on both merges. The two orders are repeated controls. This is evidence for the converter and five methods at the linked commits. It does not certify the rest of the package, live mergeability, production data or hardware performance.

For cases outside these tests see [nonpositive limits](../), [read-ahead](../read-ahead/) and [seven simulated writer faults](../merge-orders/). Prepared with assistance from OpenAI Codex.

## 中文复验说明

两份 PR 的测试可以共存。原基线加两份测试通过 1/5，任一单独投稿加另一份的测试均通过 3/5。每份投稿自身附带的测试都通过。两种合并顺序均产生相同的 94 文件树，无需补测试即可通过 5/5。它们是本地组合验证，上游状态请看原 PR。

在完整合并目录中使用上面的 `-s tests -v` 命令。关闭 site 后从仓库根目录默认发现，也会报告 5 项，实际均是缺少 torch 或 numpy 的导入错误。离线复验使用原始文件和补丁重建转换器，按清单还原整棵 Git 树的标识，实际运行两份新增测试。没有运行全库或 GPU 测试。
