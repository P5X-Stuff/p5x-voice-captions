const assert = require('node:assert/strict')
const test = require('node:test')
const version = require('../build/version.cjs')

const runs = ['push', 'workflow_dispatch', 'pull_request', 'push', 'push'].map((event, i) => ({
  event, id: i + 10, run_number: i + 5,
  created_at: i === 4 ? '2027-01-01T00:00:00Z' : '2026-12-31T23:59:59Z'
}))

function calculate(run, tags = []) {
  const actions = { getWorkflowRun: async () => ({ data: run }) }
  return version({
    context: { runId: run.id },
    github: { rest: { actions }, paginate: async () => runs },
    exec: { getExecOutput: async () => ({ stdout: tags.join('\r\n') }) }
  })
}

test('push and PR builds share a UTC counter, ignoring releases and later runs', async () => {
  assert.equal(await calculate(runs[0]), '2026.12.31-1')
  assert.equal(await calculate(runs[2]), '2026.12.31-2')
  assert.equal(await calculate(runs[3]), '2026.12.31-3')
  assert.equal(await calculate(runs[4]), '2027.1.1-1')
})

test('release tags use the next available revision for the exact date', async () => {
  const tags = ['v2026.12.30', 'v2026.12.31-1']
  assert.equal(await calculate(runs[1], tags), '2026.12.31')
  tags.push('v2026.12.31')
  assert.equal(await calculate(runs[1], tags), '2026.12.31.1')
  tags.push('v2026.12.31.9', 'v2026.12.31.10')
  assert.equal(await calculate(runs[1], tags), '2026.12.31.11')
})
