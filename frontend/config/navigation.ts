import {
  Activity,
  BarChart3,
  BookOpen,
  Boxes,
  CreditCard,
  Cpu,
  FlaskConical,
  Gauge,
  KeyRound,
  LayoutDashboard,
  type LucideIcon,
  Receipt,
  Server,
  Settings,
  Sparkles,
  Tags,
  Users,
  Wallet,
  Wand2,
} from 'lucide-react';

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
  exact?: boolean;
}

export const userNav: NavItem[] = [
  { label: 'Overview', href: '/dashboard', icon: LayoutDashboard, exact: true },
  { label: 'AI Models', href: '/dashboard/models', icon: Boxes },
  { label: 'Catalogue détaillé', href: '/catalog', icon: BookOpen },
  { label: 'Laboratoire IA', href: '/dashboard/lab', icon: Sparkles },
  { label: 'API Playground', href: '/dashboard/playground', icon: FlaskConical },
  { label: 'API Keys', href: '/dashboard/api-keys', icon: KeyRound },
  { label: 'Usage & Analytics', href: '/dashboard/usage', icon: BarChart3 },
  { label: 'Wallet', href: '/dashboard/wallet', icon: Wallet },
  { label: 'Billing History', href: '/dashboard/billing', icon: Receipt },
  { label: 'Documentation', href: '/docs', icon: BookOpen },
  { label: 'Settings', href: '/dashboard/settings', icon: Settings },
];

export const adminNav: NavItem[] = [
  { label: 'Overview', href: '/admin', icon: LayoutDashboard, exact: true },
  { label: 'Users', href: '/admin/users', icon: Users },
  { label: 'AI Models', href: '/admin/models', icon: Sparkles },
  { label: 'Catalogue', href: '/admin/catalog', icon: BookOpen },
  { label: 'Model Manager', href: '/admin/model-manager', icon: Wand2 },
  { label: 'API Usage', href: '/admin/usage', icon: Activity },
  { label: 'Transactions', href: '/admin/transactions', icon: CreditCard },
  { label: 'Pricing', href: '/admin/pricing', icon: Tags },
  { label: 'Infrastructure', href: '/admin/infrastructure', icon: Server, exact: true },
  { label: 'Tests & diagnostics', href: '/admin/diagnostics', icon: Activity },
  { label: "Serveurs d'inférence", href: '/admin/infrastructure/providers', icon: Cpu },
  { label: 'Generations', href: '/admin/generations', icon: Cpu },
  { label: 'Settings', href: '/admin/settings', icon: Gauge },
];
