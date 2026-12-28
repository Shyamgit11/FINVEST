import {
  BookOpenText, BriefcaseBusiness, CandlestickChart, FileSpreadsheet, LayoutDashboard, ListFilter, MessagesSquare, Settings, ShieldAlert, Star,
  type LucideIcon,
} from 'lucide-react'

export const NAVIGATION: { to: string; label: string; icon: LucideIcon; also?: string }[] = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/markets', label: 'Markets', icon: CandlestickChart, also: '/companies' },
  { to: '/portfolio', label: 'Portfolio', icon: BriefcaseBusiness },
  { to: '/analyst', label: 'AI Analyst', icon: MessagesSquare },
  { to: '/screener', label: 'Stock Screener', icon: ListFilter },
  { to: '/statements', label: 'Financial Statements', icon: FileSpreadsheet },
  { to: '/risk', label: 'Risk Analytics', icon: ShieldAlert },
  { to: '/reports', label: 'Research Reports', icon: BookOpenText },
  { to: '/watchlist', label: 'Watchlist', icon: Star },
  { to: '/settings', label: 'Settings', icon: Settings },
]
