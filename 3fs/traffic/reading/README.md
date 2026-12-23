# Can a reader distinguish the timed phases?

[中文实验记录](README.zh-CN.md) · [Inputs and scoring key](questions.json) · [Recorded labels](labels.jsonl) · [Timing study](../README.md)

We gave the same 24 synthetic Chinese claims to one model using two descriptions of the placement measurements. The short and detailed descriptions yielded 23 and 24 correct, valid responses respectively. All 23 claims with valid answers in both conditions agreed with the preset key. The remaining response was invalid under the short description. This difference does not establish a benefit from using more detail.

Claim 11b asked whether building **and populating** the model both happen outside the peer-count timer. The short version mentioned a prebuilt model without explicitly stating when values were populated. We retain the original scoring key and flag the ambiguity. The published timing guide states both steps.

There were 48 independent calls to glm-5.3-flash with at most two in flight and no retries. Only the description, a single statement and the instruction were sent per call. No human readers were involved. These labels cannot establish performance, authenticate individual responses or predict how people will read the page.

From this directory, `python -I -B -S -X utf8 verify.py --timings ../timings.csv` checks the question digest, order, saved labels and selected timing claims offline.
