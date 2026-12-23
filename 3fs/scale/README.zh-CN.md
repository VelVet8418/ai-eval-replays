# 123 至 131 个节点的五盘分组布局

[English](README.md) · [离线交互页](index.html) · [导出与文件格式](CATALOG.zh-CN.md) · [12 份布局汇总](catalog.csv) · [模型规模](SIZES.md) · [3FS 声明](../NOTICE-3FS.txt)

**127 个节点，每盘参加 35 个组。** 这份布局共有 889 个组。在 8,001 个无序盘对中，7,112 对同组一次，889 对同组两次。用浏览器打开本地 `index.html`，查询盘 0 和盘 2，可以看到它们共同参加了第 0 和第 144 组。切换到每盘 30 组，再查询盘 0 和盘 10，两盘从未同组。

## 离线试用

在完整仓库的本目录下使用 Python 3.10 或更新版本，保留相邻目录的[源码清单](../precheck/source.json)。以下命令只依赖标准库，无需服务器、Pyomo 或求解器。

~~~sh
python -I -B -S -X utf8 verify.py
python -I -B -S -X utf8 catalog.py export 127 --json layout.json --matrix layout.txt
python -I -B -S -X utf8 catalog.py check --matrix layout.txt
~~~

导出须使用尚不存在的文件名。预期输出的 CSV 数据行以 `127,5,35,auto,889,1,2,8001,0,7112,889` 开头。校验器只接受表中的 12 种参数组合，同一组参数下的其他合格布局也可通过。要确认是否为同一份布局，请比对标准化矩阵摘要。可另行执行 `python -I -B -S -X utf8 test_catalog.py` 运行[命令行测试](test_catalog.py)。

## 每盘组数如何确定

每组含五块盘，每盘恰好参加 `r` 个组。9 行 **auto** 对应固定版 vnext 的 EC 默认值。程序从 1 至 99 中选取首个使 `v*r` 能被 5 整除且 `4*r ≥ v−1` 的度数。**manual** 对应显式传给 EC 构造器的其他度数。标签描述度数与默认值的关系，手动输入默认值仍显示 auto。

| 127 个节点时的每盘组数 | 总组数 | 从未同组的盘对 | 同组一次的盘对 | 同组两次的盘对 |
|---|---:|---:|---:|---:|
| 25 手动 | 635 | 1,651 | 6,350 | 0 |
| 30 手动 | 762 | 381 | 7,620 | 0 |
| 35 自动 | 889 | 0 | 7,112 | 889 |
| 40 手动 | 1,016 | 0 | 5,842 | 2,159 |

四份布局都用满了每块盘分配的组数，但只有后两份覆盖所有盘对。**vnext 的 CR 自动选参对这 9 种节点数均找不到结果。** 该搜索要求 `r ≥ v−1`，上限仍为 99。显式指定度数会跳过这一步。这里的大规模 vnext CR 模型仅核验过 127 个节点、显式指定每盘 35 组这一例。

## 核验范围

- [verify.py](verify.py) 重建目录和页面，逐盘还原矩阵行，用每对盘所属组集合的交集重算同组次数，并核对文件摘要。12 例共有 10,262 个组、51,310 个成员关系和 96,042 个无序盘对。
- [回读记录](readback.json)覆盖 192,084 个有序盘对。固定版 3FS 读取文本矩阵并从 1 编号。[readback.py](readback.py) 另行解析从 0 编号的 JSON 作对照。此步骤检查文件兼容性、维度和盘对计数。
- [linear.py](linear.py) 对给定的 127 节点、每盘 35 组布局逐项核验 7,112,889 个辅助变量的乘积关系，并比对 [五份乘积模型记录](receipt.json)。Windows 与 Linux 的逐项结果完全一致。旧版 CR 初始窗口的解检查器接受了该布局，但有 **889 条原始上界约束未满足**。把原始上限从 1 提到 2 后，这些违反约束的情况全部消失。[模型分析](SIZES.md)解释了计数尺度差异，以及与第 95 号议题进行比较时的限制。
- [两台主机的记录](checks.json)各包含 440 个小型 Pyomo 模型的汇总。离线核验依据公式重算这些汇总。大型线性化模型的 21,355,685 条约束是导出前的计数，标量校验无需构造完整的大型线性化模型。

离线核验读取已存档的原生结果。若要重跑原生检查，请准备固定的[旧版](https://github.com/deepseek-ai/3FS/tree/8307bce16e4a4aaac4c76a9677746a5cc91b0fda/deploy/data_placement)和 [vnext](https://github.com/deepseek-ai/3FS/tree/721c286b1c0ae99b7d2540bf40e2f954514ea707/deploy/data_placement) 源码并安装模型依赖。记录采用 Python 3.12.4 和 Pyomo 6.8.0。大型乘积模型可能占用较多内存。将大写占位符替换为对应源码仓库的根目录，逐条运行。

~~~sh
python -B -X utf8 readback.py VNEXT
python -B -X utf8 native.py LEGACY legacy CR
python -B -X utf8 native.py LEGACY legacy CR --ub 1
python -B -X utf8 native.py LEGACY legacy EC
python -B -X utf8 native.py VNEXT vnext EC
python -B -X utf8 native.py VNEXT vnext CR
~~~

## 计时范围

[bench.py](bench.py) 展开已存储的起始组或构造仿射直线，随后校验布局并计算矩阵摘要。每台主机在同一进程中预热一轮，再计时 15 轮，每轮打乱 12 例的顺序。下表以毫秒为单位，先在每轮内对指定案例的生成与校验耗时求和，再对 15 个结果取中位数。

| 主机 | 每轮全部 12 例 | 仅 127 节点、每盘 35 组 |
|---|---:|---:|
| [Linux](bench-linux.json) | 68.401 | 4.528 |
| [Windows](bench-windows.json) | 187.722 | 13.744 |

用 `python -I -B -S -X utf8 bench.py --rounds 15` 可获取本机数据。计时包含所需起始组文件的读取，不含启动进程、导出布局、原生回读、建模或求解。这些静态检查也未测量恢复吞吐量或集群可靠性。
