import { useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@radix-ui/react-tabs';

// Mock data for demonstration
const mockContract = {
  id: '1',
  rc_number: 'RC-2024-00001',
  customer_name: 'Acme Corporation',
  customer_number: 'CUST-1234',
  status: 'ACTIVE',
  contract_date: '2024-01-15',
  contract_start_date: '2024-02-01',
  contract_end_date: '2025-01-31',
  contract_value: 125000.00,
  transaction_price: 125000.00,
  billings: 100000.00,
  revenue_to_date: 35000.00,
  contract_asset: 0,
  contract_liability: 65000.00,
  unreleased_revenue: 0,
  future_scheduled_revenue: 90000.00,
  currency: 'USD',
  hold_revenue: false,
  hold_transfer: false,
};

const mockLines = [
  {
    id: '1',
    item_number: 'SAAS-PRO',
    description: 'SaaS Pro Plan - Annual',
    rev_start_date: '2024-02-01',
    rev_end_date: '2025-01-31',
    quantity: 100,
    unit_price: 1000.00,
    extended_price: 100000.00,
    allocated_price: 100000.00,
    ssp_value: 110000.00,
    released: 28000.00,
    unreleased: 72000.00,
    status: 'ACTIVE',
  },
  {
    id: '2',
    item_number: 'PS-IMPLEMENT',
    description: 'Implementation Services',
    rev_start_date: '2024-02-01',
    rev_end_date: '2024-05-31',
    quantity: 50,
    unit_price: 500.00,
    extended_price: 25000.00,
    allocated_price: 25000.00,
    ssp_value: 24000.00,
    released: 25000.00,
    unreleased: 0,
    status: 'SATISFIED',
  },
];

const formatCurrency = (value: number) => {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
  }).format(value);
};

const formatDate = (date: string) => {
  return new Date(date).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
};

export default function ContractDetail() {
  const { id: _id } = useParams<{ id: string }>();
  const [selectedLevel, setSelectedLevel] = useState<'RC' | 'POB' | 'LINE'>('LINE');

  // In real implementation, fetch contract details from API using id
  // Currently using mock data
  const contract = mockContract;
  const lines = mockLines;

  return (
    <div className="space-y-6">
      {/* Breadcrumb */}
      <div className="flex items-center space-x-2 text-sm">
        <Link to="/workbench" className="text-primary-600 hover:text-primary-900">
          Workbench
        </Link>
        <span className="text-gray-400">/</span>
        <span className="text-gray-600">{contract.rc_number}</span>
      </div>

      {/* Header */}
      <div className="card">
        <div className="card-body">
          <div className="flex justify-between items-start">
            <div>
              <h2 className="text-2xl font-bold text-gray-900">{contract.rc_number}</h2>
              <p className="text-gray-600">{contract.customer_name}</p>
              <div className="mt-2 flex space-x-4">
                <span className="badge badge-success">{contract.status}</span>
                <span className="text-sm text-gray-500">
                  Contract Date: {formatDate(contract.contract_date)}
                </span>
                <span className="text-sm text-gray-500">
                  Term: {formatDate(contract.contract_start_date)} - {formatDate(contract.contract_end_date)}
                </span>
              </div>
            </div>
            <div className="flex space-x-3">
              <button className="btn btn-secondary btn-md">
                Notes / Attachments
              </button>
              <button className="btn btn-primary btn-md">
                Actions
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Metrics */}
      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-4">
        <div className="metric-card">
          <div className="metric-value">{formatCurrency(contract.contract_value)}</div>
          <div className="metric-label">Contract Value</div>
        </div>
        <div className="metric-card">
          <div className="metric-value">{formatCurrency(contract.transaction_price)}</div>
          <div className="metric-label">Transaction Price</div>
        </div>
        <div className="metric-card">
          <div className="metric-value">{formatCurrency(contract.billings)}</div>
          <div className="metric-label">Billings</div>
        </div>
        <div className="metric-card">
          <div className="metric-value text-green-600">{formatCurrency(contract.revenue_to_date)}</div>
          <div className="metric-label">Revenue to Date</div>
        </div>
        <div className="metric-card">
          <div className="metric-value text-yellow-600">{formatCurrency(contract.contract_asset)}</div>
          <div className="metric-label">Contract Asset</div>
        </div>
        <div className="metric-card">
          <div className="metric-value text-indigo-600">{formatCurrency(contract.contract_liability)}</div>
          <div className="metric-label">Contract Liability</div>
        </div>
        <div className="metric-card">
          <div className="metric-value">{formatCurrency(contract.unreleased_revenue)}</div>
          <div className="metric-label">Unreleased Revenue</div>
        </div>
        <div className="metric-card">
          <div className="metric-value">{formatCurrency(contract.future_scheduled_revenue)}</div>
          <div className="metric-label">Future Scheduled</div>
        </div>
      </div>

      {/* Tabs */}
      <Tabs defaultValue="contracts" className="space-y-4">
        <TabsList className="flex border-b border-gray-200">
          <TabsTrigger
            value="contracts"
            className="px-4 py-2 text-sm font-medium text-gray-600 border-b-2 border-transparent hover:text-gray-900 data-[state=active]:border-primary-500 data-[state=active]:text-primary-600"
          >
            Contracts / Orders
          </TabsTrigger>
          <TabsTrigger
            value="waterfall"
            className="px-4 py-2 text-sm font-medium text-gray-600 border-b-2 border-transparent hover:text-gray-900 data-[state=active]:border-primary-500 data-[state=active]:text-primary-600"
          >
            Waterfall
          </TabsTrigger>
          <TabsTrigger
            value="journal"
            className="px-4 py-2 text-sm font-medium text-gray-600 border-b-2 border-transparent hover:text-gray-900 data-[state=active]:border-primary-500 data-[state=active]:text-primary-600"
          >
            Journal Entries
          </TabsTrigger>
          <TabsTrigger
            value="allocation"
            className="px-4 py-2 text-sm font-medium text-gray-600 border-b-2 border-transparent hover:text-gray-900 data-[state=active]:border-primary-500 data-[state=active]:text-primary-600"
          >
            Allocation Summary
          </TabsTrigger>
          <TabsTrigger
            value="revenue"
            className="px-4 py-2 text-sm font-medium text-gray-600 border-b-2 border-transparent hover:text-gray-900 data-[state=active]:border-primary-500 data-[state=active]:text-primary-600"
          >
            Revenue Summary
          </TabsTrigger>
          <TabsTrigger
            value="vc"
            className="px-4 py-2 text-sm font-medium text-gray-600 border-b-2 border-transparent hover:text-gray-900 data-[state=active]:border-primary-500 data-[state=active]:text-primary-600"
          >
            VC Summary
          </TabsTrigger>
        </TabsList>

        <TabsContent value="contracts" className="card">
          <div className="card-body">
            {/* Level Selector */}
            <div className="flex justify-between items-center mb-4">
              <div className="flex space-x-2">
                <button
                  className={`btn ${selectedLevel === 'RC' ? 'btn-primary' : 'btn-secondary'} btn-sm`}
                  onClick={() => setSelectedLevel('RC')}
                >
                  RC Level
                </button>
                <button
                  className={`btn ${selectedLevel === 'POB' ? 'btn-primary' : 'btn-secondary'} btn-sm`}
                  onClick={() => setSelectedLevel('POB')}
                >
                  POB Level
                </button>
                <button
                  className={`btn ${selectedLevel === 'LINE' ? 'btn-primary' : 'btn-secondary'} btn-sm`}
                  onClick={() => setSelectedLevel('LINE')}
                >
                  Line & Charge Level
                </button>
              </div>
              <button className="btn btn-secondary btn-sm">Export</button>
            </div>

            {/* Lines Table */}
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Item</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Description</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Rev Start</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Rev End</th>
                    <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase">Qty</th>
                    <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase">Unit Price</th>
                    <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase">ESP</th>
                    <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase">Allocated</th>
                    <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase">SSP</th>
                    <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase">Released</th>
                    <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase">Unreleased</th>
                    <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
                  </tr>
                </thead>
                <tbody className="bg-white divide-y divide-gray-200">
                  {lines.map((line) => (
                    <tr key={line.id} className="hover:bg-gray-50">
                      <td className="px-4 py-3 whitespace-nowrap text-sm font-medium text-primary-600">
                        {line.item_number}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-900">
                        {line.description}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-600">
                        {formatDate(line.rev_start_date)}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-600">
                        {formatDate(line.rev_end_date)}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-900 text-right">
                        {line.quantity}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-900 text-right">
                        {formatCurrency(line.unit_price)}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-900 text-right">
                        {formatCurrency(line.extended_price)}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-900 text-right">
                        {formatCurrency(line.allocated_price)}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-sm text-gray-600 text-right">
                        {formatCurrency(line.ssp_value)}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-sm text-green-600 text-right">
                        {formatCurrency(line.released)}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-sm text-indigo-600 text-right">
                        {formatCurrency(line.unreleased)}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap">
                        <span className={`badge ${line.status === 'ACTIVE' ? 'badge-success' : 'badge-info'}`}>
                          {line.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="waterfall" className="card">
          <div className="card-body">
            <h3 className="text-lg font-semibold mb-4">Revenue Waterfall</h3>
            <div className="h-64 flex items-center justify-center bg-gray-50 rounded-lg">
              <p className="text-gray-500">Waterfall chart visualization coming soon...</p>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="journal" className="card">
          <div className="card-body">
            <h3 className="text-lg font-semibold mb-4">Journal Entries</h3>
            <p className="text-gray-500">Journal entry list coming soon...</p>
          </div>
        </TabsContent>

        <TabsContent value="allocation" className="card">
          <div className="card-body">
            <h3 className="text-lg font-semibold mb-4">Allocation Summary</h3>
            <p className="text-gray-500">Allocation breakdown coming soon...</p>
          </div>
        </TabsContent>

        <TabsContent value="revenue" className="card">
          <div className="card-body">
            <h3 className="text-lg font-semibold mb-4">Revenue Summary</h3>
            <p className="text-gray-500">Period revenue summary coming soon...</p>
          </div>
        </TabsContent>

        <TabsContent value="vc" className="card">
          <div className="card-body">
            <h3 className="text-lg font-semibold mb-4">Variable Consideration Summary</h3>
            <p className="text-gray-500">VC adjustments coming soon...</p>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}