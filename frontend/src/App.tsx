import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { BackendWakeGate } from './components/BackendWakeGate'
import { Layout } from './components/Layout'
import { AlertsPage } from './features/AlertsPage'
import { AnalyticsPage } from './features/AnalyticsPage'
import { AssistantPage } from './features/AssistantPage'
import { EventsPage } from './features/EventsPage'
import { FrameExplorerPage } from './features/FrameExplorerPage'
import { LiveMonitoringPage } from './features/LiveMonitoringPage'
import { OverviewPage } from './features/OverviewPage'
import { SettingsPage } from './features/SettingsPage'
import { TimelinePage } from './features/TimelinePage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 2000,
    },
  },
})

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BackendWakeGate>
        <BrowserRouter>
          <Routes>
            <Route element={<Layout />}>
              <Route path="/" element={<OverviewPage />} />
              <Route path="/live" element={<LiveMonitoringPage />} />
              <Route path="/timeline" element={<TimelinePage />} />
              <Route path="/frames" element={<FrameExplorerPage />} />
              <Route path="/events" element={<EventsPage />} />
              <Route path="/alerts" element={<AlertsPage />} />
              <Route path="/analytics" element={<AnalyticsPage />} />
              <Route path="/assistant" element={<AssistantPage />} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="*" element={<OverviewPage />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </BackendWakeGate>
    </QueryClientProvider>
  )
}

export default App
