import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type RunSummary } from '../api/client'
import { useAuth } from '../hooks/useAuth'
import { RunStatusBadge } from '../components/RunStatusBadge'

const IN_FLIGHT: RunSummary['status'][] = ['pending', 'running']

export function DashboardPage() {
  const { user, logout } = useAuth()
  const queryClient = useQueryClient()
  const [genesInput, setGenesInput] = useState('')

  const seedGenesQuery = useQuery({ queryKey: ['seed-genes'], queryFn: api.seedGenes })

  const runsQuery = useQuery({
    queryKey: ['runs'],
    queryFn: api.listRuns,
    // Keep polling while anything is still pending/running so status updates
    // without a manual refresh -- this is how the UI "watches" a Celery job.
    refetchInterval: (query) =>
      query.state.data?.some((run) => IN_FLIGHT.includes(run.status)) ? 2000 : false,
  })

  const createRunMutation = useMutation({
    mutationFn: (genes: string[]) => api.createRun(genes),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['runs'] }),
  })

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    const genes = genesInput
      .split(',')
      .map((g) => g.trim())
      .filter(Boolean)
    const seedGenes = seedGenesQuery.data?.genes ?? []
    createRunMutation.mutate(genes.length > 0 ? genes : seedGenes)
    setGenesInput('')
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-8">
      <header className="mb-8 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Cancer Research Engine</h1>
        <div className="flex items-center gap-3 text-sm text-gray-500">
          <span>{user?.email}</span>
          <button onClick={() => logout()} className="text-indigo-600 dark:text-indigo-400">
            Log out
          </button>
        </div>
      </header>

      <form onSubmit={handleSubmit} className="mb-8 flex gap-2">
        <input
          type="text"
          value={genesInput}
          onChange={(e) => setGenesInput(e.target.value)}
          placeholder={`Genes, comma-separated (default: ${(seedGenesQuery.data?.genes ?? []).join(', ')})`}
          className="flex-1 rounded border border-gray-300 px-3 py-2 dark:border-gray-600 dark:bg-gray-800"
        />
        <button
          type="submit"
          disabled={createRunMutation.isPending}
          className="rounded bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {createRunMutation.isPending ? 'Submitting...' : 'Run analysis'}
        </button>
      </form>

      <h2 className="mb-3 text-lg font-medium">Your runs</h2>
      {runsQuery.isLoading && <p className="text-gray-500">Loading...</p>}
      {runsQuery.data?.length === 0 && (
        <p className="text-gray-500">No runs yet -- submit one above to get started.</p>
      )}
      <ul className="space-y-2">
        {runsQuery.data?.map((run) => (
          <li key={run.id}>
            <Link
              to={`/runs/${run.id}`}
              className="flex items-center justify-between rounded border border-gray-200 px-4 py-3 hover:bg-gray-50 dark:border-gray-700 dark:hover:bg-gray-800"
            >
              <span>{run.gene_list.join(', ')}</span>
              <span className="flex items-center gap-3">
                <span className="text-xs text-gray-400">
                  {new Date(run.created_at).toLocaleString()}
                </span>
                <RunStatusBadge status={run.status} />
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}
