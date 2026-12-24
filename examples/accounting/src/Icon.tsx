// Icons: Lucide (https://lucide.dev), one set for the whole app. Names are the app's own.
import {
  Banknote, BookOpen, Building2, Calendar, Check, ChartColumn, Download, Eye, FileDown, FileText,
  Landmark, LayoutDashboard, Link2, List, Lock, Moon, Pencil, Percent, Plus, Sun, SlidersHorizontal,
  LogOut, User, CircleHelp, TrendingUp, TriangleAlert, Upload, Users, Wallet, X, Trash2, Undo2, ShoppingCart, Package, ScrollText,
  type LucideIcon,
} from "lucide-react";

const ICONS = {
  dashboard: LayoutDashboard, invoice: FileText, journal: BookOpen, contacts: Users, bank: Landmark,
  reports: ChartColumn, company: Building2, plus: Plus, pdf: FileDown, check: Check, download: Download,
  upload: Upload, close: X, trash: Trash2, up: TrendingUp, warning: TriangleAlert, calendar: Calendar,
  lock: Lock, percent: Percent, link: Link2, edit: Pencil, money: Wallet, book: BookOpen, sun: Sun,
  moon: Moon, logout: LogOut, user: User, sliders: SlidersHorizontal, eye: Eye, list: List, cash: Banknote,
  refund: Undo2, purchases: ShoppingCart, catalog: Package, statement: ScrollText, help: CircleHelp,
} satisfies Record<string, LucideIcon>;

export type IconName = keyof typeof ICONS;

export function Icon({ name, size = 18, title }: { name: IconName; size?: number; title?: string }) {
  const Glyph = ICONS[name];
  return <Glyph className="icon" size={size} strokeWidth={1.75} aria-hidden={title ? undefined : true} aria-label={title} role={title ? "img" : undefined} />;
}
