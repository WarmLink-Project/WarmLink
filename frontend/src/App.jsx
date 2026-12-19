import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import { ROLE } from './constants/enums'
import AppLayout from './layouts/AppLayout'
import { LoadingState } from './components'
import Home from './pages/Home'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import CreateRequest from './pages/requester/CreateRequest'
import MyRequests from './pages/requester/MyRequests'
import DonateEssentials from './pages/donor/DonateEssentials'
import MyDonations from './pages/donor/MyDonations'
import DonationImpact from './pages/donor/DonationImpact'
import Inventory from './pages/Inventory'
import Allocation from './pages/Allocation'
import Deliveries from './pages/volunteer/Deliveries'
import DeliveryManagement from './pages/ngo/DeliveryManagement'
import RequestsManagement from './pages/ngo/RequestsManagement'
import AuditLog from './pages/ngo/AuditLog'
import Analytics from './pages/ngo/Analytics'
import MapView from './pages/MapView'

function Screens() {
  const { user, checking } = useAuth()

  // Wait for the saved session to be checked so protected pages never flash for an expired login
  if (checking) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <LoadingState label="Checking your session..." />
      </div>
    )
  }

  if (!user) {
    return (
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Login />} />
        <Route path="/dashboard" element={<Navigate to="/login" replace />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    )
  }

  // Pages that belong to one role send everyone else back to their dashboard
  const only = (roles, page) =>
    roles.includes(user.role) ? page : <Navigate to="/dashboard" replace />

  return (
    <Routes>
      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route path="/login" element={<Navigate to="/dashboard" replace />} />

      <Route element={<AppLayout />}>
        <Route path="/dashboard" element={<Dashboard key={user.user_id} />} />
        <Route
          path="/requests/new"
          element={only([ROLE.REQUESTER], <CreateRequest />)}
        />
        <Route
          path="/create-request"
          element={only([ROLE.REQUESTER], <CreateRequest />)}
        />
        <Route
          path="/requests"
          element={only([ROLE.REQUESTER], <MyRequests />)}
        />
        <Route
          path="/donations/new"
          element={only([ROLE.DONOR], <DonateEssentials />)}
        />
        <Route
          path="/donations"
          element={only([ROLE.DONOR], <MyDonations />)}
        />
        <Route
          path="/impact"
          element={only([ROLE.DONOR], <DonationImpact />)}
        />
        <Route path="/inventory" element={only(['NGO', 'DONOR'], <Inventory />)} />
        <Route path="/allocation" element={only(['NGO'], <Allocation />)} />
        <Route path="/deliveries" element={only(['VOLUNTEER'], <Deliveries />)} />
        <Route path="/delivery-management" element={only(['NGO'], <DeliveryManagement />)} />
        <Route path="/ngo/requests" element={only([ROLE.NGO], <RequestsManagement />)} />
        <Route path="/map" element={only(['NGO', 'VOLUNTEER'], <MapView />)} />
        <Route path="/analytics" element={only(['NGO'], <Analytics />)} />
        <Route path="/audit" element={only([ROLE.NGO], <AuditLog />)} />
      </Route>

      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Screens />
      </AuthProvider>
    </BrowserRouter>
  )
}
