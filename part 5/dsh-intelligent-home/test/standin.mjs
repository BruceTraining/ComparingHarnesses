// standin.mjs: a stand-in for OpenRouter, for looking at what dsh puts in front of a model.
// It speaks the OpenAI chat-completions streaming protocol on 127.0.0.1:8090, it needs no key, it costs
// nothing, and it records every request in run/standin_requests.jsonl (the run folder is ignored by git).
//
//   node test/standin.mjs                                   (leave it running in 1 Terminal window)
//   echo "Who are you?" | OPENROUTER_API_KEY=none DSH_HOME=$PWD/dsh/home dsh home --patch test/standin.patch.yml
//
// With no script in the message, it answers with a description of the request: the words of the system
// prompt, the tools, the identity files, the reasoning effort, and the output limit. A message can also
// carry a tiny script, which is how the guide's test runs make it call a tool:
//   CALL <tool> <json>   call that tool (1 CALL per step, in order)
//   SAY <text>           the final answer, once every CALL has a result ({RESULT} becomes the tool results)
// A file named mode.txt next to the log can inject failures: stream_error_once, http_502, slow.
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'
const LOG = process.env.STANDIN_LOG || 'run/standin_requests.jsonl'
fs.mkdirSync(path.dirname(LOG), { recursive: true })
const MODE = path.join(path.dirname(LOG), 'mode.txt')
const PORT = Number(process.env.STANDIN_PORT || 8090)
let n = 0
const sse = (res, obj) => res.write(`data: ${JSON.stringify(obj)}\n\n`)
const chunk = (model, delta, finish = null) => ({ id: 'standin', object: 'chat.completion.chunk', created: 1, model, choices: [{ index: 0, delta, finish_reason: finish }] })
const text = m => typeof m.content === 'string' ? m.content : (m.content || []).map(p => p.text || '').join('\n')
http.createServer((req, res) => {
  let body = ''
  req.on('data', c => body += c)
  req.on('end', async () => {
    n++
    let j = {}; try { j = JSON.parse(body) } catch {}
    fs.appendFileSync(LOG, JSON.stringify({ n, url: req.url, headers: req.headers, body: j }) + '\n')
    const mode = fs.existsSync(MODE) ? fs.readFileSync(MODE, 'utf8').trim() : ''
    if (mode === 'http_502') { res.writeHead(502, { 'content-type': 'application/json' }); return res.end('{"error":{"message":"bad gateway","code":502}}') }
    res.writeHead(200, { 'content-type': 'text/event-stream' })
    const model = j.model || 'unknown'
    if (mode === 'stream_error_once') { fs.unlinkSync(MODE); sse(res, { error: { message: 'Provider returned error', code: 502 } }); return res.end('data: [DONE]\n\n') }
    const msgs = j.messages || []
    const tools = (j.tools || []).map(t => t.function?.name)
    // the script is read from the newest user message that has one (so each turn of a session has its own)
    const users = msgs.filter(m => m.role === 'user').map(text)
    const scripted = [...users].reverse().find(u => /^(CALL|SAY) /m.test(u)) || ''
    const lastScriptIdx = msgs.map(m => m.role === 'user' && text(m) === scripted).lastIndexOf(true)
    const calls = [...scripted.matchAll(/^CALL (\S+) (\{.*\})\s*$/gm)].map(m => ({ name: m[1], args: m[2] }))
    const say = (scripted.match(/^SAY (.*)$/m) || [])[1]
    const results = msgs.slice(lastScriptIdx + 1).filter(m => m.role === 'tool').map(text)
    if (mode === 'stream_error_after_tool' && results.length > 0) { sse(res, { error: { message: 'Provider returned error', code: 502 } }); return res.end('data: [DONE]\n\n') }
    if (mode === 'slow') await new Promise(r => setTimeout(r, 6000))
    if (results.length < calls.length) {
      const c = calls[results.length]
      const name = tools.includes(c.name) ? c.name : tools.find(t => t.endsWith('__' + c.name))
      if (!name) { sse(res, chunk(model, { role: 'assistant', content: `I have no tool named ${c.name}.` })); sse(res, chunk(model, {}, 'stop')) }
      else { sse(res, chunk(model, { role: 'assistant', content: null, tool_calls: [{ index: 0, id: 'call_' + n, type: 'function', function: { name, arguments: c.args } }] })); sse(res, chunk(model, {}, 'tool_calls')) }
    } else {
      // With no script, describe what dsh put in front of the model. That is what the bench is for.
      const sys = text(msgs.find(m => m.role === 'system') || { content: '' })
      const files = [...users.join('\n').matchAll(/^Instructions from: (.+)$/gm)].map(m => m[1])
      const task = users.filter(u => !u.startsWith('<system-reminder>') && !u.startsWith('Current runtime context')).pop() || ''
      const seen = `STAND-IN MODEL ${model}. System prompt: ${sys.split(/\s+/).filter(Boolean).length} words, starting "${sys.replace(/\s+/g, ' ').slice(0, 120)}". ` +
        `Tools (${tools.length}): ${tools.join(', ') || 'none'}. Identity files: ${files.join(', ') || 'none'}. ` +
        `Reasoning effort: ${j.reasoning?.effort ?? 'not set'}. Output limit: ${j.max_completion_tokens ?? j.max_tokens ?? 'not set'}. You said: ${task.trim().slice(0, 80)}`
      const answer = say !== undefined ? say.replace('{RESULT}', results.join(' ')) : (results.length ? results.join(' ') : seen)
      sse(res, chunk(model, { role: 'assistant', content: answer })); sse(res, chunk(model, {}, 'stop'))
    }
    sse(res, { id: 'standin', object: 'chat.completion.chunk', created: 1, model, choices: [], usage: { prompt_tokens: 10, completion_tokens: 3, total_tokens: 13 } })
    res.end('data: [DONE]\n\n')
  })
}).listen(PORT, '127.0.0.1', () => console.log(`stand-in model server on 127.0.0.1:${PORT}`))
