# 123 至 131 节点的 12 份 3FS 布局样例

[English](CATALOG.md) · [在线查询](https://velvet8418.github.io/ai-eval-replays/3fs/scale/) · [离线页面](index.html) · [CSV 汇总](catalog.csv) · [模型回读记录](readback.json)

在本目录用 Python 3.9 或更高版本运行。离线工具只依赖标准库，请保留同目录的 `basis.json`、`seeds.json`、`catalog.csv`。第一条命令重建全部布局并比对 CSV。加上 `list` 可直接输出重算结果。导出可选一种或两种格式，文件名必须尚未使用。

```sh
python -I -B -S -X utf8 catalog.py
python -I -B -S -X utf8 catalog.py export 127 --json layout.json --matrix layout.txt
python -I -B -S -X utf8 catalog.py check --matrix layout.txt
python -I -B -S -X utf8 catalog.py check --json layout.json
python -I -B -S -X utf8 catalog.py export 127 --degree 30 --matrix r30.txt
python -I -B -S -X utf8 test_catalog.py
```

JSON 的 `v` 是节点数，`k` 固定为 5，`r` 是每个节点参加的组数。`groups` 包含 b = vr/5 个互不重复的五元组，节点从 0 编号。矩阵行对应节点，列对应组，每行是 b 个连续的 ASCII 0 或 1。SHA-256 按每行末尾均有 LF 的矩阵计算，输入允许 CRLF。校验会检查维度、组成员、节点度数、每个无序节点对的共同出现次数是否落在 4r/(v−1) 向下和向上取整之间。检查器只支持这 12 种参数组合。125 节点、r = 31 时，本工具要求 [1,1]，EC 首窗的名义范围为 [0,1]，固定的总次数使每一对都必须出现一次。其他合格布局也可通过，需要确认同一矩阵时请比对摘要。文件或内容错误返回 1，参数用法错误返回 2。

**参数选择。** 9 组采用固定版本 EC 的自动参数，即 1 至 99 中首个满足 vr 被 5 整除且 4r ≥ v−1 的 r。127 节点默认 r = 35，共 889 组，7,112 对出现一次，889 对出现两次。手动 r = 25 和 30 分别有 1,651 对和 381 对未覆盖，手动 r = 40 覆盖全部节点对。仅 vnext CR 的自动选参要求 r ≥ v−1，超出这里的搜索范围。三组手动参数均使用 EC 构造器回读。单独的[原生模型检查](receipt.json)只覆盖一个 vnext CR 实例，即 127 节点、显式指定 r = 35。本次没有实测集群、求解速度或恢复吞吐量。

多数样例将起始组按模 v 平移。125 节点取五元域三维空间的 31 个方向，枚举仿射直线，点编号为 25x + 5y + z。130 节点先将起始组分别乘以 1、81、61 后平移，再在模 13 的每个剩余类中补入十点子系统的组。127/35 与[模型校验](SIZES.md)共用起始组。

## 可选的上游回读

准备[固定版本源码](https://github.com/deepseek-ai/3FS/tree/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement)并安装模型依赖后，在完整仓库的 scale 目录执行 `python -B -X utf8 readback.py PATH_TO_SOURCE`。脚本复用 `native.py` 和 `../precheck/source.json` 核对源码摘要，逐项比对 `load_incidence_matrix_from_txt` 从 1 编号的回读结果与脚本根据 JSON 另行构建的参照，调用 `validate_shape`，再核对有序节点对的共同出现次数分布。12 例合计 10,262 组、51,310 个成员关系、192,084 个有序节点对。3FS 读取器只接收 TXT 矩阵。这里没有构建或求解 Pyomo 实例。
