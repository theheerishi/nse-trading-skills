import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Shell from './components/Shell'
import StockPage from './pages/StockPage'
import PicksPage from './pages/PicksPage'
import TradesPage from './pages/TradesPage'
import LearnPage from './pages/LearnPage'
import MarketPage from './pages/MarketPage'
import { api, type Any } from './lib/api'
import { useLocal } from './lib/store'

export default function App() {
  const [budget, setBudget] = useLocal('budget', 2000)
  const [meta, setMeta] = useState<Any>({ watchlist: ['BANKINDIA', 'KOTAKBANK', 'BEL'], glossary: [], demo: false })
  useEffect(() => { api.meta().then(setMeta).catch(() => {}) }, [])
  return (
    <BrowserRouter>
      <Shell budget={budget} setBudget={setBudget} demo={meta.demo}>
        <Routes>
          <Route path="/" element={<Navigate to="/market" replace />} />
          <Route path="/market" element={<MarketPage />} />
          <Route path="/stock" element={<StockPage budget={budget} watchlist={meta.watchlist} />} />
          <Route path="/stock/:symbol" element={<StockPage budget={budget} watchlist={meta.watchlist} />} />
          <Route path="/stock/:symbol/:fn" element={<StockPage budget={budget} watchlist={meta.watchlist} />} />
          <Route path="/picks" element={<PicksPage budget={budget} />} />
          <Route path="/trades" element={<TradesPage />} />
          <Route path="/learn" element={<LearnPage glossary={meta.glossary} />} />
        </Routes>
      </Shell>
    </BrowserRouter>
  )
}
