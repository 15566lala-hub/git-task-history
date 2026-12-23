// Native Cordis plugin for local DeepSeek Harness sessions.
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'

export const name = 'git-task-history'
export const inject = ['agents', 'workingDirectory']

const script = fileURLToPath(new URL('./auto.py', import.meta.url))
const writes = new Set(['write', 'edit', 'apply_patch', 'bash', 'pwsh', 'powershell', 'shell'])
const fields = ['file_path', 'old_string', 'new_string', 'replace_all', 'content', 'input']

function deliver(python, payload) {
  return new Promise((resolve, reject) => {
    const child = spawn(python, ['-I', '-B', '-X', 'utf8', script,
      '--git-task-history-hook-v2', 'dsh'], {
      cwd: payload.cwd, windowsHide: true, timeout: 30000,
      stdio: ['pipe', 'ignore', 'pipe']
    })
    let warning = false
    child.stderr.on('data', () => { warning = true })
    child.stdin.on('error', reject)
    child.once('error', reject)
    child.once('close', code => code === 0 && !warning ? resolve() : reject(new Error('capture')))
    child.stdin.end(JSON.stringify(payload))
  })
}

export function apply(ctx, config = {}) {
  const python = config.python || (process.platform === 'win32' ? 'python.exe' : 'python3')
  const windows = new WeakMap()
  const pending = new WeakMap()

  function queue(agent, operation) {
    if (!agent) return Promise.resolve()
    const work = (pending.get(agent) || Promise.resolve()).then(operation).catch(() => {
      ctx.logger?.warn?.('Git Task History skipped an event. Check auto.py doctor.')
    })
    pending.set(agent, work)
    return work
  }

  async function tool(exec, point) {
    const { agent, name: toolName, callId } = exec
    // An explicit execution host uses another filesystem. Never snapshot a local lookalike.
    if (exec.host != null || !writes.has(toolName)) return
    const session = agent.session
    const turn = ctx.agents.turnBoundaryOf(session).lastTurn
    const cwd = await ctx.workingDirectory.ensure(agent, exec.signal)
    const base = { cwd, session_id: session.header.id, turn_id: String(turn) }
    if (point === 'PreToolUse') windows.set(agent, base)
    const args = exec.arguments || {}
    const input = Object.fromEntries(fields.filter(k => typeof args[k] === 'string' ||
      typeof args[k] === 'boolean').map(k => [k, args[k]]))
    await deliver(python, { ...base, hook_event_name: point, tool_name: toolName,
      tool_use_id: callId, tool_input: input })
  }

  function close(agent, event, turn) {
    return queue(agent, async () => {
      const base = windows.get(agent)
      if (!base || (turn != null && String(turn) !== base.turn_id)) return
      windows.delete(agent)
      await deliver(python, { ...base, hook_event_name: event })
    })
  }

  ctx.on('tools/pre-execute', async (exec, next) => {
    await queue(exec.agent, () => tool(exec, 'PreToolUse'))
    return next()
  })
  ctx.on('tools/post-execute', async (exec, result, next) => {
    if (!result?.isError) await queue(exec.agent, () => tool(exec, 'PostToolUse'))
    return next()
  })
  ctx.on('agent/turn-stopping', ({ agent, turn }) => close(agent, 'Stop', turn))
  ctx.on('agent/error', ({ agent, turn }) => { void close(agent, 'StopFailure', turn) })
  ctx.on('agent/status', ({ agent, status }) => {
    if (status === 'idle') void close(agent, 'Interrupt')
  })
  ctx.on('agent/disposed', ({ agent }) => { void close(agent, 'Interrupt') })
}
