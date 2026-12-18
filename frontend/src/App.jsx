
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import AppLayout from './layouts/AppLayout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Inventory from './pages/Inventory'
import Allocation from './pages/Allocation'
import Deliveries from './pages/volunteer/Deliveries'
import DeliveryManagement from './pages/ngo/DeliveryManagement'
import Analytics from './pages/ngo/Analytics'
import MapView from './pages/MapView'

function Screens() {
  const { user } = useAuth()

  if (!user) return <Login />

  // Pages that belong to one role send everyone else back to their dashboard
  const only = (roles, page) => (roles.includes(user.role) ? page : <Navigate to="/" replace />)

  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<Dashboard key={user.user_id} />} />
        <Route path="/inventory" element={only(['NGO', 'DONOR'], <Inventory />)} />
        <Route path="/allocation" element={only(['NGO'], <Allocation />)} />
        <Route path="/deliveries" element={only(['VOLUNTEER'], <Deliveries />)} />
        <Route path="/delivery-management" element={only(['NGO'], <DeliveryManagement />)} />
        <Route path="/map" element={only(['NGO', 'VOLUNTEER'], <MapView />)} />
        <Route path="/analytics" element={only(['NGO'], <Analytics />)} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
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
