import { MotionConfig } from "motion/react";
import { Navigate, Route, Routes } from "react-router-dom";
import EvaluationCenterPage from "@/pages/EvaluationCenter";
import ModelTestingPage from "@/pages/ModelTesting";
import BenchmarkCenterPage from "@/pages/BenchmarkCenter";
import RedTeamingPage from "@/pages/RedTeaming";
import ModelComparisonPage from "@/pages/ModelComparison";
import DatasetManagerPage from "@/pages/DatasetManager";
import ReportsPage from "@/pages/Reports";

export function App(): JSX.Element {
  return (
    <MotionConfig reducedMotion="user">
      <Routes>
        <Route path="/" element={<EvaluationCenterPage />} />
        <Route path="/testing" element={<ModelTestingPage />} />
        <Route path="/benchmarks" element={<BenchmarkCenterPage />} />
        <Route path="/red-teaming" element={<RedTeamingPage />} />
        <Route path="/comparison" element={<ModelComparisonPage />} />
        <Route path="/datasets" element={<DatasetManagerPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </MotionConfig>
  );
}

export default App;
