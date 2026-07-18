import type { SignalScore } from '../api/client'

const LABEL_STYLES: Record<string, string> = {
  high_risk_signal: 'border-red-400 dark:border-red-600',
  moderate_risk_signal: 'border-amber-400 dark:border-amber-600',
  low_risk_signal: 'border-green-400 dark:border-green-600',
  insufficient_data: 'border-gray-300 dark:border-gray-600',
}

export function ScoreCard({ score }: { score: SignalScore }) {
  const borderClass = LABEL_STYLES[score.label ?? ''] ?? 'border-gray-300 dark:border-gray-600'
  const subSignals = score.explanation.sub_signals ?? {}
  const geneRole = score.explanation.gene_role

  return (
    <div className={`rounded-lg border-2 p-4 ${borderClass}`}>
      <div className="flex items-baseline justify-between">
        <h3 className="text-lg font-semibold">{score.entity_id}</h3>
        <span className="font-mono text-xl">{score.score.toFixed(3)}</span>
      </div>
      <p className="text-sm text-gray-500 dark:text-gray-400">{score.label}</p>

      <dl className="mt-3 space-y-1 text-sm">
        {Object.entries(subSignals).map(([name, value]) => (
          <div key={name} className="flex justify-between gap-4">
            <dt className="text-gray-500 dark:text-gray-400">{name}</dt>
            <dd className="font-mono">
              {value === null || value === undefined
                ? '—'
                : typeof value === 'number'
                  ? value.toFixed(3)
                  : String(value)}
            </dd>
          </div>
        ))}
      </dl>

      {geneRole && (
        <p className="mt-3 text-sm text-gray-600 dark:text-gray-300">
          <span className="font-medium">{geneRole.role}</span> &mdash; {geneRole.mechanism}
        </p>
      )}
    </div>
  )
}
