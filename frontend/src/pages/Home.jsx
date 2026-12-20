import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Building2,
  ClipboardList,
  Cpu,
  Globe,
  HandHeart,
  HeartHandshake,
  Mail,
  MapPin,
  Menu,
  PackageCheck,
  ShieldCheck,
  Truck,
  Users,
  X,
} from 'lucide-react'
import { Button, Card, StatCard, WarmLinkLogo } from '../components'
import heroImage from '../assets/winter-relief-hero.jpg'

const NAV_LINKS = [
  { label: 'Home', href: '#top' },
  { label: 'About', href: '#about' },
  { label: 'How It Works', href: '#how-it-works' },
  { label: 'Live Impact', href: '#impact' },
]

const IMPACT_STATS = [
  {
    label: 'People Helped',
    value: '10,000+',
    hint: 'Demo figure · Families & elders',
    icon: Users,
    tone: 'navy',
  },
  {
    label: 'Essentials Donated',
    value: '5,000+',
    hint: 'Demo figure · Blankets & sweaters',
    icon: HandHeart,
    tone: 'orange',
  },
  {
    label: 'Deliveries Made',
    value: '500+',
    hint: 'Demo figure · Verified drops',
    icon: Truck,
    tone: 'success',
  },
  {
    label: 'NGOs & Volunteers',
    value: '100+',
    hint: 'Demo figure · Local responders',
    icon: Building2,
    tone: 'navy',
  },
]

const HOW_IT_WORKS = [
  {
    step: '01',
    title: 'Request Winter Essentials',
    description:
      'Families, community workers, or individuals submit requests for blankets, sweaters, or food with optional photo evidence.',
    icon: ClipboardList,
  },
  {
    step: '02',
    title: 'AI-Powered Allocation',
    description:
      'NGO coordinators verify each request and run fair, priority-scored allocation plans across local relief depots.',
    icon: Cpu,
  },
  {
    step: '03',
    title: 'Delivery Through Local Volunteers',
    description:
      'Committed packages are assigned to nearby volunteers with clear depot pickup and neighbourhood drop-off points.',
    icon: Truck,
  },
  {
    step: '04',
    title: 'Receive Essential Support',
    description:
      'Every delivery is tracked step-by-step and confirmed with proof of handover so communities receive timely care.',
    icon: PackageCheck,
  },
]

const INVOLVEMENT_ROLES = [
  {
    title: 'I Need Help',
    description:
      'Request blankets, warm woollen clothing, or essential food supplies for your household or community.',
    cta: 'Request Assistance',
    to: '/login?role=REQUESTER',
    icon: HandHeart,
    tone: 'bg-wl-orange-soft text-wl-orange',
    variant: 'accent',
  },
  {
    title: 'I Want to Donate',
    description:
      'Contribute winter essentials directly to regional depots and help keep neighbourhood stock ready.',
    cta: 'Donate Essentials',
    to: '/login?role=DONOR',
    icon: HeartHandshake,
    tone: 'bg-slate-100 text-wl-navy',
    variant: 'outline',
  },
  {
    title: 'I Represent an NGO',
    description:
      'Verify requests on the ground, simulate priority allocations, and coordinate depot-level distribution.',
    cta: 'NGO Command Portal',
    to: '/login?role=NGO',
    icon: Building2,
    tone: 'bg-slate-100 text-wl-navy',
    variant: 'outline',
  },
  {
    title: 'I Want to Volunteer',
    description:
      'Pick up allocated winter kits from nearby depots and deliver warmth directly to families in your city.',
    cta: 'Join as Volunteer',
    to: '/login?role=VOLUNTEER',
    icon: Users,
    tone: 'bg-wl-success-bg text-wl-success',
    variant: 'outline',
  },
]

export default function Home() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  return (
    <div id="top" className="min-h-screen bg-wl-bg text-wl-text">
      {/* NAVBAR */}
      <header className="sticky top-0 z-40 border-b border-wl-border bg-white/95 shadow-2xs backdrop-blur-xs">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
          <Link
            to="/"
            className="rounded-lg focus-visible:outline-none"
            aria-label="WarmLink Home"
          >
            <WarmLinkLogo size="md" />
          </Link>

          <nav
            className="hidden items-center gap-7 md:flex"
            aria-label="Primary navigation"
          >
            {NAV_LINKS.map((item) => (
              <a
                key={item.href}
                href={item.href}
                className="text-sm font-medium text-wl-text-muted transition-colors hover:text-wl-navy"
              >
                {item.label}
              </a>
            ))}
          </nav>

          <div className="hidden items-center gap-2.5 md:flex">
            <Link to="/login">
              <Button variant="outline" size="md">
                Login
              </Button>
            </Link>
            <Link to="/login">
              <Button variant="primary" size="md" iconRight={ArrowRight}>
                Get Started
              </Button>
            </Link>
          </div>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            aria-expanded={mobileMenuOpen}
            aria-label={mobileMenuOpen ? 'Close menu' : 'Open menu'}
            className="rounded-lg p-2 text-wl-navy transition-colors hover:bg-slate-100 md:hidden"
          >
            {mobileMenuOpen ? (
              <X className="h-5 w-5" aria-hidden="true" />
            ) : (
              <Menu className="h-5 w-5" aria-hidden="true" />
            )}
          </button>
        </div>

        {mobileMenuOpen && (
          <div className="border-t border-wl-border bg-white px-4 py-4 md:hidden">
            <nav className="flex flex-col gap-2.5" aria-label="Mobile navigation">
              {NAV_LINKS.map((item) => (
                <a
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileMenuOpen(false)}
                  className="rounded-lg px-2.5 py-2 text-sm font-medium text-wl-text-muted hover:bg-slate-50 hover:text-wl-navy"
                >
                  {item.label}
                </a>
              ))}
              <div className="mt-2 grid grid-cols-2 gap-2.5 border-t border-wl-border pt-3">
                <Link to="/login" onClick={() => setMobileMenuOpen(false)}>
                  <Button variant="outline" size="md" fullWidth>
                    Login
                  </Button>
                </Link>
                <Link to="/login" onClick={() => setMobileMenuOpen(false)}>
                  <Button variant="primary" size="md" fullWidth>
                    Get Started
                  </Button>
                </Link>
              </div>
            </nav>
          </div>
        )}
      </header>

      <main>
        {/* HERO SECTION */}
        <section className="border-b border-wl-border bg-gradient-to-b from-[#F2F5FA] via-[#FAF9F6] to-wl-bg">
          <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-12 sm:px-6 sm:py-16 lg:grid-cols-12 lg:gap-12 lg:py-20">
            <div className="lg:col-span-6">
              <div className="inline-flex items-center gap-2 rounded-full border border-wl-border bg-white px-3.5 py-1.5 text-xs font-semibold text-wl-navy shadow-2xs">
                <ShieldCheck
                  className="h-3.5 w-3.5 text-wl-success"
                  aria-hidden="true"
                />
                <span>Community-Led Winter Relief · India</span>
              </div>

              <h1 className="mt-5 text-4xl leading-[1.12] font-bold tracking-tight text-wl-navy sm:text-5xl">
                Together for a{' '}
                <span className="text-wl-orange">Warmer</span> Tomorrow.
              </h1>

              <p className="mt-4 max-w-xl text-base leading-relaxed text-wl-text-muted sm:text-lg">
                WarmLink connects families and elders facing winter cold waves
                with compassionate donors, verified NGOs, and local
                volunteers—ensuring blankets, sweaters, and essential supplies
                reach every neighbourhood with dignity.
              </p>

              <div className="mt-7 flex flex-wrap items-center gap-3.5">
                <Link to="/login?role=REQUESTER">
                  <Button variant="accent" size="lg" iconRight={ArrowRight}>
                    Request Help
                  </Button>
                </Link>
                <Link to="/login?role=DONOR">
                  <Button variant="outline" size="lg">
                    Become a Donor
                  </Button>
                </Link>
              </div>

              <div className="mt-7 flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-wl-border pt-5 text-xs font-medium text-wl-text-subtle sm:text-sm">
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck
                    className="h-4 w-4 text-wl-success"
                    aria-hidden="true"
                  />
                  Human-Verified Requests
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <HeartHandshake
                    className="h-4 w-4 text-wl-orange"
                    aria-hidden="true"
                  />
                  NGO-Coordinated Relief
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <MapPin
                    className="h-4 w-4 text-wl-navy"
                    aria-hidden="true"
                  />
                  Depot-to-Doorstep Tracking
                </span>
              </div>
            </div>

            <div className="lg:col-span-6">
              <div className="overflow-hidden rounded-3xl border border-wl-border bg-white p-2.5 shadow-wl-card-hover">
                <img
                  src={heroImage}
                  alt="Indian NGO volunteer handing a folded warm blanket to a smiling grandmother and child on a crisp winter morning"
                  className="aspect-[4/3] w-full rounded-2xl object-cover"
                />
                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-wl-bg-subtle px-4 py-2.5 text-xs text-wl-text-muted sm:text-sm">
                  <span className="font-semibold text-wl-navy">
                    Community-Led Winter Relief
                  </span>
                  <span>Blankets · Sweaters · Essential Rations</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* IMPACT SECTION */}
        <section id="impact" className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
          <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
            <div>
              <p className="text-xs font-semibold tracking-wider text-wl-orange uppercase">
                Live Impact
              </p>
              <h2 className="mt-1 text-2xl font-bold text-wl-navy sm:text-3xl">
                Coordinated warmth across communities
              </h2>
            </div>
            <p className="text-xs text-wl-text-subtle">
              Illustrative demo figures · Sign in for live operational analytics
            </p>
          </div>

          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {IMPACT_STATS.map((stat) => (
              <StatCard
                key={stat.label}
                label={stat.label}
                value={stat.value}
                hint={stat.hint}
                icon={stat.icon}
                tone={stat.tone}
              />
            ))}
          </div>
        </section>

        {/* HOW IT WORKS */}
        <section
          id="how-it-works"
          className="border-y border-wl-border bg-white py-14 sm:py-16"
        >
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="max-w-2xl">
              <p className="text-xs font-semibold tracking-wider text-wl-orange uppercase">
                How It Works
              </p>
              <h2 className="mt-1 text-2xl font-bold text-wl-navy sm:text-3xl">
                Four clear steps from request to delivery
              </h2>
              <p className="mt-2 text-sm text-wl-text-muted sm:text-base">
                Built for accountability and speed—combining human NGO
                verification with smart depot allocation.
              </p>
            </div>

            <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {HOW_IT_WORKS.map((item) => {
                const Icon = item.icon
                return (
                  <Card key={item.step} className="flex flex-col justify-between">
                    <div>
                      <div className="flex items-center justify-between">
                        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-wl-orange-soft text-wl-orange">
                          <Icon className="h-5 w-5" aria-hidden="true" />
                        </div>
                        <span className="text-xs font-bold tracking-wider text-wl-text-subtle">
                          STEP {item.step}
                        </span>
                      </div>
                      <h3 className="mt-4 text-base font-semibold text-wl-navy">
                        {item.title}
                      </h3>
                      <p className="mt-2 text-sm leading-relaxed text-wl-text-muted">
                        {item.description}
                      </p>
                    </div>
                  </Card>
                )
              })}
            </div>
          </div>
        </section>

        {/* GET INVOLVED */}
        <section
          id="get-involved"
          className="mx-auto max-w-6xl px-4 py-14 sm:px-6 sm:py-16"
        >
          <div className="max-w-2xl">
            <p className="text-xs font-semibold tracking-wider text-wl-orange uppercase">
              Get Involved
            </p>
            <h2 className="mt-1 text-2xl font-bold text-wl-navy sm:text-3xl">
              How would you like to participate?
            </h2>
            <p className="mt-2 text-sm text-wl-text-muted sm:text-base">
              Choose your role to enter your dedicated WarmLink workspace.
            </p>
          </div>

          <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {INVOLVEMENT_ROLES.map((role) => {
              const Icon = role.icon
              return (
                <Card
                  key={role.title}
                  interactive
                  className="flex flex-col justify-between"
                >
                  <div>
                    <div
                      className={`flex h-11 w-11 items-center justify-center rounded-xl ${role.tone}`}
                    >
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </div>
                    <h3 className="mt-4 text-lg font-semibold text-wl-navy">
                      {role.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-wl-text-muted">
                      {role.description}
                    </p>
                  </div>

                  <div className="mt-6">
                    <Link to={role.to}>
                      <Button
                        variant={role.variant}
                        size="md"
                        fullWidth
                        iconRight={ArrowRight}
                      >
                        {role.cta}
                      </Button>
                    </Link>
                  </div>
                </Card>
              )
            })}
          </div>
        </section>

        {/* ABOUT WARMLINK */}
        <section
          id="about"
          className="border-t border-wl-border bg-wl-bg-subtle/70 py-14 sm:py-16"
        >
          <div className="mx-auto grid max-w-6xl items-center gap-8 px-4 sm:px-6 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <p className="text-xs font-semibold tracking-wider text-wl-orange uppercase">
                About WarmLink
              </p>
              <h2 className="mt-1 text-2xl font-bold text-wl-navy sm:text-3xl">
                Dignified winter relief, coordinated with clarity
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-wl-text-muted sm:text-base">
                During peak winter cold waves across North India, local NGOs and
                citizen groups often struggle with scattered spreadsheets,
                uneven stock across depots, and unverified requests. WarmLink
                unifies intake, inventory, allocation, and last-mile delivery in
                one calm, transparent platform.
              </p>
              <p className="mt-3 text-sm leading-relaxed text-wl-text-muted sm:text-base">
                AI assists with structuring incoming requests, while every
                approval and allocation stays firmly in the hands of local NGO
                coordinators and community volunteers.
              </p>
            </div>

            <div className="lg:col-span-5">
              <Card className="space-y-4">
                <div className="flex items-start gap-3">
                  <ShieldCheck
                    className="mt-0.5 h-5 w-5 shrink-0 text-wl-success"
                    aria-hidden="true"
                  />
                  <div>
                    <h3 className="text-sm font-semibold text-wl-navy">
                      Human-Verified Accountability
                    </h3>
                    <p className="mt-0.5 text-xs text-wl-text-muted">
                      NGOs review every request before depot stock is committed,
                      with photo proof on final handover.
                    </p>
                  </div>
                </div>

                <div className="flex items-start gap-3 border-t border-wl-border pt-4">
                  <Cpu
                    className="mt-0.5 h-5 w-5 shrink-0 text-wl-orange"
                    aria-hidden="true"
                  />
                  <div>
                    <h3 className="text-sm font-semibold text-wl-navy">
                      Fair, Transparent Prioritisation
                    </h3>
                    <p className="mt-0.5 text-xs text-wl-text-muted">
                      Balances urgency, vulnerable family members, wait time,
                      and proximity to active relief depots.
                    </p>
                  </div>
                </div>

                <div className="flex items-start gap-3 border-t border-wl-border pt-4">
                  <MapPin
                    className="mt-0.5 h-5 w-5 shrink-0 text-wl-navy"
                    aria-hidden="true"
                  />
                  <div>
                    <h3 className="text-sm font-semibold text-wl-navy">
                      Neighbourhood-Level Delivery
                    </h3>
                    <p className="mt-0.5 text-xs text-wl-text-muted">
                      Connects regional depots with local volunteers for timely
                      last-mile distribution.
                    </p>
                  </div>
                </div>
              </Card>
            </div>
          </div>
        </section>
      </main>

      {/* FOOTER */}
      <footer className="bg-wl-navy text-slate-300">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-12 sm:px-6 md:grid-cols-12">
          <div className="md:col-span-5">
            <WarmLinkLogo size="md" tone="dark" />
            <p className="mt-3 max-w-sm text-sm leading-relaxed text-slate-300">
              Coordinating winter essentials—blankets, sweaters, and food—between
              communities in need, donors, NGOs, and local volunteers across
              India.
            </p>
          </div>

          <div className="md:col-span-3">
            <h3 className="text-xs font-semibold tracking-wider text-white uppercase">
              Navigation
            </h3>
            <ul className="mt-3 space-y-2 text-sm">
              {NAV_LINKS.map((item) => (
                <li key={item.href}>
                  <a
                    href={item.href}
                    className="transition-colors hover:text-white"
                  >
                    {item.label}
                  </a>
                </li>
              ))}
              <li>
                <Link to="/login" className="transition-colors hover:text-white">
                  Sign In
                </Link>
              </li>
            </ul>
          </div>

          <div className="md:col-span-4">
            <h3 className="text-xs font-semibold tracking-wider text-white uppercase">
              Contact & Community
            </h3>
            <ul className="mt-3 space-y-2.5 text-sm">
              <li className="flex items-center gap-2">
                <Mail className="h-4 w-4 text-wl-orange" aria-hidden="true" />
                <span>support@warmlink.example</span>
              </li>
              <li className="flex items-center gap-2">
                <MapPin className="h-4 w-4 text-wl-orange" aria-hidden="true" />
                <span>Delhi NCR Relief Network, India</span>
              </li>
            </ul>

            <div className="mt-4 flex items-center gap-3">
              <a
                href="#top"
                aria-label="WarmLink Website"
                className="rounded-lg border border-white/15 p-2 text-slate-300 transition-colors hover:border-white/30 hover:text-white"
              >
                <Globe className="h-4 w-4" aria-hidden="true" />
              </a>
              <a
                href="#get-involved"
                aria-label="WarmLink Community"
                className="rounded-lg border border-white/15 p-2 text-slate-300 transition-colors hover:border-white/30 hover:text-white"
              >
                <HeartHandshake className="h-4 w-4" aria-hidden="true" />
              </a>
            </div>
          </div>
        </div>

        <div className="border-t border-white/10">
          <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-2 px-4 py-4 text-xs text-slate-400 sm:flex-row sm:px-6">
            <span>© 2026 WarmLink Winter Relief Platform.</span>
            <span>Built for dignified community care.</span>
          </div>
        </div>
      </footer>
    </div>
  )
}
