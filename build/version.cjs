module.exports = async ({ github, context, exec }) => {
  const { data: run } = await github.rest.actions.getWorkflowRun({
    ...context.repo, run_id: context.runId
  })
  const day = run.created_at.slice(0, 10)
  const date = day.split('-').map(Number).join('.')

  if (run.event === 'workflow_dispatch') {
    const { stdout } = await exec.getExecOutput('git', ['tag', '--list', 'v' + date + '*'])
    let next = 0
    for (const tag of stdout.trim().split(/\r?\n/)) {
      if (tag === 'v' + date) next = Math.max(next, 1)
      const prefix = 'v' + date + '.'
      if (tag.startsWith(prefix) && /^\d+$/.test(tag.slice(prefix.length))) {
        next = Math.max(next, Number(tag.slice(prefix.length)) + 1)
      }
    }
    return next ? date + '.' + next : date
  }

  // Order by workflow run number, independent of job start order or retries.
  const runs = await github.paginate(github.rest.actions.listWorkflowRuns, {
    ...context.repo, workflow_id: run.workflow_id, created: day, per_page: 100
  })
  const builds = runs.filter(r => ['push', 'pull_request'].includes(r.event)
    && r.created_at.startsWith(day) && r.run_number <= run.run_number)
  if (!builds.some(r => r.id === run.id)) throw Error('Run missing from daily history')
  return date + '-' + builds.length
}
