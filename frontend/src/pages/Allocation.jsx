import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle,
  Boxes,
  CheckCircle2,
  ClipboardList,
  Cpu,
  Eye,
  GitFork,
  Play,
  RefreshCw,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { api } from '../services'
import {
  REQUEST_STATUS,
  RESOURCE_TYPE,
  SOLVER_MODE,
} from '../constants/enums'
import {
  Button,
  Card,
  EmptyState,
  ErrorAlert,
  LoadingState,
  Modal,
  PageHeader,
  SeverityBadge,
  StatCard,
  StatusBadge,
} from '../components'

const RESOURCE_NAMES = {
  [RESOURCE_TYPE.BLANKETS]: 'Blankets',
  [RESOURCE_TYPE.WINTER_CLOTHES]: 'Winter Clothes',
  [RESOURCE_TYPE.FOOD]: 'Food',
}

const DEPOT_NAMES = {
  'DEP-0001': 'Connaught Place',
  'DEP-0002': 'Rohini',
  'DEP-0003': 'Dwarka',
}

const SOLVER_DESCRIPTIONS = {
  [SOLVER_MODE.HYBRID]: 'Tries optimal MILP solver with automatic greedy fallback',
  [SOLVER_MODE.GREEDY]: 'Deterministic priority-first greedy matching',
  [SOLVER_MODE.MILP]: 'Mixed-integer linear programming optimisation',
}

function formatDate(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

export default function Allocation() {
  const [solverMode, setSolverMode] = useState(SOLVER_MODE.HYBRID)
  const [plan, setPlan] = useState(null)
  const [editableLines, setEditableLines] = useState([])
  const [explanations, setExplanations] = useState({})
  const [explainingKey, setExplainingKey] = useState('')

  const [eligibleRequests, setEligibleRequests] = useState([])
  const [inventory, setInventory] = useState([])
  const [history, setHistory] = useState([])
  const [initialLoading, setInitialLoading] = useState(true)

  const [simulating, setSimulating] = useState(false)
  const [committing, setCommitting] = useState(false)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [selectedHistory, setSelectedHistory] = useState(null)

  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const loadContext = useCallback(async () => {
    const [reqRes, invRes, allocRes] = await Promise.all([
      api.requests.list(),
      api.inventory.list(),
      api.allocations.list(),
    ])
    const eligible = (reqRes.items || []).filter((r) =>
      [REQUEST_STATUS.APPROVED, REQUEST_STATUS.PARTIALLY_FULFILLED].includes(
        r.status,
      ),
    )
    return {
      eligible,
      inventory: invRes.items || [],
      history: allocRes.items || [],
    }
  }, [])

  useEffect(() => {
    let active = true

    loadContext()
      .then((res) => {
        if (!active) return
        setEligibleRequests(res.eligible)
        setInventory(res.inventory)
        setHistory(res.history)
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setError(err.message || 'Unable to load allocation data')
      })
      .finally(() => {
        if (active) setInitialLoading(false)
      })

    return () => {
      active = false
    }
  }, [loadContext])

  async function refreshAll() {
    setInitialLoading(true)
    setError('')
    try {
      const res = await loadContext()
      setEligibleRequests(res.eligible)
      setInventory(res.inventory)
      setHistory(res.history)
    } catch (err) {
      setError(err.message || 'Unable to load allocation data')
    } finally {
      setInitialLoading(false)
    }
  }

  async function simulateAllocation() {
    setSimulating(true)
    setError('')
    setSuccess('')
    setPlan(null)
    setEditableLines([])
    setExplanations({})

    try {
      const result = await api.allocations.simulate({ solver_mode: solverMode })
      setPlan(result)
      setEditableLines(
        (result.allocations || []).map((line, index) => ({
          ...line,
          _key: `${line.request_id}-${line.inventory_id}-${index}`,
          _max: line.quantity,
        })),
      )
    } catch (err) {
      setError(err.message || 'Allocation simulation failed')
    } finally {
      setSimulating(false)
    }
  }

  function updateLineQty(key, rawValue) {
    setEditableLines((prev) =>
      prev.map((l) => {
        if (l._key !== key) return l
        // Never above what the plan proposed (the backend also rejects it).
        const num = Math.min(
          l._max ?? Infinity,
          Math.max(1, Math.floor(Number(rawValue) || 1)),
        )
        return { ...l, quantity: num }
      }),
    )
  }

  // Unmet demand = what the solver left unmet + whatever the NGO trimmed or removed.
  const unmetNow = (() => {
    if (!plan) return []
    const totals = new Map()
    const add = (request_id, resource_type, qty) => {
      const k = `${request_id}|${resource_type}`
      const cur = totals.get(k) || { request_id, resource_type, quantity: 0 }
      cur.quantity += qty
      totals.set(k, cur)
    }
    ;(plan.unmet || []).forEach((u) => add(u.request_id, u.resource_type, Number(u.quantity) || 0))
    const kept = new Map(editableLines.map((l) => [l._key, Number(l.quantity) || 0]))
    ;(plan.allocations || []).forEach((line, index) => {
      const key = `${line.request_id}-${line.inventory_id}-${index}`
      const trimmed = line.quantity - (kept.has(key) ? kept.get(key) : 0)
      if (trimmed > 0) add(line.request_id, line.resource_type, trimmed)
    })
    return [...totals.values()].filter((u) => u.quantity > 0)
  })()

  function removeLine(key) {
    setEditableLines((prev) => prev.filter((l) => l._key !== key))
  }

  async function explainLine(line) {
    setExplainingKey(line._key)
    try {
      const req = eligibleRequests.find(
        (r) => r.request_id === line.request_id,
      )
      const item = req?.items?.find(
        (i) => i.resource_type === line.resource_type,
      )
      const inv = inventory.find((s) => s.inventory_id === line.inventory_id)
      const remainingQty = item
        ? item.quantity_requested - (item.quantity_allocated || 0)
        : line.quantity
      // The API rejects allocated > requested, so never send a smaller requested value
      const requestedQty = Math.max(remainingQty, line.quantity)

      const res = await api.ai.explain({
        request_id: line.request_id,
        resource_type: line.resource_type,
        priority_score: line.priority_score ?? 0,
        requested_quantity: requestedQty,
        allocated_quantity: line.quantity,
        available_quantity: inv?.quantity_available ?? line.quantity,
        solver_used: plan?.solver_used || solverMode,
      })

      setExplanations((prev) => ({
        ...prev,
        [line._key]: res.explanation || 'Explanation unavailable.',
      }))
    } catch (err) {
      setExplanations((prev) => ({
        ...prev,
        [line._key]: err.message || 'Could not generate explanation.',
      }))
    } finally {
      setExplainingKey('')
    }
  }

  async function commitAllocation() {
    if (!editableLines.length) {
      setError('There are no allocation lines to commit.')
      return
    }

    setConfirmOpen(false)
    setCommitting(true)
    setError('')
    setSuccess('')

    try {
      const result = await api.allocations.commit({
        solver_used: plan.solver_used,
        fallback_used: plan.fallback_used,
        lines: editableLines.map((line) => ({
          request_id: line.request_id,
          resource_type: line.resource_type,
          inventory_id: line.inventory_id,
          quantity: line.quantity,
          priority_score: line.priority_score,
          explanation: explanations[line._key] || null,
        })),
      })

      setSuccess(`Allocation ${result.allocation_id} committed successfully.`)
      setPlan(null)
      setEditableLines([])
      await refreshAll()
    } catch (err) {
      setError(err.message || 'Unable to commit allocation')
    } finally {
      setCommitting(false)
    }
  }

  const totalAvailableStock = useMemo(
    () =>
      inventory.reduce((sum, i) => sum + Number(i.quantity_available || 0), 0),
    [inventory],
  )

  const totalUnitsToCommit = useMemo(
    () => editableLines.reduce((sum, l) => sum + Number(l.quantity || 0), 0),
    [editableLines],
  )

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="NGO Command Centre"
        title="Allocation Management"
        description="Simulate priority-scored resource distribution, review quantities, and commit stock atomically."
        actions={
          <Button
            variant="outline"
            size="md"
            icon={RefreshCw}
            loading={initialLoading}
            onClick={refreshAll}
          >
            Refresh
          </Button>
        }
      />

      <ErrorAlert message={error} onDismiss={() => setError('')} />

      {success && (
        <div
          role="status"
          className="flex items-center gap-2.5 rounded-xl border border-wl-success-border bg-wl-success-bg px-4 py-3 text-sm font-medium text-wl-success"
        >
          <CheckCircle2 className="h-5 w-5 shrink-0" aria-hidden="true" />
          <span>{success}</span>
        </div>
      )}

      {/* Context KPIs */}
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          label="Eligible Requests"
          value={initialLoading ? '—' : eligibleRequests.length}
          hint="Approved or partially fulfilled"
          icon={ClipboardList}
          tone="orange"
          loading={initialLoading}
        />
        <StatCard
          label="Available Depot Units"
          value={initialLoading ? '—' : totalAvailableStock}
          hint="Across 3 regional depots"
          icon={Boxes}
          tone="navy"
          loading={initialLoading}
        />
        <StatCard
          label="Committed Plans"
          value={initialLoading ? '—' : history.length}
          hint="Historical allocations"
          icon={GitFork}
          tone="success"
          loading={initialLoading}
        />
      </div>

      {/* Eligible Requests Queue */}
      <Card
        title="Requests Awaiting Allocation"
        subtitle="Approved and partially fulfilled requests eligible for simulation."
      >
        {initialLoading ? (
          <LoadingState
            variant="table"
            count={3}
            label="Loading eligible requests..."
          />
        ) : eligibleRequests.length === 0 ? (
          <EmptyState
            compact
            icon={ClipboardList}
            title="No requests awaiting allocation"
            description="Approve pending requests in Requests Management before running a simulation."
          />
        ) : (
          <div className="overflow-x-auto rounded-xl border border-wl-border">
            <table className="w-full text-left text-sm">
              <thead className="bg-wl-bg-subtle text-xs font-semibold tracking-wider text-wl-text-muted uppercase">
                <tr>
                  <th className="px-4 py-3">Request</th>
                  <th className="px-4 py-3">Area & People</th>
                  <th className="px-4 py-3">Remaining Need</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-wl-border bg-white">
                {eligibleRequests.map((req) => (
                  <tr key={req.request_id}>
                    <td className="px-4 py-3 font-semibold text-wl-navy">
                      {req.request_id}
                    </td>
                    <td className="px-4 py-3 text-wl-text-muted">
                      {req.location?.area_label || 'Delhi'} ·{' '}
                      {req.beneficiaries} people
                    </td>
                    <td className="px-4 py-3 text-wl-text">
                      {(req.items || [])
                        .map(
                          (i) =>
                            `${Math.max(0, i.quantity_requested - (i.quantity_allocated || 0))} ${RESOURCE_NAMES[i.resource_type] || i.resource_type}`,
                        )
                        .join(', ')}
                    </td>
                    <td className="px-4 py-3">
                      <SeverityBadge severity={req.severity} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={req.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Simulation Controls */}
      <Card
        title="Run Allocation Simulation"
        subtitle="Simulation previews a priority-ranked plan without modifying depot inventory."
      >
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div className="flex-1 space-y-2">
            <label className="block text-xs font-semibold text-wl-navy uppercase">
              Solver Mode
              <select
                value={solverMode}
                onChange={(e) => setSolverMode(e.target.value)}
                disabled={simulating || committing}
                className="mt-1.5 w-full max-w-sm rounded-xl border border-wl-border-strong bg-white px-3.5 py-2.5 text-sm font-normal text-wl-text focus:border-wl-navy focus:outline-none"
              >
                {Object.values(SOLVER_MODE).map((mode) => (
                  <option key={mode} value={mode}>
                    {mode}
                  </option>
                ))}
              </select>
            </label>
            <p className="text-xs text-wl-text-subtle">
              {SOLVER_DESCRIPTIONS[solverMode]}
            </p>
          </div>

          <Button
            variant="accent"
            size="lg"
            icon={Play}
            loading={simulating}
            disabled={committing || eligibleRequests.length === 0}
            onClick={simulateAllocation}
          >
            {simulating ? 'Simulating...' : 'Simulate Allocation'}
          </Button>
        </div>
      </Card>

      {/* Simulation Results */}
      {plan && (
        <Card
          title="Proposed Allocation Plan"
          subtitle={`Solver: ${plan.solver_used}${
            plan.fallback_used
              ? ` (Fallback used${plan.fallback_reason ? `: ${plan.fallback_reason}` : ''})`
              : ''
          }`}
          action={
            <span className="rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-xs font-semibold text-wl-navy">
              Preview only · Nothing committed
            </span>
          }
        >
          <div className="space-y-6">
            {editableLines.length === 0 ? (
              <EmptyState
                compact
                icon={Cpu}
                title="No allocatable lines"
                description="Current stock cannot fulfil any remaining demand, or all lines were removed."
              />
            ) : (
              <div className="overflow-x-auto rounded-xl border border-wl-border">
                <table className="w-full text-left text-sm">
                  <thead className="bg-wl-bg-subtle text-xs font-semibold tracking-wider text-wl-text-muted uppercase">
                    <tr>
                      <th className="px-4 py-3">Request</th>
                      <th className="px-4 py-3">Resource</th>
                      <th className="px-4 py-3">Depot & Stock</th>
                      <th className="px-4 py-3">Score</th>
                      <th className="px-4 py-3">Quantity</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-wl-border bg-white">
                    {editableLines.map((line) => (
                      <tr key={line._key} className="align-top">
                        <td className="px-4 py-3 font-semibold text-wl-navy whitespace-nowrap">
                          {line.request_id}
                        </td>
                        <td className="px-4 py-3 text-wl-text">
                          {RESOURCE_NAMES[line.resource_type] ||
                            line.resource_type}
                        </td>
                        <td className="px-4 py-3 text-wl-text-muted">
                          <span className="font-medium text-wl-navy">
                            {DEPOT_NAMES[line.depot_id] || line.depot_id}
                          </span>
                          <span className="ml-1.5 text-xs text-wl-text-subtle">
                            ({line.inventory_id})
                          </span>
                        </td>
                        <td className="px-4 py-3 font-semibold text-wl-navy tabular-nums">
                          {line.priority_score ?? '—'}
                        </td>
                        <td className="px-4 py-3">
                          <input
                            type="number"
                            min={1}
                            max={line._max}
                            step={1}
                            value={line.quantity}
                            onChange={(e) =>
                              updateLineQty(line._key, e.target.value)
                            }
                            aria-label={`Quantity for ${line.request_id} ${line.resource_type}`}
                            className="w-20 rounded-lg border border-wl-border-strong bg-white px-2.5 py-1.5 text-sm font-semibold text-wl-navy tabular-nums focus:border-wl-navy focus:outline-none"
                          />
                        </td>
                        <td className="px-4 py-3 text-right whitespace-nowrap">
                          <div className="inline-flex items-center gap-1.5">
                            <Button
                              variant="ghost"
                              size="sm"
                              icon={Sparkles}
                              loading={explainingKey === line._key}
                              onClick={() => explainLine(line)}
                            >
                              Explain
                            </Button>
                            <button
                              type="button"
                              onClick={() => removeLine(line._key)}
                              aria-label="Remove line"
                              className="rounded-lg p-1.5 text-wl-text-subtle transition-colors hover:bg-red-50 hover:text-red-700"
                            >
                              <Trash2 className="h-4 w-4" aria-hidden="true" />
                            </button>
                          </div>
                          {explanations[line._key] && (
                            <p className="mt-2 max-w-xs rounded-lg border border-sky-200 bg-sky-50/70 p-2 text-left text-xs text-wl-text">
                              {explanations[line._key]}
                            </p>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* Priority Scores */}
            {plan.request_scores?.length > 0 && (
              <div>
                <h3 className="mb-2 text-xs font-semibold text-wl-text-subtle uppercase">
                  Priority Ranking
                </h3>
                <div className="flex flex-wrap gap-2">
                  {plan.request_scores.map((s) => (
                    <span
                      key={s.request_id}
                      className="rounded-xl border border-wl-border bg-wl-bg-subtle px-3 py-1.5 text-xs text-wl-navy"
                    >
                      #{s.rank} <strong>{s.request_id}</strong> · Score{' '}
                      <strong>{s.priority_score}</strong>
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* Unmet Demand */}
            <div>
              <h3 className="mb-2 text-xs font-semibold text-wl-text-subtle uppercase">
                Unmet Demand
              </h3>
              {unmetNow.length === 0 ? (
                <p className="text-sm font-medium text-wl-success">
                  All eligible demand can be fulfilled by this plan.
                </p>
              ) : (
                <div className="space-y-2">
                  {unmetNow.map((item, idx) => (
                    <div
                      key={idx}
                      className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs font-medium text-amber-900"
                    >
                      <AlertTriangle
                        className="h-4 w-4 shrink-0 text-amber-700"
                        aria-hidden="true"
                      />
                      <span>
                        {item.request_id} —{' '}
                        {RESOURCE_NAMES[item.resource_type] ||
                          item.resource_type}
                        : {item.quantity} units unmet
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-wl-border pt-4">
              <p className="text-xs text-wl-text-muted">
                Ready to commit <strong>{editableLines.length}</strong> lines (
                <strong>{totalUnitsToCommit}</strong> units total).
              </p>
              <Button
                variant="primary"
                size="lg"
                loading={committing}
                disabled={!editableLines.length}
                onClick={() => setConfirmOpen(true)}
              >
                Commit Allocation
              </Button>
            </div>
          </div>
        </Card>
      )}

      {/* Allocation History */}
      <Card
        title="Allocation History"
        subtitle="Previously committed distribution plans."
      >
        {initialLoading ? (
          <LoadingState
            variant="table"
            count={3}
            label="Loading allocation history..."
          />
        ) : history.length === 0 ? (
          <EmptyState
            compact
            icon={GitFork}
            title="No allocations committed yet"
            description="Run a simulation above and commit it to create an allocation record."
          />
        ) : (
          <div className="divide-y divide-wl-border rounded-xl border border-wl-border">
            {history.map((item) => (
              <div
                key={item.allocation_id}
                className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-sm"
              >
                <div>
                  <p className="font-semibold text-wl-navy">
                    {item.allocation_id}
                  </p>
                  <p className="text-xs text-wl-text-muted">
                    {item.lines?.length || 0} lines · Solver:{' '}
                    {item.solver_used} · {formatDate(item.created_at)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={item.status} />
                  <Button
                    variant="ghost"
                    size="sm"
                    icon={Eye}
                    onClick={() => setSelectedHistory(item)}
                  >
                    Details
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Commit Confirmation Modal */}
      <Modal
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        title="Confirm Allocation Commit"
        description="Committing this plan will atomically decrement depot inventory and update request statuses."
        footer={
          <>
            <Button variant="outline" onClick={() => setConfirmOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="accent"
              loading={committing}
              onClick={commitAllocation}
            >
              Confirm & Commit
            </Button>
          </>
        }
      >
        <p className="text-sm text-wl-text">
          You are committing <strong>{editableLines.length}</strong> allocation
          line{editableLines.length === 1 ? '' : 's'} totalling{' '}
          <strong>{totalUnitsToCommit}</strong> units using{' '}
          <strong>{plan?.solver_used}</strong>.
        </p>
      </Modal>

      {/* History Details Modal */}
      <Modal
        open={Boolean(selectedHistory)}
        onClose={() => setSelectedHistory(null)}
        size="lg"
        title={
          selectedHistory
            ? `Allocation ${selectedHistory.allocation_id}`
            : 'Allocation Details'
        }
        description={
          selectedHistory
            ? `Committed on ${formatDate(selectedHistory.created_at)} · Solver ${selectedHistory.solver_used}`
            : ''
        }
        footer={
          <Button variant="outline" onClick={() => setSelectedHistory(null)}>
            Close
          </Button>
        }
      >
        {selectedHistory && (
          <div className="divide-y divide-wl-border rounded-xl border border-wl-border text-sm">
            {(selectedHistory.lines || []).map((line, idx) => (
              <div
                key={idx}
                className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5"
              >
                <span className="font-medium text-wl-navy">
                  {line.request_id} ·{' '}
                  {RESOURCE_NAMES[line.resource_type] || line.resource_type}
                </span>
                <span className="text-xs text-wl-text-muted">
                  Depot: {DEPOT_NAMES[line.depot_id] || line.depot_id} ·{' '}
                  <strong>{line.quantity} units</strong>
                </span>
              </div>
            ))}
          </div>
        )}
      </Modal>
    </div>
  )
}
