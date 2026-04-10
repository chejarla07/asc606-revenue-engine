import { useState } from 'react';
import { Link } from 'react-router-dom';

// Mock data for demonstration
const mockContracts = [
  {
    id: '1',
    rc_number: 'RC-2024-00001',
    customer_name: 'Acme Corporation',
    status: 'ACTIVE',
    contract_value: 125000.00,
    billings: 100000.00,
    revenue_to_date: 35000.00,
    contract_asset: 0,
    contract_liability: 65000.00,
    hold_status: 'None',
  },
  {
    id: '2',
    rc_number: 'RC-2024-00002',
    customer_name: 'Beta Industries',
    status: 'ACTIVE',
    contract_value: 85000.00,
    billings: 60000.00,
    revenue_to_date: 25000.00,
    contract_asset: 5000.00,
    contract_liability: 35000.00,
    hold_status: 'None',
  },
  {
    id: '3',
    rc_number: 'RC-2024-00003',
    customer_name: 'Gamma Solutions',
    status: 'PENDING_APPROVAL',
    contract_value: 250000.00,
    billings: 0,
    revenue_to_date: 0,
    contract_asset: 0,
    contract_liability: 0,
    hold_status: 'SSP Range',
  },
];

const formatCurrency = (value: number) => {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
  }).format(value);
};

const getStatusBadge = (status: string) => {
  const statusClasses: Record<string, string> = {
    ACTIVE: 'badge-success',
    PENDING_APPROVAL: 'badge-warning',
    CLOSED: 'badge-info',
    CANCELLED: 'badge-error',
  };
  return (
    <span className={`badge ${statusClasses[status] || 'badge-info'}`}>
      {status}
    </span>
  );
};

export default function WorkbenchList() {
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');

  // In real implementation, this would use useQuery to fetch from API
  // const { data: contracts, isLoading } = useQuery({
  //   queryKey: ['contracts', searchTerm, statusFilter],
  //   queryFn: () => fetchContracts(searchTerm, statusFilter),
  // });

  const contracts = mockContracts;

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Revenue Workbench</h2>
          <p className="mt-1 text-sm text-gray-500">
            Manage revenue contracts, performance obligations, and recognition schedules
          </p>
        </div>
        <div className="flex space-x-3">
          <button className="btn btn-secondary btn-md">Export</button>
          <button className="btn btn-primary btn-md">+ New Contract</button>
        </div>
      </div>

      {/* Filters */}
      <div className="card">
        <div className="card-body">
          <div className="flex flex-wrap gap-4">
            <div className="flex-1 min-w-64">
              <label className="form-label">Search</label>
              <input
                type="text"
                className="form-input"
                placeholder="Search by RC number or customer..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
              />
            </div>
            <div className="w-48">
              <label className="form-label">Status</label>
              <select
                className="form-input"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="ALL">All Statuses</option>
                <option value="ACTIVE">Active</option>
                <option value="PENDING_APPROVAL">Pending Approval</option>
                <option value="CLOSED">Closed</option>
                <option value="CANCELLED">Cancelled</option>
              </select>
            </div>
          </div>
        </div>
      </div>

      {/* Contracts Table */}
      <div className="card">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  RC Number
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Customer
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Status
                </th>
                <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Contract Value
                </th>
                <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Billings
                </th>
                <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Revenue to Date
                </th>
                <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Contract Asset
                </th>
                <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Contract Liability
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Hold Status
                </th>
              </tr>
            </thead>
            <tbody className="bg-white divide-y divide-gray-200">
              {contracts.map((contract) => (
                <tr key={contract.id} className="hover:bg-gray-50">
                  <td className="px-6 py-4 whitespace-nowrap">
                    <Link
                      to={`/workbench/${contract.id}`}
                      className="text-primary-600 hover:text-primary-900 font-medium"
                    >
                      {contract.rc_number}
                    </Link>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                    {contract.customer_name}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    {getStatusBadge(contract.status)}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900 text-right">
                    {formatCurrency(contract.contract_value)}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900 text-right">
                    {formatCurrency(contract.billings)}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900 text-right">
                    {formatCurrency(contract.revenue_to_date)}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-right">
                    <span className={contract.contract_asset > 0 ? 'text-green-600' : 'text-gray-500'}>
                      {formatCurrency(contract.contract_asset)}
                    </span>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-right">
                    <span className={contract.contract_liability > 0 ? 'text-indigo-600' : 'text-gray-500'}>
                      {formatCurrency(contract.contract_liability)}
                    </span>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm">
                    {contract.hold_status === 'None' ? (
                      <span className="text-gray-400">-</span>
                    ) : (
                      <span className="badge badge-warning">{contract.hold_status}</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between">
        <div className="text-sm text-gray-500">
          Showing {contracts.length} of {contracts.length} contracts
        </div>
        <div className="flex space-x-2">
          <button className="btn btn-secondary btn-sm" disabled>
            Previous
          </button>
          <button className="btn btn-secondary btn-sm" disabled>
            Next
          </button>
        </div>
      </div>
    </div>
  );
}