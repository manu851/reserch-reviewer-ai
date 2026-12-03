import { Navigate, Route, Routes } from 'react-router-dom'
import AppShell from './components/AppShell'
import { useAuth } from './context/AuthContext'
import {
  AnalysisPage, AskPage, AuthPage, ComparePage, DashboardPage, EvaluationPage,
  GapsPage, HistoryPage, LibraryPage, LiteratureReviewPage, SettingsPage, UploadPage,
} from './pages/Pages'

function SessionGate({ children }) {
  const { user, ready } = useAuth()
  if (!ready) return <div className="loading-screen"><span className="spinner" />Loading your workspace</div>
  return user ? children : <Navigate to="/login" replace />
}

function AuthRoute({ mode }) {
  const { user, ready } = useAuth()
  if (!ready) return <div className="loading-screen"><span className="spinner" />Loading</div>
  return user ? <Navigate to="/" replace /> : <AuthPage mode={mode} />
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthRoute mode="login" />} />
      <Route path="/register" element={<AuthRoute mode="register" />} />
      <Route element={<SessionGate><AppShell /></SessionGate>}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/upload" element={<UploadPage />} />
        <Route path="/library" element={<LibraryPage />} />
        <Route path="/analysis" element={<AnalysisPage />} />
        <Route path="/compare" element={<ComparePage />} />
        <Route path="/gaps" element={<GapsPage />} />
        <Route path="/literature-review" element={<LiteratureReviewPage />} />
        <Route path="/ask" element={<AskPage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/evaluation" element={<EvaluationPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
