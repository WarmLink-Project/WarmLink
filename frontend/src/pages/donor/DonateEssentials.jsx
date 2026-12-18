import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  HeartHandshake,
  MapPin,
  PackageCheck,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import CreateForm from '../CreateForm'
import { Button, Card, PageHeader } from '../../components'

export default function DonateEssentials() {
  const { user } = useAuth()
  const [submittedOnce, setSubmittedOnce] = useState(false)

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Donor Workspace"
        title="Donate Winter Essentials"
        description="Choose a regional relief depot and contribute blankets, winter clothes, or food directly to available stock."
        actions={
          <Link to="/dashboard">
            <Button variant="outline" size="md" icon={ArrowLeft}>
              Back to Dashboard
            </Button>
          </Link>
        }
      />

      {submittedOnce && (
        <Card padding="sm" className="border-wl-success-border bg-wl-success-bg">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 text-sm font-medium text-wl-success">
              <CheckCircle2 className="h-5 w-5 shrink-0" aria-hidden="true" />
              <span>
                Your donation has been received and credited to depot inventory.
              </span>
            </div>
            <div className="flex items-center gap-2">
              <Link to="/donations">
                <Button variant="primary" size="sm" iconRight={ArrowRight}>
                  View My Donations
                </Button>
              </Link>
              <Link to="/inventory">
                <Button variant="outline" size="sm">
                  View Inventory
                </Button>
              </Link>
            </div>
          </div>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <CreateForm
            role={user.role}
            onDone={() => setSubmittedOnce(true)}
          />
        </div>

        <div className="space-y-4 lg:col-span-4">
          <Card padding="sm">
            <div className="flex items-start gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-wl-orange-soft text-wl-orange">
                <MapPin className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-wl-navy">
                  Regional Depot Network
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-wl-text-muted">
                  Supplies are received at Connaught Place, Rohini, or Dwarka
                  depots for coordinated local dispatch.
                </p>
              </div>
            </div>
          </Card>

          <Card padding="sm">
            <div className="flex items-start gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-wl-success-bg text-wl-success">
                <PackageCheck className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-wl-navy">
                  Immediate Stock Availability
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-wl-text-muted">
                  Every submitted donation is marked as received and added
                  immediately to the selected depot&apos;s available inventory.
                </p>
              </div>
            </div>
          </Card>

          <Card padding="sm">
            <div className="flex items-start gap-3">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-slate-100 text-wl-navy">
                <HeartHandshake className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-wl-navy">
                  Donor Contribution
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-wl-text-muted">
                  Contributing as <strong>{user.name}</strong> ({user.user_id}).
                  View past gifts anytime in{' '}
                  <Link
                    to="/donations"
                    className="font-semibold text-wl-navy underline hover:text-wl-orange"
                  >
                    My Donations
                  </Link>
                  .
                </p>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </div>
  )
}
