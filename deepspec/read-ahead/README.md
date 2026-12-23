# How far does a one-row conversion read?

A 45-byte first record was valid in every fixture. With an invalid UTF-8 byte at
position 8,192 (one-based), all four converters raised UnicodeDecodeError before
returning a single line. Moving that byte one position later let #100 and the
local combination finish successfully. The base and #101 still asked for more
input and failed. This limits what a logical row cap can promise about malformed
bytes in the same file.

## Reproduce

From this directory with Git and CPython available, run

    python -I -B -S probe.py --check

Omit --check to print a fresh CSV. Two runs per platform gave identical CSV bytes with CPython 3.12.4
on Windows (Git 2.48.1.windows.1) and 3.10.12 on Linux (Git 2.34.1). The script uses the parent [replay](../README.md)
and its pinned source, blob checks and three-way merge. No dataset downloads
or installed packages are needed. Use --suite PATH to locate the parent replay
if the probe is stored separately.

## Method

Each converter runs at max_rows=1. An independent binary-line reader decodes
only the first nonblank record and checks it against a literal expected turn.
This defines a prefix-only reference for comparison. It imposes no upstream
requirement to accept files containing invalid UTF-8. Every successful output
must match that reference.

A separate native text read of the first record followed by 1 MiB of spaces
calibrates B, the raw file position immediately after the first line returns.
B was 8,192 here. In the first five cases the second line starts with enough
ASCII spaces to place the listed suffix at the given one-based byte position.

| Case | Suffix or layout | Observation |
| --- | --- | --- |
| json | Opening brace at B, then LF | #100 and combined skip the malformed JSON. |
| invalid_last | FF at B, then LF | All fail. #101 and combined remove the empty output. |
| invalid_next | FF at B+1, then LF | #100 and combined stop before fetching FF. |
| split_lead | C2 at B, then LF | The decoder buffers the incomplete lead byte. Only a further read exposes the invalid continuation. |
| valid | Another valid record at B | Base and #101 yield two records and write one. |
| sparse | First record alone, empty shard, two whitespace-only lines in shard three, FF and LF in shard four | Base and #101 open four files and return three lines before failure. #100 and combined open one file. |

FF and C2 denote hexadecimal bytes. Each case runs first with native input
handles, then with counters around the same native reader and row iterator.
The script checks identical exception class or success, exact output bytes or
absence, and the ordered list of local shard requests across the pair.

## Reading the CSV

Each row describes one case and converter. Requests count local path resolutions
in place of Hub calls. Opens count successful input file opens. Lines count
text lines returned, including whitespace. Records count parsed rows yielded
to the conversion loop. Output rows describe the file left on disk, where zero
means an empty file and absent means no file. Raw bytes sum final raw file
positions across sequential input handles, including on exceptions. This
measures local read-ahead. Physical disk traffic, network transfers and the
number of bytes successfully decoded remain unmeasured.

The exact snapshot depends on interpreter buffering. A different B may change
the CSV even when the qualitative behavior agrees. The fixtures isolate reader
behavior and give no estimate of how often corrupt data occurs.
