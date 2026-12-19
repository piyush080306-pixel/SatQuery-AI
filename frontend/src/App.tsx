import { Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "./components/layout/AppLayout";
import { ConsolePage } from "./pages/ConsolePage";
import { ChangeDetectionPage } from "./pages/ChangeDetectionPage";
import { ModelsPage } from "./pages/ModelsPage";
import { EvaluationPage } from "./pages/EvaluationPage";
import { HistoryPage } from "./pages/HistoryPage";
import { NotFoundPage } from "./pages/NotFoundPage";

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Navigate to="/console" replace />} />
        <Route path="/console" element={<ConsolePage />} />
        <Route path="/workspace/change-detection" element={<ChangeDetectionPage />} />
        <Route path="/models" element={<ModelsPage />} />
        <Route path="/evaluation" element={<EvaluationPage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
