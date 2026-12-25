// Offline, synthetic replay for openai/openai-agents-js#3149.
// Run this outside the SDK repository against the two pinned npm packages.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Socket } from 'node:net';
import { Agent, MemorySession, RequestUsage, run, setTracingDisabled } from '@openai/agents-core';
import { OpenAIChatCompletionsModel, OpenAIResponsesModel, OpenAIResponsesCompactionSession } from '@openai/agents-openai';

setTracingDisabled(true);
let connections = 0;
const blocked = () => { connections++; throw new Error('This experiment uses in-process clients only'); };
globalThis.fetch = blocked;
Socket.prototype.connect = blocked;
const versions = {};
for (const pkg of ['agents-core', 'agents-openai']) {
  versions[pkg] = JSON.parse(readFileSync(new URL('./node_modules/@openai/' + pkg + '/package.json', import.meta.url))).version;
  assert.equal(versions[pkg], '0.25.0');
}
const variants = { omitted: undefined, zero: 0, sum: 158, custom: 197, absent: undefined };
function counts(text, kind) {
  if (kind === 'absent') return {};
  const usage = text ? { prompt_tokens: 105, completion_tokens: 53 } : { input_tokens: 105, output_tokens: 53 };
  if (kind !== 'omitted') usage.total_tokens = variants[kind];
  return { usage };
}
function values(u) { return [u.inputTokens, u.outputTokens, u.totalTokens]; }
async function replay(path, kind) {
  const stream = path.endsWith('stream');
  const chat = path.startsWith('chat');
  const compact = path.startsWith('compact');
  const failure = path.endsWith('failure');
  const actions = [];
  const isCompaction = { active: false };
  const sentinel = new Error('simulated local replacement failure');
  const compactStore = new MemorySession();
  const clear = compactStore.clearSession.bind(compactStore);
  let before;
  compactStore.clearSession = async () => {
    if (failure && isCompaction.active) {
      isCompaction.active = false;
      before = await compactStore.getItems();
      throw sentinel;
    }
    return clear();
  };
  const message = { type: 'message', id: 'msg_example', status: 'completed', role: 'assistant',
    content: [{ type: 'output_text', text: 'hi', annotations: [] }] };
  const client = {
    baseURL: 'http://localhost',
    responses: {
      async create(req) {
        actions.push('responses.create');
        assert.equal(Boolean(req.stream), stream);
        const response = { id: 'resp_example', object: 'response', created_at: 0, status: 'completed', model: 'gpt-4.1',
          output: [message], ...(compact ? { usage: { input_tokens: 7, output_tokens: 3, total_tokens: 10 } } : counts(false, kind)) };
        if (!stream) return response;
        return (async function* () {
          yield { type: 'response.created', response: { ...response, status: 'in_progress', output: [] }, sequence_number: 0 };
          yield { type: 'response.output_item.added', item: { ...message, content: [] }, output_index: 0, sequence_number: 1 };
          yield { type: 'response.output_text.delta', delta: 'hi', item_id: message.id, output_index: 0, content_index: 0, sequence_number: 2 };
          yield { type: 'response.output_item.done', item: message, output_index: 0, sequence_number: 3 };
          yield { type: 'response.completed', response, sequence_number: 4 };
        })();
      },
      async compact() {
        actions.push('responses.compact');
        isCompaction.active = true;
        return { id: 'cmp_example', object: 'response.compaction', created_at: 0, output: [
          { type: 'message', role: 'user', content: [{ type: 'input_text', text: 'compacted' }] }], ...counts(false, kind) };
      },
    },
    chat: { completions: { async create(req) {
      actions.push('chat.completions.create');
      assert.equal(Boolean(req.stream), stream);
      const common = { id: 'chatcmpl_example', created: 0, model: 'gpt-4.1' };
      if (!stream) return { ...common, object: 'chat.completion',
        choices: [{ index: 0, finish_reason: 'stop', message: { role: 'assistant', content: 'hi' } }], ...counts(true, kind) };
      return (async function* () {
        const base = { ...common, object: 'chat.completion.chunk' };
        yield { ...base, choices: [{ index: 0, delta: { role: 'assistant', content: 'hi' }, finish_reason: null }] };
        yield { ...base, choices: [{ index: 0, delta: {}, finish_reason: 'stop' }] };
        yield { ...base, choices: [], ...counts(true, kind) };
      })();
    } } },
  };
  const model = chat ? new OpenAIChatCompletionsModel(client, 'gpt-4.1') : new OpenAIResponsesModel(client, 'gpt-4.1');
  const agent = new Agent({ name: 'UsageCheck', model });
  let captured;
  agent.on('agent_start', ctx => { captured = ctx; });
  const session = compact ? new OpenAIResponsesCompactionSession({
    client, model: 'gpt-4.1', underlyingSession: compactStore, compactionMode: 'input', shouldTriggerCompaction: () => true,
  }) : undefined;
  let usage;
  try {
    const result = await run(agent, 'hello', { stream, session });
    if (stream) {
      for await (const _ of result) { /* drain all events */ }
      await result.completed;
    }
    assert.equal(result.finalOutput, 'hi');
    assert.ok(!failure);
    usage = result.state.usage;
  } catch (err) {
    if (err !== sentinel || !failure) throw err;
    assert.ok(before.length >= 2);
    assert.deepEqual(await compactStore.getItems(), before);
    usage = captured.usage;
  }
  assert.deepEqual(actions, compact ? ['responses.create', 'responses.compact'] :
    [chat ? 'chat.completions.create' : 'responses.create']);
  const entries = usage.requestUsageEntries ?? [];
  const components = kind === 'absent' ? [0, 0] : [105, 53];
  const comparison = new RequestUsage({ inputTokens: components[0], outputTokens: components[1], totalTokens: variants[kind] });
  assert.equal(comparison.totalTokens, variants[kind] ?? components[0] + components[1]);
  assert.deepEqual(values(usage).slice(0, 2), [components[0] + (compact ? 7 : 0), components[1] + (compact ? 3 : 0)]);
  return { path, kind, calls: actions, failure, aggregate: values(usage), requests: usage.requests,
    entries: entries.map(u => ({ endpoint: u.endpoint, counts: values(u) })), comparison: values(comparison),
    referenceTotal: comparison.totalTokens + (compact ? 10 : 0) };
}
const rows = [];
for (const path of ['responses', 'responses-stream', 'chat', 'chat-stream', 'compact', 'compact-failure']) {
  for (const kind of Object.keys(variants)) {
    try { rows.push(await replay(path, kind)); }
    catch (e) { console.error(path, kind); throw e; }
  }
}
assert.equal(connections, 0);
const report = { versions, connections, rows };
if (process.argv.includes('--check')) {
  assert.deepEqual(report, JSON.parse(readFileSync(new URL('./records.json', import.meta.url))));
  console.log('All 30 cases match the reference records. No network requests.');
} else {
  console.log(JSON.stringify(report, null, 2));
}
