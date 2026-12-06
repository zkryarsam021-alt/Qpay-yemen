import { Analytics } from '@vercel/analytics/react'
import './App.css'

function App() {
  return (
    <>
      <div className="min-h-screen bg-gray-100">
        <div className="container mx-auto px-4 py-8">
          <h1 className="text-4xl font-bold text-center mb-8">
            QPay Yemen — POS Reconciliation Middleware
          </h1>
          <div className="bg-white rounded-lg shadow-md p-6">
            <p className="text-gray-700 mb-4">
              Reconcile real-time POS cashier transactions with Kuraimi, Jowali, and Jeeb wallet payment notifications.
            </p>
            <p className="text-gray-700">
              HMAC-verified webhooks, dynamic QR codes, and one-click reconciliation reports.
            </p>
          </div>
        </div>
      </div>
      <Analytics />
    </>
  )
}

export default App
