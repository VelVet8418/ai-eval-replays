# 三份 3FS 改动能否一起使用？

[English](README.md) · [测试结果](checks.json) · [源码和 Git 对象](source.json) · [3FS 许可](../NOTICE-3FS.txt)

在这三份改动中，只有[最终重试失败时报告异常](../relax.patch)已经提交到 [#539](https://github.com/deepseek-ai/3FS/pull/539)。[同步模型约束](../bounds/README.zh-CN.md)和[加快盘对统计](../traffic/README.zh-CN.md)是独立候选。组合实验不含预检。

每个平台从 [721c286b](https://github.com/deepseek-ai/3FS/tree/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement) 的 `deploy/data_placement` 目录中提取 55 个原始文件，依次尝试全部六种应用顺序。每种顺序都使用新的临时副本，先后执行三次 `git apply --check` 和三次实际应用。最终 57 个文件的内容逐一相同。先应用 #539 最终异常处理改动的两种顺序中，第一步的全部 55 个文件也与 [PR 提交](https://github.com/deepseek-ai/3FS/tree/484f321937d1bb0f50d278e30967e8fb473f1c4f/deploy/data_placement)一致。三份改动共影响五条路径，其中两份改动涉及同一文件的不同方法。

| 每端独立复验 | Linux | Windows |
|---|---:|---:|
| 最终内容相同的应用顺序 | 6/6 | 6/6 |
| 组合后通过的 pytest 项目 | 102 | 101 |
| 自动入口或直接校验，含 6 次缓存复用 | 10 | 10 |
| 上述小样例的活动约束行数 | 1,484 | 1,484 |
| 与单独应用约束修复一致的布局数 | 465/465 | 465/465 |
| 两种公式的网格约束合计 | 15,435,436 | 15,435,436 |

确认六种顺序得到相同内容后，每个平台执行一轮完整测试和一轮网格。Windows 排除了 `tests/test_blocksdesign_r.py`。[小样例](probe.py)还在十次直接调用中核实每个单元格仅被读取一次，共 296 次。对[网格](../bounds/grid.json)中的每份布局，核对成员关系、评分、放宽参数、实际约束上下界、行数、变量、固定位置和违规数。乘积模型 271,769 行、线性化模型 15,163,667 行，违规数均为零。输入使用满足对称性设置的重编号布局。[独立的编号问题](../bounds/symmetry/REVIEW.md)仍需单独处理。组合测试没有衡量生产性能。

## 复现

在完整实验仓库的当前目录执行 `python -I -B -S -X utf8 verify.py`，可离线复核回执和合计。要重新应用补丁并运行原生模型，请准备上述固定版本的干净源码，将 `BASE` 替换为其绝对路径。第一条命令只依赖标准库和 Git，后面三条需要布局测试环境。实测版本为 Python 3.12.4、Pyomo 6.8.0、pytest 8.2.1 和 HiGHS 1.14.0。

~~~sh
python -I -B -S -X utf8 replay.py BASE orders
python -B -X utf8 replay.py BASE tests
python -B -X utf8 replay.py BASE grid0
python -B -X utf8 replay.py BASE grid1
~~~

两个分片交替处理 233 和 232 份布局。保留的 `probe.py` 开头提到早期独立测试用的 `combine.py`，本版由 `replay.py BASE tests` 直接调用，复现不需要其他驱动脚本。每次命令输出一个 JSON 记录，运行后清理临时副本，保留用户的工作树和分支。
