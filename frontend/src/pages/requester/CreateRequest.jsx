import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Cpu,
  ShieldCheck,
  Upload,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import CreateForm from '../CreateForm'
import { Button, Card, PageHeader } from '../../components'

export default function CreateRequest() {
  const { user } = useAuth()
  const [submittedOnce, setSubmittedOnce] = useState(false)

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Requester Workspace"
        title="Request Winter Essentials"
        description="Describe what your household or community needs. You can use AI assistance to pre-fill fields and attach up to 3 photos."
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
            <div className="flex items-center gap-2.5 text-sm text-wl-success">
              <CheckCircle2 className="h-5 w-5 shrink-0" aria-hidden="true" />
              <span>
                Your request has been submitted for NGO verification.
              </span>
            </div>
            <Link to="/requests">
              <Button variant="primary" size="sm" iconRight={ArrowRight}>
                View My Requests
              </Button>
            </Link>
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
          <Card
            title="Before you submit"
            subtitle="Helpful tips for faster verification."
          >
            <ul className="space-y-3.5 text-xs leading-relaxed text-wl-text-muted sm:text-sm">
              <li className="flex items-start gap-2.5">
                <Cpu
                  className="mt-0.5 h-4 w-4 shrink-0 text-wl-orange"
                  aria-hidden="true"
                />
                <span>
                  <strong>AI-Assisted Intake:</strong> Write a clear description
                  and click <em>Generate with AI</em> to pre-fill quantities,
                  people count, and urgency. Always review before submitting.
                </span>
              </li>
              <li className="flex items-start gap-2.5">
                <Upload
                  className="mt-0.5 h-4 w-4 shrink-0 text-wl-navy"
                  aria-hidden="true"
                />
                <span>
                  <strong>Supporting Photos:</strong> Attach up to 3 JPG, PNG,
                  or WEBP photos (max 5 MB each) to help NGOs verify urgent
                  needs.
                </span>
              </li>
              <li className="flex items-start gap-2.5">
                <ShieldCheck
                  className="mt-0.5 h-4 w-4 shrink-0 text-wl-success"
                  aria-hidden="true"
                />
                <span>
                  <strong>Human Review:</strong> Every request starts as{' '}
                  <em>Pending Verification</em> until an NGO coordinator reviews
                  and approves it.
                </span>
              </li>
            </ul>
          </Card>

          <Card padding="sm">
            <p className="text-xs text-wl-text-muted">
              Already submitted a request? Track its verification and allocation
              status in{' '}
              <Link
                to="/requests"
                className="font-semibold text-wl-navy underline hover:text-wl-orange"
              >
                My Requests
              </Link>
              .
            </p>
          </Card>
        </div>
      </div>
    </div>
  )
}
