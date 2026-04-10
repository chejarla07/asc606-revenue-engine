import { Routes, Route, Navigate } from 'react-router-dom';
import Layout from './components/Layout';
import WorkbenchList from './pages/workbench/WorkbenchList';
import ContractDetail from './pages/workbench/ContractDetail';

function App() {
  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<Navigate to="/workbench" replace />} />
        <Route path="workbench" element={<WorkbenchList />} />
        <Route path="workbench/:id" element={<ContractDetail />} />
        <Route path="reports/*" element={<div className="p-6">Reports - Coming Soon</div>} />
        <Route path="policy/*" element={<div className="p-6">Policy Configuration - Coming Soon</div>} />
        <Route path="settings/*" element={<div className="p-6">Settings - Coming Soon</div>} />
      </Route>
    </Routes>
  );
}

export default App;