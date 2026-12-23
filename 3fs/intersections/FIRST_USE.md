# Check a layout you downloaded

Use the named release ZIP that includes this guide. Extract it and open a terminal in 3fs/intersections. The checker needs Python 3.10+ and the standard library. It runs offline.

## Can I use five disks per group on ten disks?

Open index.html, choose 10 disks and group width 5, then select **Download layout JSON**. Save layout-10-5.json beside layouts.py or supply its full path in quotes.

~~~sh
python -I -B -S -X utf8 layouts.py --layout layout-10-5.json
~~~

Look for **scope = single**, v = 10 and k = 5. The checker verifies six groups (b), three appearances per disk (r), and all 45 unordered disk pairs (pairs). Each pair must occur together at least once (L = 1) and at most twice (U = 2). A pass establishes feasibility for this default EC first window only. Later retries, switch constraints and runtime are outside this check.

Each file holds one JSON object with exactly three fields. Here is a complete example for three disks.

~~~json
{"v":3,"k":2,"groups":[[0,1],[0,2],[1,2]]}
~~~

The page numbers disks from 1. JSON starts at 0. Keep each group sorted with distinct integer disk IDs, and keep the list of groups in lexicographic order. Repeated groups occupy separate slots.

## Why does an open window have no download?

Look up both v and k in [classifications.csv](classifications.csv). A witness provides a layout. A rectangle or impossible result points to an exclusion. In [initial.csv](initial.csv), open means only that the rectangle check did not rule out this window. For example, both (10, 5) and (30, 6) give 30 on each side of that check. The [matching argument](THIRTY.md) rules out (30, 6). A failed file check alone cannot establish impossibility.

## Did I check the right file?

With no arguments, layouts.py checks the bundled archive. An output reporting **374 layouts** describes that archive. Always supply **--layout** for a single file. Older releases could silently ignore a positional filename. With this version, a bare filename or misspelled option exits with code 2. A missing file, malformed JSON or invalid layout exits with code 1. Success exits with code 0.

To check the bundled layouts, reproduce the full classification and run the CLI regression tests, respectively, run these commands in the same directory.

~~~sh
python -I -B -S -X utf8 layouts.py
python -I -B -S -X utf8 classify.py --check
python -I -B -S -X utf8 cli_test.py
~~~

## What prompted this change?

An AI developer agent used the public v0.2.0 release in a fresh context. It independently counted 14,637 group slots and 95,490 pairs across 374 layouts. After duplicating a disk in the first group for (10, 5), the agent passed the file as a positional argument. The old command ignored it, checked the archive and exited successfully. The [regression tests](cli_test.py) cover that input mistake and verify every bundled layout through the new single-file function. This was an offline exercise with no human participants.

## 中文速查

下载布局 JSON，放在 v0.2.1 或更新版的 3fs/intersections 目录中。打开终端进入该目录，按上面的命令传入文件名。10 盘、每组 5 盘的输出应显示 scope 为 single、6 组、每盘 3 组、45 对盘。页面从 1 开始编号，文件从 0 开始。

不传参数会检查 374 份内置布局。缺少文件、重复盘或非法 JSON 退出 1，直接写文件名或把选项拼错退出 2。单份文件失败只说明这份数据不合格。要看首窗有无解，请按盘数和组宽查询最终分类表。
