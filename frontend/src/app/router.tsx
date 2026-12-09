import { Navigate, Route, Routes } from "react-router-dom";
import { DashboardLayout } from "@/layouts/DashboardLayout";
import { AnalyticsPage } from "@/pages/Analytics/AnalyticsPage";
import { DataQualityPage } from "@/pages/DataQuality/DataQualityPage";
import { MarketExplorerPage } from "@/pages/MarketExplorer/MarketExplorerPage";
import { OverviewPage } from "@/pages/Overview/OverviewPage";
import { PipelineMonitoringPage } from "@/pages/PipelineMonitoring/PipelineMonitoringPage";
import { SymbolDetailsPage } from "@/pages/SymbolDetails/SymbolDetailsPage";
import { SystemStatusPage } from "@/pages/SystemStatus/SystemStatusPage";

export function AppRouter() {
  return (
    <Routes>
      <Route element={<DashboardLayout />}>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/explorer" element={<MarketExplorerPage />} />
        <Route path="/symbols" element={<SymbolDetailsPage />} />
        <Route path="/symbols/:symbol" element={<SymbolDetailsPage />} />
        <Route path="/analytics" element={<AnalyticsPage />} />
        <Route path="/pipeline" element={<PipelineMonitoringPage />} />
        <Route path="/quality" element={<DataQualityPage />} />
        <Route path="/system" element={<SystemStatusPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
