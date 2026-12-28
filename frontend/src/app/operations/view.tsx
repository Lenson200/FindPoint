"use client";

import Link from "next/link";
import {
  Bell, Boxes, Building2, CalendarDays, Check, ChevronDown, CircleDollarSign,
  ClipboardList, LayoutDashboard, LoaderCircle, LogOut, Menu, MessageSquareText,
  PackageCheck, RefreshCw, Search, Settings, ShieldCheck, ShoppingCart, Tag, Users, X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  displayStatus, operationsAuthExpiredEvent, operationsBase, opsMutation, opsRequest, opsUpload, OperationsError, statusTone,
  type DashboardData, type StaffUser,
} from "@/lib/operations";
import "./operations.css";

type Section = "overview" | "enquiries" | "products" | "customers" | "suppliers" | "bookings" | "orders" | "pricing" | "settings";
type RecordItem = Record<string, unknown>;

const sections: Array<{ id: Section; label: string; icon: typeof LayoutDashboard }> = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "enquiries", label: "Enquiries", icon: MessageSquareText },
  { id: "products", label: "Products", icon: Boxes },
  { id: "customers", label: "Customers", icon: Users },
  { id: "suppliers", label: "Suppliers", icon: Building2 },
  { id: "bookings", label: "Bookings", icon: CalendarDays },
  { id: "orders", label: "Orders", icon: ShoppingCart },
  { id: "pricing", label: "Account pricing", icon: Tag },
];

const endpointFor: Partial<Record<Section, string>> = {
  enquiries: "/enquiries/", products: "/products/", customers: "/customers/",
  suppliers: "/supplier-registrations/", bookings: "/bookings/", orders: "/orders/", pricing: "/customer-prices/",
};

function normalizeUser(user: StaffUser & { full_name?: string }) {
  return { ...user, name: user.name || user.full_name || user.username };
}

function normalizeNotification(item: RecordItem | DashboardData["notifications"][number]) {
  const record = item as RecordItem;
  const type = String(record.type || "enquiry");
  return {
    id: String(record.id),
    type,
    title: String(record.title || record.subject || record.reference || "New activity"),
    message: String(record.message || (type === "customer_approval" ? "Customer account is awaiting review." : `Status: ${displayStatus(String(record.status || "new"))}`)),
    url: String(record.url || ""),
    created_at: String(record.created_at || new Date().toISOString()),
  };
}

function normalizeRecord(section: Section, record: RecordItem): RecordItem {
  if (section === "products") {
    const category = record.category as RecordItem | undefined;
    return { ...record, category_id: category?.id || record.category_id, category_name: category?.name || record.category, status: record.is_active ? "active" : "inactive" };
  }
  if (section === "customers") {
    const user = record.user as RecordItem | undefined;
    return { ...record, name: user?.full_name || user?.username || record.name, email: user?.email, user_id: user?.id };
  }
  if (section === "suppliers") {
    const contact = record.contact as RecordItem | undefined;
    return { ...record, email: contact?.email, name: contact?.name };
  }
  if (section === "bookings") {
    return { ...record, scheduled_for: record.event_date || record.starts_at };
  }
  if (section === "orders") {
    const customer = record.customer as RecordItem | undefined;
    return { ...record, customer_name: customer?.full_name || customer?.username || "Customer" };
  }
  if (section === "pricing") {
    const customer = record.user as RecordItem | undefined;
    const product = record.product as RecordItem | undefined;
    return {
      ...record,
      user_id: customer?.id,
      product_id: product?.id,
      customer_name: customer?.full_name || customer?.username,
      product_name: product?.name,
      status: record.is_active ? "active" : "inactive",
    };
  }
  return record;
}

function sectionForNotification(type: string): Section {
  if (type.includes("order")) return "orders";
  if (type.includes("customer")) return "customers";
  if (type.includes("supplier")) return "suppliers";
  if (type.includes("booking")) return "bookings";
  return "enquiries";
}

function StatusBadge({ value }: { value: string }) {
  return <span className={`ops-badge ops-badge--${statusTone[value] || "gray"}`}>{displayStatus(value)}</span>;
}

function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  return <div className="ops-modal-wrap" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
    <section className="ops-modal" role="dialog" aria-modal="true" aria-label={title}>
      <header><div><span>Find Point Operations</span><h2>{title}</h2></div><button onClick={onClose} aria-label="Close"><X size={20} /></button></header>
      {children}
    </section>
  </div>;
}

export function OperationsApp() {
  const [user, setUser] = useState<StaffUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [active, setActive] = useState<Section>("overview");
  const [mobileNav, setMobileNav] = useState(false);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");

  const notify = useCallback((message: string) => {
    setToast(message);
    window.setTimeout(() => setToast(""), 3500);
  }, []);

  useEffect(() => {
    opsRequest<StaffUser>("/me/")
      .then((data) => setUser(normalizeUser((data as unknown as { user?: StaffUser; authenticated?: boolean }).user || data)))
      .catch((reason) => {
        if (!(reason instanceof OperationsError) || reason.status !== 401) setError(reason instanceof Error ? reason.message : "Unable to connect.");
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    const expireSession = () => {
      setUser(null);
      setActive("overview");
      setError("Your staff session expired. Sign in again to continue.");
    };
    window.addEventListener(operationsAuthExpiredEvent, expireSession);
    return () => window.removeEventListener(operationsAuthExpiredEvent, expireSession);
  }, []);

  if (loading) return <div className="ops-splash"><LoaderCircle className="spin" /><strong>Find Point Operations</strong></div>;
  if (!user) return <StaffLogin error={error} onSuccess={setUser} />;

  return <div className="ops-app">
    <aside className={`ops-sidebar ${mobileNav ? "open" : ""}`}>
      <div className="ops-brand"><ShieldCheck size={29} /><div><strong>Find Point</strong><span>Operations</span></div><button onClick={() => setMobileNav(false)}><X /></button></div>
      <nav>
        {sections.map(({ id, label, icon: Icon }) => <button key={id} className={active === id ? "active" : ""} onClick={() => { setActive(id); setMobileNav(false); }}><Icon size={19} />{label}</button>)}
        <a className="ops-external-nav" href="/customer/preorders/operations/"><PackageCheck size={19} />Weekly pre-orders</a>
      </nav>
      <div className="ops-sidebar-footer">
        <button onClick={() => { setActive("settings"); setMobileNav(false); }} className={active === "settings" ? "active" : ""}><Settings size={19} />Settings</button>
        <div className="ops-user"><span>{(user.name || user.username).slice(0, 2).toUpperCase()}</span><div><strong>{user.name || user.username}</strong><small>{user.is_superuser ? "Administrator" : "Staff member"}</small></div>
          <button title="Sign out" onClick={async () => {
            try { await opsMutation("/logout/", "POST"); }
            finally { setUser(null); setError(""); }
          }}><LogOut size={18} /></button>
        </div>
      </div>
    </aside>
    <div className="ops-main">
      <header className="ops-topbar"><button className="mobile-menu" onClick={() => setMobileNav(true)}><Menu /></button><div><span>Find Point Trading & Services</span><strong>{active === "overview" ? "Operational dashboard" : sections.find((item) => item.id === active)?.label}</strong></div><div className="ops-top-actions"><NotificationBell onOpen={(section) => setActive(section)} /><Link href="/" target="_blank">View website</Link></div></header>
      <main className="ops-content">
        {active === "overview" && <Overview onNavigate={setActive} />}
        {endpointFor[active] && <Records section={active} notify={notify} />}
        {active === "settings" && <SettingsPage user={user} notify={notify} />}
      </main>
    </div>
    {toast && <div className="ops-toast"><Check size={17} />{toast}</div>}
  </div>;
}

function StaffLogin({ error: initialError, onSuccess }: { error: string; onSuccess: (user: StaffUser) => void }) {
  const [error, setError] = useState(initialError);
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState<"login" | "register" | "reset">("login");
  const [notice, setNotice] = useState("");
  const [resetLink, setResetLink] = useState<{ uid: string; token: string } | null>(null);
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const uid = params.get("uid");
    const token = params.get("token");
    if (uid && token) setResetLink({ uid, token });
  }, []);
  async function login(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const values: Record<string, unknown> = Object.fromEntries(new FormData(event.currentTarget));
      const response = await opsMutation<{ user: StaffUser }>("/login/", "POST", values);
      onSuccess(normalizeUser(response.user));
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Sign in failed."); }
    finally { setBusy(false); }
  }
  async function requestReset(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const values = Object.fromEntries(new FormData(event.currentTarget));
      const response = await opsMutation<{ detail: string }>("/password-reset/", "POST", values);
      setNotice(response.detail);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not request a password reset.");
    } finally { setBusy(false); }
  }
  async function register(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    const form = event.currentTarget;
    try {
      const values = Object.fromEntries(new FormData(form));
      const response = await opsMutation<{ detail: string }>("/register/", "POST", values);
      setNotice(response.detail);
      form.reset();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not submit your staff request.");
    } finally { setBusy(false); }
  }
  async function confirmReset(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const values = Object.fromEntries(new FormData(event.currentTarget));
      const response = await opsMutation<{ detail: string }>("/password-reset/confirm/", "POST", {
        ...resetLink,
        ...values,
      });
      setNotice(response.detail);
      setResetLink(null);
      window.history.replaceState({}, "", window.location.pathname);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not reset your password.");
    } finally { setBusy(false); }
  }
  return <main className="ops-login"><div className="ops-login-brand"><ShieldCheck /><span>Find Point<br />Operations</span></div><section>
    <p className="ops-kicker">Private staff workspace</p>
    <h1>{resetLink ? "Choose a new password." : mode === "reset" ? "Reset your password." : mode === "register" ? "Request staff access." : "Welcome back."}</h1>
    <p>{resetLink ? "Set a strong replacement password for your staff account." : mode === "reset" ? "Enter your staff email and we will send a one-time reset link if the account exists." : mode === "register" ? "Registration is limited to approved @findpointco.com staff email addresses. An administrator must approve your account before sign in." : "Use your authorised staff account to manage the Find Point digital business platform."}</p>
    {resetLink ? <form onSubmit={confirmReset}>
      <label>New password<input name="new_password" type="password" autoComplete="new-password" minLength={8} required /></label>
      {notice && <div className="ops-success">{notice}</div>}{error && <div className="ops-alert">{error}</div>}
      <button className="ops-primary" disabled={busy}>{busy ? <LoaderCircle className="spin" size={18} /> : <ShieldCheck size={18} />}Reset password</button>
    </form> : mode === "reset" ? <form onSubmit={requestReset}>
      <label>Staff email<input name="email" type="email" autoComplete="email" required /></label>
      {notice && <div className="ops-success">{notice}</div>}{error && <div className="ops-alert">{error}</div>}
      <button className="ops-primary" disabled={busy}>{busy ? <LoaderCircle className="spin" size={18} /> : <ShieldCheck size={18} />}Send reset link</button>
      <button className="ops-login-link" type="button" onClick={() => { setMode("login"); setError(""); setNotice(""); }}>Back to sign in</button>
    </form> : mode === "register" ? <form onSubmit={register}>
      <label>Company email<input name="email" type="email" autoComplete="email" pattern=".+@findpointco\.com" title="Use your @findpointco.com email address" required /></label>
      <label>Username<input name="username" autoComplete="username" required /></label>
      <div className="ops-login-name-grid"><label>First name<input name="first_name" autoComplete="given-name" required /></label><label>Last name<input name="last_name" autoComplete="family-name" required /></label></div>
      <label>Password<input name="password" type="password" autoComplete="new-password" minLength={8} required /></label>
      {notice && <div className="ops-success">{notice}</div>}{error && <div className="ops-alert">{error}</div>}
      <button className="ops-primary" disabled={busy}>{busy ? <LoaderCircle className="spin" size={18} /> : <ShieldCheck size={18} />}Request staff access</button>
      <button className="ops-login-link" type="button" onClick={() => { setMode("login"); setError(""); setNotice(""); }}>Already approved? Sign in</button>
    </form> : <form onSubmit={login}><label>Username or email<input name="username" autoComplete="username" required /></label><label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
      {notice && <div className="ops-success">{notice}</div>}{error && <div className="ops-alert">{error}</div>}<button className="ops-primary" disabled={busy}>{busy ? <LoaderCircle className="spin" size={18} /> : <ShieldCheck size={18} />}Secure sign in</button>
      <button className="ops-login-link" type="button" onClick={() => { setMode("register"); setError(""); setNotice(""); }}>New staff? Request access</button>
      <button className="ops-login-link" type="button" onClick={() => { setMode("reset"); setError(""); setNotice(""); }}>Forgot password?</button>
    </form>}
    <small>Access is logged. Contact a Find Point administrator if you cannot sign in.</small>
  </section></main>;
}

function NotificationBell({ onOpen }: { onOpen: (section: Section) => void }) {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<DashboardData["notifications"]>([]);
  const load = useCallback(() => {
    opsRequest<{results:DashboardData["notifications"]}>("/notifications/")
      .then((data)=>setItems(data.results.map(normalizeNotification)))
      .catch(() => setItems([]));
  }, []);
  useEffect(() => {
    load();
    const timer = window.setInterval(load, 60000);
    return () => window.clearInterval(timer);
  }, [load]);
  return <div className="ops-notifications"><button title="Notifications" onClick={() => setOpen(!open)}><Bell size={20} />{items.length > 0 && <i>{Math.min(items.length, 9)}</i>}</button>{open && <div className="ops-notification-panel"><header><strong>Notifications</strong><button onClick={() => setOpen(false)}><X size={17}/></button></header>{items.length === 0 ? <p>You are all caught up.</p> : items.slice(0, 8).map((item) => <button key={item.id} onClick={() => { onOpen(sectionForNotification(item.type)); setOpen(false); }}><span><Bell size={15}/></span><div><strong>{item.title}</strong><p>{item.message}</p></div></button>)}</div>}</div>;
}

function Overview({ onNavigate }: { onNavigate: (section: Section) => void }) {
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const load = useCallback(() => {
    setLoading(true);
    setError("");
    opsRequest<DashboardData>("/dashboard/")
      .then((result)=>setData({...result,notifications:result.notifications.map(normalizeNotification)}))
      .catch((reason) => setError(reason instanceof Error ? reason.message : "Unable to load the dashboard."))
      .finally(() => setLoading(false));
  }, []);
  useEffect(() => {
    load();
    const timer = window.setInterval(load, 60000);
    return () => window.clearInterval(timer);
  }, [load]);
  const metrics = [
    { id: "enquiries" as Section, label: "Open enquiries", value: data?.counts.open_enquiries || 0, icon: MessageSquareText, tone: "blue" },
    { id: "customers" as Section, label: "Customers awaiting approval", value: data?.counts.customers_pending_approval || 0, icon: Users, tone: "amber" },
    { id: "suppliers" as Section, label: "Supplier submissions", value: data?.counts.supplier_registrations || 0, icon: Building2, tone: "purple" },
    { id: "orders" as Section, label: "Active orders", value: data?.counts.open_orders || 0, icon: ShoppingCart, tone: "green" },
    { id: "bookings" as Section, label: "Upcoming bookings", value: (data?.counts.upcoming_events || 0) + (data?.counts.upcoming_consultations || 0), icon: CalendarDays, tone: "blue" },
    { id: "products" as Section, label: "Active products", value: data?.counts.active_products || 0, icon: Boxes, tone: "purple" },
  ];
  return <><div className="ops-page-title"><div><p className="ops-kicker">Today at Find Point</p><h1>Operations overview</h1><span>Review new requests, keep fulfilment moving and manage your commercial catalogue.</span>{data?.generated_at && <small className="ops-updated">Updated {new Date(data.generated_at).toLocaleString("en-QA")}</small>}</div><div className="ops-page-actions"><button className="ops-secondary" onClick={load} disabled={loading}><RefreshCw className={loading ? "spin" : ""} size={16}/>Refresh</button><button className="ops-primary" onClick={() => onNavigate("products")}><Boxes size={17}/>Add product</button></div></div>
    {error && <div className="ops-alert">{error}</div>}
    {loading && !data ? <div className="ops-dashboard-loading"><LoaderCircle className="spin"/>Loading your operational overview...</div> : <><div className="ops-metrics">{metrics.map(({ id, label, value, icon: Icon, tone }) => <button key={label} onClick={() => onNavigate(id)}><span className={`metric-icon ${tone}`}><Icon /></span><div><strong>{value}</strong><span>{label}</span></div><ChevronDown size={17}/></button>)}</div>
    <div className="ops-overview-grid">
      <section className="ops-panel"><header><div><p className="ops-kicker">Priority queue</p><h2>Needs attention</h2></div><button onClick={() => onNavigate("enquiries")}>View enquiries</button></header>
        {data?.notifications.length ? <div className="ops-activity-list">{data.notifications.slice(0, 6).map((item) => <button key={item.id} onClick={() => onNavigate(sectionForNotification(item.type))}><span className={`activity-dot ${item.type}`}/><div><strong>{item.title}</strong><p>{item.message}</p></div><small>{new Date(item.created_at).toLocaleDateString()}</small></button>)}</div> : <div className="ops-empty"><Check/><strong>Everything is up to date</strong><p>New enquiries and requests will appear here.</p></div>}
      </section>
      <section className="ops-panel ops-quick"><header><div><p className="ops-kicker">Shortcuts</p><h2>Quick actions</h2></div></header><a href="/customer/preorders/operations/"><PackageCheck/><div><strong>Weekly pre-orders</strong><span>Manage shipment capacity and quotations</span></div></a><button onClick={() => onNavigate("products")}><Boxes/><div><strong>Add a product</strong><span>Publish a catalogue item</span></div></button><button onClick={() => onNavigate("customers")}><Users/><div><strong>Approve customers</strong><span>Review account requests</span></div></button><button onClick={() => onNavigate("bookings")}><CalendarDays/><div><strong>Confirm a booking</strong><span>Manage events and appointments</span></div></button><button onClick={() => onNavigate("orders")}><PackageCheck/><div><strong>Update an order</strong><span>Publish fulfilment progress</span></div></button></section>
    </div>
    </>}
  </>;
}

function Records({ section, notify }: { section: Section; notify: (message: string) => void }) {
  const [items, setItems] = useState<RecordItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [modal, setModal] = useState<RecordItem | "new" | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    setLoading(true); setError("");
    const endpoint = endpointFor[section] || "";
    const request = section === "bookings"
      ? Promise.all([
          opsRequest<{ results: RecordItem[] }>(`/events/?q=${encodeURIComponent(search)}`),
          opsRequest<{ results: RecordItem[] }>(`/consultations/?q=${encodeURIComponent(search)}`),
        ]).then(([events, consultations]) => [
          ...events.results.map((item) => ({ ...item, booking_type: "Event", record_type: "events" })),
          ...consultations.results.map((item) => ({ ...item, booking_type: "Consultation", record_type: "consultations" })),
        ])
      : opsRequest<{ results?: RecordItem[] } | RecordItem[]>(`${endpoint}?q=${encodeURIComponent(search)}`).then((data) => Array.isArray(data) ? data : data.results || []);
    request
      .then((records) => setItems(records.map((record) => normalizeRecord(section, record))))
      .catch((reason) => setError(reason.message))
      .finally(() => setLoading(false));
  }, [search, section]);
  useEffect(() => { const timer = window.setTimeout(load, search ? 250 : 0); return () => window.clearTimeout(timer); }, [load, search]);

  const title = section === "pricing" ? "Account pricing" : section.charAt(0).toUpperCase() + section.slice(1);
  return <><div className="ops-page-title"><div><p className="ops-kicker">Manage {title.toLowerCase()}</p><h1>{title}</h1><span>{items.length} record{items.length === 1 ? "" : "s"} in this view</span></div>{["products","pricing"].includes(section) && <button className="ops-primary" onClick={() => setModal("new")}>+ Add {section === "pricing" ? "price" : "product"}</button>}</div>
    <div className="ops-toolbar"><label><Search size={18}/><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder={`Search ${title.toLowerCase()}...`} /></label><div><a className="ops-secondary" href={`${operationsBase}/audit-export/?section=${section}&q=${encodeURIComponent(search)}`}>Download audit (Excel)</a><button onClick={load}>Refresh</button></div></div>
    {error && <div className="ops-alert">{error}</div>}
    <section className="ops-table-panel">{loading ? <div className="ops-table-loading"><LoaderCircle className="spin"/>Loading records...</div> : items.length === 0 ? <div className="ops-empty"><ClipboardList/><strong>No records found</strong><p>Try another search or clear the current filters.</p></div> :
      <RecordTable section={section} items={items} onSelect={setModal} />}
    </section>
    {modal && <RecordModal section={section} record={modal} onClose={() => setModal(null)} onSaved={() => { setModal(null); load(); notify("Changes saved and the team dashboard has been updated."); }} />}
  </>;
}

function RecordTable({ section, items, onSelect }: { section: Section; items: RecordItem[]; onSelect: (record: RecordItem) => void }) {
  const config: Record<Section, Array<{ label: string; key: string; kind?: "status" | "date" | "money" }>> = {
    overview: [], settings: [],
    enquiries: [{label:"Reference",key:"reference"},{label:"Customer",key:"name"},{label:"Subject",key:"subject"},{label:"Department",key:"kind"},{label:"Status",key:"status",kind:"status"},{label:"Received",key:"created_at",kind:"date"}],
    products: [{label:"Product",key:"name"},{label:"SKU",key:"sku"},{label:"Category",key:"category_name"},{label:"Price",key:"base_price",kind:"money"},{label:"Status",key:"status",kind:"status"}],
    customers: [{label:"Customer",key:"name"},{label:"Company",key:"company"},{label:"Email",key:"email"},{label:"Account",key:"account_type"},{label:"Approval",key:"approval_status",kind:"status"}],
    suppliers: [{label:"Company",key:"company_name"},{label:"Products",key:"product_categories"},{label:"Contact",key:"email"},{label:"Status",key:"status",kind:"status"}],
    bookings: [{label:"Reference",key:"reference"},{label:"Name",key:"name"},{label:"Booking",key:"booking_type"},{label:"Date",key:"scheduled_for",kind:"date"},{label:"Status",key:"status",kind:"status"}],
    orders: [{label:"Order",key:"reference"},{label:"Customer",key:"customer_name"},{label:"Total",key:"total",kind:"money"},{label:"Tracking",key:"tracking_reference"},{label:"Status",key:"status",kind:"status"}],
    pricing: [{label:"Customer",key:"customer_name"},{label:"Product",key:"product_name"},{label:"Price",key:"price",kind:"money"},{label:"Minimum qty",key:"minimum_quantity"},{label:"Status",key:"status",kind:"status"}],
  };
  return <div className="ops-table-scroll"><table className="ops-table"><thead><tr>{config[section].map((column)=><th key={column.key}>{column.label}</th>)}<th aria-label="Actions"/></tr></thead><tbody>{items.map((item, index)=><tr key={String(item.id || item.reference || index)} onClick={()=>onSelect(item)}>
    {config[section].map((column)=><td key={column.key}>{column.kind==="status" ? <StatusBadge value={String(item[column.key] || "pending")}/> : column.kind==="date" ? item[column.key] ? new Date(String(item[column.key])).toLocaleDateString("en-QA",{day:"2-digit",month:"short",year:"numeric"}) : "—" : column.kind==="money" ? `${Number(item[column.key] || 0).toLocaleString("en-QA",{minimumFractionDigits:2})} QAR` : <span title={String(item[column.key] || "")}>{String(item[column.key] || "—")}</span>}</td>)}
    <td><button aria-label="Open record">Open</button></td>
  </tr>)}</tbody></table></div>;
}

function RecordModal({ section, record, onClose, onSaved }: { section: Section; record: RecordItem | "new"; onClose: () => void; onSaved: () => void }) {
  const isNew = record === "new";
  const item = isNew ? {} : record;
  const [busy, setBusy] = useState(false); const [error, setError] = useState("");
  const [meta, setMeta] = useState<RecordItem>({});
  useEffect(() => {
    if (["products","pricing"].includes(section)) {
      Promise.all([
        opsRequest<{results:RecordItem[]}>("/categories/?page_size=100"),
        opsRequest<{results:RecordItem[]}>("/products/?page_size=100"),
        opsRequest<{results:RecordItem[]}>("/customers/?page_size=100"),
      ]).then(([categories,products,customers]) => setMeta({
        categories:categories.results,
        products:products.results,
        customers:customers.results.map((record)=>normalizeRecord("customers",record)),
      })).catch(()=>{});
    }
  }, [section]);
  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    const values: Record<string, unknown> = Object.fromEntries(new FormData(event.currentTarget));
    const imageFile = event.currentTarget.querySelector<HTMLInputElement>('input[name="image_file"]')?.files?.[0];
    delete values.image_file;
    for (const key of ["is_active", "is_wholesale", "requirements_accepted"]) {
      if (key in values) values[key] = values[key] === "true" ? true : false;
    }
    try {
      if (section === "bookings") {
        await opsMutation(`/${String(item.record_type || "events")}/${item.id}/`, "PATCH", { status: values.status });
      } else if (section === "orders") {
        const trackingNote = String(values.tracking_note || "").trim();
        const trackingLocation = String(values.tracking_location || "").trim();
        delete values.tracking_note;
        delete values.tracking_location;
        await opsMutation(`/orders/${item.id}/`, "PATCH", values);
        if (trackingNote) {
          await opsMutation(`/orders/${item.id}/tracking-events/`, "POST", {
            status: values.status,
            description: trackingNote,
            location: trackingLocation,
            occurred_at: new Date().toISOString(),
          });
        }
      } else if (section === "customers") {
        await opsMutation(`/customers/${item.id}/`, "PATCH", {
          account_type: values.account_type,
          rejection_reason: values.rejection_reason,
        });
        if (values.approval_status === "approved") {
          await opsMutation(`/customers/${item.id}/approve/`, "POST", {});
        } else if (values.approval_status === "rejected") {
          await opsMutation(`/customers/${item.id}/reject/`, "POST", { rejection_reason: values.rejection_reason });
        }
      } else {
        const saved = await opsMutation<RecordItem>(
          `${endpointFor[section]}${isNew ? "" : `${item.id}/`}`,
          isNew ? "POST" : "PATCH",
          values,
        );
        if (section === "products" && imageFile) {
          await opsUpload(`/products/${saved.id}/image/`, imageFile);
        }
      }
      onSaved();
    }
    catch(reason){setError(reason instanceof Error ? reason.message : "Could not save this record.");}
    finally{setBusy(false);}
  }
  return <Modal title={`${isNew ? "Add" : "Manage"} ${section === "pricing" ? "account price" : section.slice(0,-1)}`} onClose={onClose}><form className="ops-form" onSubmit={save}>
    {!isNew && section !== "products" && <RecordSummary section={section} item={item}/>}
    {section === "enquiries" && <><Field label="Department" name="department" defaultValue={String(item.department || item.kind || "general")} options={["general","sales","support","wholesale","events","consultancy"]}/><Field label="Workflow status" name="status" defaultValue={String(item.status || "new")} options={["new","routed","in_progress","closed"]}/><Field label="Internal notes" name="notes" defaultValue={String(item.notes || "")} textarea/></>}
    {section === "products" && <ProductFields item={item} isNew={isNew} categories={(meta.categories as RecordItem[]|undefined) || []} products={(meta.products as RecordItem[]|undefined) || []}/>}
    {section === "customers" && <><Field label="Approval status" name="approval_status" defaultValue={String(item.approval_status||"pending")} options={["pending","approved","rejected"]}/><Field label="Account type" name="account_type" defaultValue={String(item.account_type||"business")} options={["retail","business","wholesale"]}/><Field label="Review note / rejection reason" name="rejection_reason" defaultValue={String(item.rejection_reason||"")} textarea/></>}
    {section === "suppliers" && <>
      <div className="ops-form-grid">
        <Field label="Company name" name="company_name" defaultValue={String(item.company_name||"")} required/>
        <Field label="Registration number" name="registration_number" defaultValue={String(item.registration_number||"")} required/>
        <Field label="Contact job title" name="contact_job_title" defaultValue={String(item.contact_job_title||"")}/>
        <Field label="Country of supply" name="country_of_supply" defaultValue={String(item.country_of_supply||"")}/>
        <Field label="Tax / licence number" name="tax_number" defaultValue={String(item.tax_number||"")}/>
        <Field label="Years in business" name="years_in_business" defaultValue={String(item.years_in_business||0)} type="number"/>
        <Field label="Minimum order value (QAR)" name="minimum_order_value" defaultValue={String(item.minimum_order_value||0)} type="number"/>
        <Field label="Lead time (days)" name="lead_time_days" defaultValue={String(item.lead_time_days||1)} type="number"/>
        <Field label="Monthly supply capacity" name="monthly_capacity" defaultValue={String(item.monthly_capacity||"")}/>
        <Field label="Website" name="website" defaultValue={String(item.website||"")} type="url"/>
        <Field label="Supplier status" name="status" defaultValue={String(item.status||"new")} options={["new","routed","in_progress","closed"]}/>
      </div>
      <Field label="Products / categories" name="product_categories" defaultValue={String(item.product_categories||"")} textarea required/>
      <Field label="Registered address" name="address" defaultValue={String(item.address||"")} textarea required/>
      <Field label="Certifications and accreditations" name="certifications" defaultValue={String(item.certifications||"")} textarea/>
      <Field label="Quality, inspection and traceability process" name="quality_assurance" defaultValue={String(item.quality_assurance||"")} textarea/>
      <Field label="Payment terms" name="payment_terms" defaultValue={String(item.payment_terms||"")}/>
      <Toggle name="requirements_accepted" label="Supplier requirements accepted / verified" defaultChecked={Boolean(item.requirements_accepted)}/>
      <Field label="Review notes" name="notes" defaultValue={String(item.notes||"")} textarea/>
    </>}
    {section === "bookings" && <Field label="Booking status" name="status" defaultValue={String(item.status||"requested")} options={["requested","confirmed","completed","cancelled"]}/>}
    {section === "orders" && <><Field label="Order status" name="status" defaultValue={String(item.status||"pending")} options={["pending","confirmed","processing","dispatched","delivered","cancelled"]}/><Field label="Tracking reference" name="tracking_reference" defaultValue={String(item.tracking_reference||"")}/><Field label="Tracking update note (optional)" name="tracking_note" defaultValue="" placeholder="Visible progress update"/><Field label="Update location" name="tracking_location" defaultValue=""/></>}
    {section === "pricing" && <><Field label="Customer" name="user_id" defaultValue={String(item.user_id||"")} options={(meta.customers as RecordItem[]|undefined)?.map(customer=>({value:String(customer.id),label:String(customer.name)})) || []}/><Field label="Product" name="product_id" defaultValue={String(item.product_id||"")} options={(meta.products as RecordItem[]|undefined)?.map(product=>({value:String(product.id),label:String(product.name)})) || []}/><div className="ops-form-grid"><Field label="Price (QAR)" name="price" defaultValue={String(item.price||"0")} type="number" required/><Field label="Minimum quantity" name="minimum_quantity" defaultValue={String(item.minimum_quantity||"1")} type="number"/><Field label="Valid from" name="valid_from" defaultValue={String(item.valid_from||"")} type="date"/><Field label="Valid until" name="valid_until" defaultValue={String(item.valid_until||"")} type="date"/></div><Toggle name="is_active" label="Active price" defaultChecked={item.is_active !== false}/></>}
    {error && <div className="ops-alert">{error}</div>}<footer><button type="button" onClick={onClose}>Cancel</button><button className="ops-primary" disabled={busy}>{busy?"Saving...":"Save changes"}</button></footer>
  </form></Modal>;
}

function RecordSummary({ section, item }: { section: Section; item: RecordItem }) {
  const pairs = Object.entries(item).filter(([key,value])=>!["id","internal_notes","review_notes","items"].includes(key) && !Array.isArray(value) && typeof value !== "object").slice(0,8);
  return <div className="ops-record-summary">{pairs.map(([key,value])=><div key={key}><span>{key.replaceAll("_"," ")}</span><strong>{String(value || "—")}</strong></div>)}</div>;
}

function makeSlug(value: string) {
  return value
    .normalize("NFKD")
    .toLowerCase()
    .trim()
    .replace(/[^\p{Letter}\p{Number}]+/gu, "-")
    .replace(/^-+|-+$/g, "");
}

function ProductFields({ item, isNew, categories, products }: { item: RecordItem; isNew: boolean; categories: RecordItem[]; products: RecordItem[] }) {
  const initialCategory = categories.find((category) => String(category.id) === String(item.category_id));
  const [name, setName] = useState(String(item.name || ""));
  const [slug, setSlug] = useState(String(item.slug || ""));
  const [sku, setSku] = useState(String(item.sku || ""));
  const [categorySearch, setCategorySearch] = useState(String(initialCategory?.name || ""));
  const [categoryId, setCategoryId] = useState(String(item.category_id || ""));
  const [slugTouched, setSlugTouched] = useState(!isNew);
  const [skuTouched, setSkuTouched] = useState(!isNew);

  useEffect(() => {
    if (isNew && !categorySearch && item.category_id) {
      const category = categories.find((candidate) => String(candidate.id) === String(item.category_id));
      if (category) setCategorySearch(String(category.name));
    }
  }, [categories, categorySearch, isNew, item.category_id]);

  function generateSku(category: string) {
    const code = category.split(/[\s-]+/).map((part) => part.slice(0, 2)).join("").toUpperCase() || "PR";
    const sequence = String(products.length + 1).padStart(4, "0");
    return `FP-${code}-${sequence}`;
  }

  function changeName(value: string) {
    setName(value);
    if (isNew && !slugTouched) setSlug(makeSlug(value));
    if (isNew && !skuTouched) setSku(generateSku(categorySearch));
  }

  function changeCategory(value: string) {
    setCategorySearch(value);
    const match = categories.find((category) => String(category.name).toLowerCase() === value.trim().toLowerCase());
    setCategoryId(match ? String(match.id) : "");
    if (isNew && !skuTouched) setSku(generateSku(value));
  }

  return <>
    <div className="ops-form-grid">
      <label className="ops-field"><span>Product name *</span><input name="name" value={name} onChange={(event) => changeName(event.target.value)} required /></label>
      <Field label="Arabic name" name="name_ar" defaultValue={String(item.name_ar || "")}/>
      <label className="ops-field"><span>SKU <small>(auto-suggested)</small></span><input name="sku" value={sku} onChange={(event) => { setSkuTouched(true); setSku(event.target.value.toUpperCase()); }} placeholder="Generated from category"/></label>
      <label className="ops-field"><span>Slug <small>(auto-generated)</small></span><input name="slug" value={slug} onChange={(event) => { setSlugTouched(true); setSlug(event.target.value); }} placeholder="product-page-slug"/></label>
      <label className="ops-field"><span>Category suggestions *</span><input list="ops-category-suggestions" value={categorySearch} onChange={(event) => changeCategory(event.target.value)} placeholder="Start typing a category" required/><datalist id="ops-category-suggestions">{categories.map((category) => <option key={String(category.id)} value={String(category.name)}/>)}</datalist><input type="hidden" name="category_id" value={categoryId}/></label>
      <Field label="Base price (QAR) *" name="base_price" defaultValue={String(item.base_price || "0")} type="number" required/>
      <Field label="Unit" name="unit" defaultValue={String(item.unit || "each")}/>
      <Field label="Minimum quantity" name="minimum_order_quantity" defaultValue={String(item.minimum_order_quantity || "1")} type="number"/>
    </div>
    <Field label="English description" name="description" defaultValue={String(item.description || "")} textarea/>
    <Field label="Arabic description" name="description_ar" defaultValue={String(item.description_ar || "")} textarea/>
    {item.image_url && <div className="ops-product-preview"><img src={String(item.image_url)} alt={String(item.name || "Product image")} /></div>}
    <label className="ops-field"><span>{item.image_url ? "Replace product image" : "Upload product image"}</span><input name="image_file" type="file" accept="image/jpeg,image/png,image/webp" /><small>JPG, PNG or WebP, up to 8 MB.</small></label>
    <Toggle name="is_wholesale" label="Available for wholesale" defaultChecked={Boolean(item.is_wholesale)}/>
    <Toggle name="is_active" label="Active in catalogue" defaultChecked={item.is_active !== false}/>
  </>;
}

function Field({ label, name, defaultValue, type="text", options, textarea, required, placeholder }: { label:string; name:string; defaultValue:string; type?:string; options?:Array<string|{value:string;label:string}>; textarea?:boolean; required?:boolean; placeholder?:string }) {
  return <label className="ops-field"><span>{label}</span>{options ? <select name={name} defaultValue={defaultValue}>{options.map((option)=>typeof option==="string"?<option key={option} value={option}>{displayStatus(option)}</option>:<option key={option.value} value={option.value}>{option.label}</option>)}</select> : textarea ? <textarea name={name} defaultValue={defaultValue} placeholder={placeholder} rows={4}/> : <input name={name} defaultValue={defaultValue} type={type} required={required} placeholder={placeholder}/>}</label>;
}
function Toggle({ name, label, defaultChecked }: {name:string;label:string;defaultChecked:boolean}) {
  return <label className="ops-toggle"><input type="hidden" name={name} value="false"/><input type="checkbox" name={name} defaultChecked={defaultChecked} value="true"/><span/>{label}</label>;
}

function SettingsPage({ user, notify }: { user: StaffUser; notify:(message:string)=>void }) {
  const [show, setShow] = useState(false);
  const [showStaff, setShowStaff] = useState(false);
  const [staffError, setStaffError] = useState("");
  const [staffBusy, setStaffBusy] = useState(false);
  async function save(event:React.FormEvent<HTMLFormElement>){event.preventDefault();const values=Object.fromEntries(new FormData(event.currentTarget));try{await opsMutation("/password/","POST",values);notify("Password changed successfully.");setShow(false);}catch(reason){alert(reason instanceof Error?reason.message:"Could not change password.");}}
  async function createStaff(event:React.FormEvent<HTMLFormElement>){event.preventDefault();setStaffBusy(true);setStaffError("");try{await opsMutation("/staff/","POST",Object.fromEntries(new FormData(event.currentTarget)));notify("Staff account created successfully.");setShowStaff(false);}catch(reason){setStaffError(reason instanceof Error?reason.message:"Could not create the staff account.");}finally{setStaffBusy(false);}}
  return <><div className="ops-page-title"><div><p className="ops-kicker">Workspace configuration</p><h1>Settings & access</h1><span>Manage secure access details and view operational configuration.</span></div>{user.is_superuser && <button className="ops-primary" onClick={()=>setShowStaff(true)}>+ Add staff account</button>}</div><div className="ops-settings-grid"><section className="ops-panel"><header><div><p className="ops-kicker">Signed-in account</p><h2>{user.name || user.username}</h2></div><ShieldCheck color="var(--ops-blue)"/></header><div className="ops-settings-details"><span>Email<strong>{user.email || "Not configured"}</strong></span><span>Role<strong>{user.is_superuser ? "Administrator" : "Staff"}</strong></span><span>Private route<strong>{process.env.NEXT_PUBLIC_ADMIN_ROUTE || "/findpoint-ops-744111c5934cd4da99504b2b"}</strong></span></div><button className="ops-secondary" onClick={()=>setShow(true)}>Change password</button></section><section className="ops-panel"><header><div><p className="ops-kicker">Security note</p><h2>Private does not mean passwordless</h2></div></header><p>The operations route is configurable, but a staff username and password are always required. New registrations are limited to @findpointco.com emails and require administrator approval.</p><div className="ops-callout"><ShieldCheck/><span>Use named staff accounts, enable HTTPS and remove access promptly when employment or responsibilities change.</span></div></section></div>{user.is_superuser && <StaffRequests notify={notify}/>} {show&&<Modal title="Change password" onClose={()=>setShow(false)}><form className="ops-form" onSubmit={save}><Field label="Current password" name="current_password" defaultValue="" type="password" required/><Field label="New password" name="new_password" defaultValue="" type="password" required/><footer><button type="button" onClick={()=>setShow(false)}>Cancel</button><button className="ops-primary">Update password</button></footer></form></Modal>}{showStaff&&<Modal title="Create staff account" onClose={()=>setShowStaff(false)}><form className="ops-form" onSubmit={createStaff}><div className="ops-form-grid"><Field label="Username" name="username" defaultValue="" required/><Field label="Staff email" name="email" defaultValue="" type="email" required/><Field label="First name" name="first_name" defaultValue=""/><Field label="Last name" name="last_name" defaultValue=""/></div><Field label="Initial password" name="password" defaultValue="" type="password" required/><p className="ops-form-note">Share the initial password securely and ask the staff member to change it after signing in.</p>{staffError&&<div className="ops-alert">{staffError}</div>}<footer><button type="button" onClick={()=>setShowStaff(false)}>Cancel</button><button className="ops-primary" disabled={staffBusy}>{staffBusy?"Creating...":"Create account"}</button></footer></form></Modal>}</>;
}

function StaffRequests({ notify }: { notify: (message: string) => void }) {
  const [accounts, setAccounts] = useState<Array<StaffUser & { id: number; full_name?: string; is_active: boolean }>>([]);
  const [busy, setBusy] = useState<number | null>(null);
  const load = useCallback(() => {
    opsRequest<{ results: Array<StaffUser & { id: number; full_name?: string; is_active: boolean }> }>("/staff/")
      .then((response) => setAccounts(response.results.filter((account) => !account.is_active)))
      .catch((reason) => notify(reason instanceof Error ? reason.message : "Unable to load staff requests."));
  }, [notify]);
  useEffect(() => { load(); }, [load]);
  async function approve(id: number) {
    setBusy(id);
    try {
      await opsMutation(`/staff/${id}/approve/`, "POST", {});
      notify("Staff account approved.");
      load();
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "Unable to approve this account.");
    } finally { setBusy(null); }
  }
  return <section className="ops-panel ops-staff-requests"><header><div><p className="ops-kicker">Access control</p><h2>Pending staff requests</h2></div><span>{accounts.length} awaiting approval</span></header>{accounts.length === 0 ? <div className="ops-empty"><Check/><strong>No pending requests</strong><p>New @findpointco.com registrations will appear here.</p></div> : <div>{accounts.map((account) => <div className="ops-staff-request" key={account.id}><span>{(account.full_name || account.username).slice(0, 2).toUpperCase()}</span><div><strong>{account.full_name || account.username}</strong><small>{account.email}</small></div><button className="ops-primary" disabled={busy === account.id} onClick={() => approve(account.id)}>{busy === account.id ? "Approving..." : "Approve account"}</button></div>)}</div>}</section>;
}
