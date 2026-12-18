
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

function Screens() {
  const { user } = useAuth()

  if (!user) return <Login />

  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<Dashboard key={user.user_id} />} />
        <Route path="/inventory" element={<Inventory />} />
        <Route path="/allocation" element={<Allocation />} />
        <Route path="/deliveries" element={<Deliveries />} />
        <Route path="/delivery-management" element={<DeliveryManagement />} />
        <Route path="/analytics" element={<Analytics />} />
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
