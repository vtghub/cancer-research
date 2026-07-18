import type { RunSummary } from '../api/client'

const STYLES: Record<RunSummary['status'], string> = {
  pending: 'bg-gray-200 text-gray-800 dark:bg-gray-700 dark:text-gray-200',
  running: 'bg-blue-200 text-blue-800 dark:bg-blue-900 dark:text-blue-200',
  completed: 'bg-green-200 text-green-800 dark:bg-green-900 dark:text-green-200',
  failed: 'bg-red-200 text-red-800 dark:bg-red-900 dark:text-red-200',
}

export function RunStatusBadge({ status }: { status: RunSummary['status'] }) {
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${STYLES[status]}`}>
      {status}
    </span>
  )
}
