import { useParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import ReactMarkdown from 'react-markdown'
import { api } from '../api/client'
import { RunStatusBadge } from '../components/RunStatusBadge'
import { ScoreCard } from '../components/ScoreCard'

const IN_FLIGHT = new Set(['pending', 'running'])

export function RunDetailPage() {
  const { runId } = useParams<{ runId: string }>()

  const runQuery = useQuery({
    queryKey: ['runs', runId],
    queryFn: () => api.getRun(runId!),
    enabled: !!runId,
    refetchInterval: (query) => (query.state.data && IN_FLIGHT.has(query.state.data.status) ? 2000 : false),
  })

  if (runQuery.isLoading) return <p className="p-8 text-gray-500">Loading...</p>
  if (runQuery.isError || !runQuery.data) return <p className="p-8 text-red-600">Run not found.</p>

  const run = runQuery.data

  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <Link to="/" className="text-sm text-indigo-600 dark:text-indigo-400">
        &larr; Back to dashboard
      </Link>

      <header className="mt-4 mb-6 flex items-center justify-between">
        <h1 className="text-xl font-semibold">{run.gene_list.join(', ')}</h1>
        <RunStatusBadge status={run.status} />
      </header>

      {IN_FLIGHT.has(run.status) && (
        <p className="mb-4 text-sm text-gray-500">
          Still working -- this page refreshes automatically.
        </p>
      )}

      {run.status === 'failed' && (
        <p className="mb-4 rounded border border-red-300 bg-red-50 p-3 text-sm text-red-700 dark:border-red-700 dark:bg-red-950 dark:text-red-300">
          {run.error_message ?? 'The run failed for an unknown reason.'}
        </p>
      )}

      {run.results && (
        <>
          <div className="grid gap-4 sm:grid-cols-2">
            {run.results.scores.map((score) => (
              <ScoreCard key={`${score.entity_id}-${score.scorer}`} score={score} />
            ))}
          </div>

          {run.results.reports.markdown && (
            <div className="prose prose-sm dark:prose-invert mt-8 max-w-none">
              <ReactMarkdown>{run.results.reports.markdown}</ReactMarkdown>
            </div>
          )}
        </>
      )}
    </div>
  )
}
