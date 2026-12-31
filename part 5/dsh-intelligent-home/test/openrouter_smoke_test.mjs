#!/usr/bin/env node
// OpenRouter smoke test for the DeepSeek Harness (dsh) 0.2.2-rc.5.
//
// What it answers: do a Qwen model and Kimi K3 work through OpenRouter on dsh,
// with and without the settings the guide plans to use?
//
// How to run, from the home folder (Node.js 24.9 or later):
//   cd ~/dsh-intelligent-home
//   read -rs OPENROUTER_API_KEY && export OPENROUTER_API_KEY     (this script never prints the key)
//   node test/openrouter_smoke_test.mjs
//
// What it does: makes the folder run/or-test (ignored by git), with a dsh home of its own, and
// runs 9 short headless runs with the home's pinned dsh. Cost: well under 1 US dollar.
// It writes run/or-test/openrouter_test_results.md. Your 2 real dsh homes are not touched.
// The test profile keeps 1 harmless built-in tool, todo_write (2 of the runs call it), and it has no
// shell, no file tools, no web tools, and no goal rows. Every prompt is fixed, and it is in this file.
// With OPENROUTER_BASE_URL set, the PASS and FAIL marks mean nothing: only real models can earn them.
//
// Options (environment variables):
//   QWEN_MODEL=qwen/qwen3.8-flash   KIMI_MODEL=moonshotai/kimi-k3
//   DSH_BIN=/path/to/dsh            (use this binary, not ./node_modules/.bin/dsh)
//   OPENROUTER_BASE_URL=http://...  (test mode: send requests to a mock server)

import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'

const QWEN = process.env.QWEN_MODEL || 'qwen/qwen3.8-flash'
const KIMI = process.env.KIMI_MODEL || 'moonshotai/kimi-k3'
const ROOT = path.resolve('run', 'or-test')
const HOME = path.join(ROOT, 'dsh-home')        // a private DSH_HOME, so your real ~/.dsh is not touched
const WORK = path.join(ROOT, 'workspace')
const VERSION = '0.2.2-rc.5'

if (!process.env.OPENROUTER_API_KEY) { console.error('Set OPENROUTER_API_KEY first.'); process.exit(2) }
fs.mkdirSync(WORK, { recursive: true })

// ---- 1. the pinned harness of the home ----
const dsh = process.env.DSH_BIN || path.resolve('node_modules', '.bin', 'dsh')
if (!fs.existsSync(dsh)) { console.error(`No dsh at ${dsh}. Run this from ~/dsh-intelligent-home, after Part 4.`); process.exit(2) }

// ---- 2. the environment for every run ----
const env = { ...process.env, DSH_HOME: HOME, DSH_TELEMETRY_DISABLED: '1' }
delete env.DEEPSEEK_API_KEY                      // the test must not be able to bill a DeepSeek key

function run(args, input) {
  const t0 = Date.now()
  const r = spawnSync(dsh, args, { cwd: WORK, env, input, encoding: 'utf8', timeout: 180_000, maxBuffer: 64 * 1024 * 1024 })
  return { status: r.status, signal: r.signal, stdout: r.stdout || '', stderr: r.stderr || '', seconds: ((Date.now() - t0) / 1000).toFixed(1) }
}

// Make the test profile once, from the headless template.
run(['ortest', '--from-default-profile', 'headless', '--dump-config'])
const patchFile = path.join(HOME, 'profiles', 'ortest', 'cordis.patch.yml')
if (!fs.existsSync(path.dirname(patchFile))) { console.error('The profile folder was not created. Is dsh installed?'); process.exit(2) }

// ---- 3. profile patches ----
const baseUrlLine = process.env.OPENROUTER_BASE_URL ? `        baseURL: ${process.env.OPENROUTER_BASE_URL}\n` : ''
const off = ids => ids.map(id => `- id: ${id}\n  disabled: true\n`).join('')
// Rows that are off in every test: uploads, the title call, the goal machinery, and every tool row but tool-todo.
const common = `- id: session-log-deepseek\n  config:\n    enabled: false\n` +
  off(['session-title-llm', 'tool-goal', 'goal-round-driver', 'command-goal', 'goal', 'tool-bash', 'tool-jobs', 'tool-web',
    'tool-fs', 'tool-fs-search', 'tool-subagent', 'tool-subagent-fork', 'tool-subagent-control', 'tool-working-directory',
    'tool-workflow', 'tool-skill', 'plan-mode', 'mcp-resources'])

function patch({ model, effort, tuned, thinkHard }) {
  // The llm-pi-ai row must exist, or dsh stops with NO_ADAPTER. Raw defaults = the route with no settings.
  let route = `- id: llm-pi-ai\n  config:\n    providers:\n      openrouter:${tuned || baseUrlLine ? '\n' + baseUrlLine : ' {}\n'}`
  if (tuned) route += `        reasoning: low\n        modelOverrides:\n          ${QWEN}:\n            maxTokens: 8192\n          ${KIMI}:\n            maxTokens: 16384\n`
  let def = `- id: agent-default-model\n  config:\n    provider: openrouter\n    model: ${model}\n`
  if (effort) def += `    reasoningEffort: ${effort}\n`
  let extra = ''
  if (thinkHard) extra = `- insert:\n    - id: tool-think-hard\n      name: '@deepseek-ai/dsh-tool-subagent'\n      config:\n        provider: spawn\n        toolName: think_hard\n        agentOptions:\n          provider: openrouter\n          model: ${KIMI}\n          reasoningEffort: high\n`
  fs.writeFileSync(patchFile, route + def + common + extra)
}

// ---- 4. one test = one headless run with --json ----
const results = []
function test(id, title, cfg, prompt, check, sessionId) {
  patch(cfg)
  const args = ['ortest', '--json']
  if (sessionId) args.push('--session-id', sessionId)
  const r = run(args, prompt + '\n')
  const events = r.stdout.split('\n').filter(Boolean).map(l => { try { return JSON.parse(l) } catch { return null } }).filter(Boolean)
  const final = (events.find(e => e.type === 'final') || {}).text || ''
  const end = events.filter(e => e.type === 'status' && e.phase === 'turn_end').pop()
  const err = end?.reason?.error ? `${end.reason.error.code}: ${String(end.reason.error.message).slice(0, 300)}` : ''
  const tools = events.filter(e => e.type === 'tool_call').map(e => e.tool)
  const usage = events.filter(e => e.type === 'status' && e.phase === 'step_end' && e.usage).map(e => e.usage)
  const tokensIn = usage.reduce((a, u) => a + (u.inputTokens || 0), 0), tokensOut = usage.reduce((a, u) => a + (u.outputTokens || 0), 0)
  const ok = r.status === 0 && !err && check(final, tools)
  const row = { id, title, ok, exit: r.status, seconds: r.seconds, steps: usage.length, tokensIn, tokensOut, tools: tools.join(', '), final: final.slice(0, 160).replace(/\s+/g, ' '), error: err || (r.status !== 0 ? r.stderr.split('\n').filter(l => !l.includes('reasoning:')).join(' ').slice(0, 300) : '') }
  results.push(row)
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${id}  ${title}  (${r.seconds}s)${row.error ? '  ' + row.error : ''}`)
  return { sessionId: (events.find(e => e.type === 'session') || {}).sessionId, row }
}

const hello = 'Reply with the single word READY.'
const isReady = f => /ready/i.test(f)
const useTool = 'Call the todo_write tool 1 time, with 1 todo whose content is "check the electric bill" and whose status is "pending". Then reply with only the word DONE.'
const usedTool = (f, tools) => /done/i.test(f) && tools.includes('todo_write')

test('T1', `${QWEN}, raw defaults (no effort, default output limit)`, { model: QWEN }, hello, isReady)
test('T2', `${QWEN}, effort low, output limit 8192`, { model: QWEN, tuned: true }, hello, isReady)
test('T3', `${QWEN}, one tool call (todo_write)`, { model: QWEN, tuned: true }, useTool, usedTool)
const s = test('T4', `${QWEN}, session turn 1`, { model: QWEN, tuned: true }, 'Remember the word BLUEBIRD. Reply with only OK.', f => /ok/i.test(f))
if (s.sessionId) test('T5', `${QWEN}, session turn 2 (--session-id)`, { model: QWEN, tuned: true }, 'Which word did I ask you to remember? Reply with only that word.', f => /bluebird/i.test(f), s.sessionId)
test('T6', `${KIMI}, raw defaults (dsh sends effort none)`, { model: KIMI }, hello, isReady)
test('T7', `${KIMI}, effort high, output limit 16384`, { model: KIMI, tuned: true, effort: 'high' }, hello, isReady)
test('T8', `${KIMI}, one tool call (todo_write)`, { model: KIMI, tuned: true, effort: 'high' }, useTool, usedTool)
test('T9', `${QWEN} parent calls think_hard, child on ${KIMI}`, { model: QWEN, tuned: true, thinkHard: true },
  'Call the think_hard tool one time with this prompt: "What is 17 times 23? Reply with only the number." Then reply with only the number it gave you.',
  (f, tools) => f.includes('391') && tools.includes('think_hard'))

// ---- 5. the report ----
const esc = v => String(v).replace(/\|/g, '/')
let md = `# OpenRouter smoke test for dsh ${VERSION}\n\nDate: ${new Date().toISOString()}. Node ${process.version}, ${process.platform} ${process.arch}. Models: ${QWEN}, ${KIMI}.${process.env.OPENROUTER_BASE_URL ? ' TEST MODE: requests went to ' + process.env.OPENROUTER_BASE_URL + '.' : ''}\n\n`
md += `| Test | What | Result | Exit | Seconds | Steps | Tokens in | Tokens out | Tools called | Final text | Error |\n|---|---|---|---|---|---|---|---|---|---|---|\n`
for (const r of results) md += `| ${r.id} | ${esc(r.title)} | ${r.ok ? 'PASS' : 'FAIL'} | ${r.exit} | ${r.seconds} | ${r.steps} | ${r.tokensIn} | ${r.tokensOut} | ${esc(r.tools)} | ${esc(r.final)} | ${esc(r.error)} |\n`
md += `\nPassed: ${results.filter(r => r.ok).length} of ${results.length}.\n\nNext, by hand: open the OpenRouter activity page and compare its token counts for these requests with the "Tokens in" and "Tokens out" columns.\n`
const report = path.join(ROOT, 'openrouter_test_results.md')
fs.writeFileSync(report, md)
console.log(`\nPassed ${results.filter(r => r.ok).length} of ${results.length}. Report: ${report}`)
