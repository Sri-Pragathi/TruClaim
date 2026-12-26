import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { BaseLayout } from "./layouts/BaseLayout";
import { DesignSystemPage } from "./pages/DesignSystemPage";
import { FoundationPage } from "./pages/FoundationPage";

export function App() {
  return (
    <BrowserRouter>
      <BaseLayout>
        <Routes>
          <Route path="/" element={<FoundationPage />} />
          <Route path="/design-system" element={<DesignSystemPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BaseLayout>
    </BrowserRouter>
  );
}

export default App;
