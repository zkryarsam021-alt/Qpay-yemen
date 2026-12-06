import { useState, useEffect } from 'react';
import { AuthProvider, useAuth } from '@/context/AuthContext';
import { LoginScreen } from '@/components/LoginScreen';
import { AppShell, type PageKey } from '@/components/AppShell';
import { DashboardPage } from '@/pages/DashboardPage';
import { TransactionsPage } from '@/pages/TransactionsPage';
import { QRPage } from '@/pages/QRPage';
import { BranchesPage } from '@/pages/BranchesPage';
import { CashiersPage } from '@/pages/CashiersPage';
import { WebhooksPage } from '@/pages/WebhooksPage';
import { ApiKeysPage } from '@/pages/ApiKeysPage';
import { ReportsPage } from '@/pages/ReportsPage';
import { BillingPage } from '@/pages/BillingPage';
import { ActivityPage } from '@/pages/ActivityPage';
import { ReceiptsDashboard } from '@/components/ReceiptsDashboard';

function AppContent() {
  const { isAuthenticated } = useAuth();
  const [page, setPage] = useState<PageKey | 'receipts'>('dashboard');

  useEffect(() => {
    document.documentElement.dir = 'rtl';
    document.documentElement.lang = 'ar';
  }, []);

  if (!isAuthenticated) return <LoginScreen />;

  const pages: Record<string, React.ReactNode> = {
    dashboard: <DashboardPage />,
    transactions: <TransactionsPage />,
    receipts: <ReceiptsDashboard />,
    qr: <QRPage />,
    branches: <BranchesPage />,
    cashiers: <CashiersPage />,
    webhooks: <WebhooksPage />,
    apikeys: <ApiKeysPage />,
    reports: <ReportsPage />,
    billing: <BillingPage />,
    activity: <ActivityPage />,
  };

  return (
    <AppShell current={page as PageKey} onNavigate={(p) => setPage(p)}>
      {pages[page] || <DashboardPage />}
    </AppShell>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}