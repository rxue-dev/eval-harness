import { Routes, Route } from 'react-router-dom'
import Navbar from './components/Navbar'
import Dashboard from './pages/Dashboard'
import Suites from './pages/Suites'
import SuiteDetail from './pages/SuiteDetail'
import RunDetail from './pages/RunDetail'
import Compare from './pages/Compare'
import Trends from './pages/Trends'

export default function App() {
  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar />
      <main className="max-w-7xl mx-auto px-6 py-8">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/suites" element={<Suites />} />
          <Route path="/suites/:id" element={<SuiteDetail />} />
          <Route path="/runs/:id" element={<RunDetail />} />
          <Route path="/compare" element={<Compare />} />
          <Route path="/trends" element={<Trends />} />
        </Routes>
      </main>
    </div>
  )
}
