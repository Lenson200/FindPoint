# Find Point — Product & Feature Ledger

> A living record of every shipped capability, planned platform module and deployment consideration for the Find Point digital business platform.

**Status key:** `● shipped` · `◐ configured / integration pending` · `○ roadmap`

## 1. Corporate experience

| Status | Capability | Functional detail |
|---|---|---|
| ● | Responsive bilingual website | English and Arabic, client-side language persistence, complete RTL layout support |
| ● | Brand-led visual identity | Navy, blue and gold system derived from the supplied Find Point logo |
| ● | Company profile | Purpose, approach, operating context and Qatar positioning |
| ● | Five service lines | Trading, sourcing, coffee and tea, produce and dates, events and consultancy |
| ● | Individual service pages | Dedicated SEO pages with scoped calls to action |
| ● | Mobile navigation | Collapsible navigation and touch-friendly enquiry actions |
| ● | Professional photography | Responsive remote photography with automatic AVIF/WebP optimization |

## 2. Lead generation & enquiries

| Status | Capability | Functional detail |
|---|---|---|
| ● | Multi-purpose enquiry form | General, quotation, supplier, event, consultancy and Knowcents intake |
| ● | Department routing | Enquiry type determines the operational destination in Django |
| ● | WhatsApp connection | Persistent floating action and contact-form-adjacent route |
| ● | Quotation journey | Bulk pricing calls to action throughout service and catalogue experiences |
| ● | Event booking enquiry | Dedicated route and classified intake |
| ● | Consultation request | Classified advisory intake |
| ● | Supplier registration | Dedicated registration intent routed to sourcing/procurement |
| ● | Contact details and map | Clickable telephone/email and embedded Doha, Qatar map |

## 3. Digital commerce platform

| Status | Capability | Functional detail |
|---|---|---|
| ● | Wholesale catalogue | Coffee, tea, produce and dates in filterable product cards |
| ● | Product image catalogue | Local product photography, image attribution and commercial pack specifications for the initial ten-produce range |
| ● | Customer account entry | Branded sign-in UI connected to an authentication API |
| ● | Order tracking entry | Reference-based status lookup interface |
| ● | Business portals | Customer, supplier and tracking pathways |
| ● | Core commerce data model | Categories, products, customer accounts, pricing and orders |
| ◐ | Product publishing workflow | Add and update content through the Django admin; richer CMS workflows planned |
| ● | Operational enquiry management | Modern staff workspace for search, department assignment, notes and workflow status |
| ● | Admin notifications | Live operational alerts for new enquiries, customer requests, suppliers and fulfilment |
| ● | Customer account approvals | Approve, reject and classify customer accounts from the operations dashboard |
| ● | Product and price management | Staff product publishing and customer-specific pricing workflows |
| ● | Supplier and booking management | Review suppliers and move event/consultation requests through clear statuses |
| ● | Order operations | Change fulfilment status, update tracking references and publish progress notes |
| ● | Staff authentication | Session-based staff login, private route configuration and password changes |
| ● | Weekly B2B produce pre-orders | Guest mobile ordering before weekly origin shipments, account-linked history, full-box and exact-weight policies |
| ● | Customer quotation form link | Business portal opens the working customer pre-order form for product and quantity selection |
| ● | Shipment capacity control | Planned, reserved and unallocated weekly product quantities with editable selling and purchase prices |
| ● | Automated quotation workflow | Branded PDF quotations, 24/48-hour expiry, shipment deadlines, signed/PO/LPO/digital acceptance and audit trail |
| ● | Credit and receivables control | Default QAR 1,000 credit profiles, Net 7/Net 15 approval, outstanding checks, invoices and payment receipts |
| ● | Shipment operations | Order confirmations, supplier consolidation, shipment tracking, delivery notes and commercial reporting |
| ◐ | Detailed audit reporting | Core updated timestamps and status changes available; downloadable audit reports can follow |
| ◐ | Customer-specific pricing | Data and UI foundation included; production policies require customer verification |
| ○ | Online order checkout | Full commercial checkout and fulfilment workflow |
| ○ | Payment gateway | Qatari payment gateway after compliance and legal sign-off |
| ○ | ERP / inventory integration | Connector after source ERP and master-data mapping are selected |

### How to access the pre-sell application

- **Customer URL:**
  [https://www.findpointco.com/customer/preorders/](https://www.findpointco.com/customer/preorders/).
  Guest customers can browse open weekly shipments, see product images and
  request quotations.
- **Staff URL:**
  [https://www.findpointco.com/customer/preorders/operations/](https://www.findpointco.com/customer/preorders/operations/).
  Sign in with an authenticated staff or superuser account. The private
  frontend operations workspace also includes a **Weekly pre-orders** link.
- The **Start customer quotation** card on
  [https://www.findpointco.com/portals](https://www.findpointco.com/portals)
  already points to this path.
- The load balancer routes `/customer/preorders` and its subpaths to the
  backend. Legacy `/preorders` links permanently redirect to the customer URL.

### Initial image-backed produce catalogue

The first static catalogue set contains Purple Passion Fruit, Tree-Ripened
Mangoes, Bird's Eye / Habanero Chilies, French Beans / Sugar Snaps, Matoke,
Fresh Mushrooms, Arrowroots (Nduma), Hass Avocados, Sweet Potatoes and Fresh
Herbs. Operations staff can replace each pre-order product's static image path
when an official product photograph is ready.

## 4. Search, analytics & trust

| Status | Capability | Functional detail |
|---|---|---|
| ● | Qatar-focused metadata | Titles, descriptions, Open Graph data and Qatar market keywords |
| ● | Structured business data | Organization schema with Qatar service area |
| ● | Sitemap and robots | Generated Next.js sitemap and crawler directives |
| ● | Privacy and terms | Bilingual policy surfaces |
| ◐ | Google Analytics | Environment-driven GA4 integration, awaiting measurement ID |
| ◐ | Google Search Console | DNS/HTML ownership verification required after domain publication |
| ◐ | Production contact data | Replace sample telephone, WhatsApp, map pin and legal addresses |
| ○ | Campaign landing pages | UTM-aware campaigns and conversion attribution |

## 5. Platform architecture

| Layer | Current implementation | Scale path |
|---|---|---|
| Frontend | Next.js App Router, React, TypeScript | Cloud Run container or Cloud Storage/CDN strategy |
| Backend | Django JSON API and administration | Cloud Run with MySQL Cloud SQL |
| Development data | SQLite | `DATABASE_URL`-ready MySQL configuration |
| Images | Next Image optimization, AVIF/WebP | Google Cloud CDN |
| Language | Client locale with persistent RTL | Optional server content negotiation / i18n routes |
| Secrets | Environment variables | GCP Secret Manager |
| Operations | Local runbooks and tests | Cloud Build, Cloud Run, uptime checks and backups |

## 6. Release checklist

### Before first public release

- [ ] Confirm official business details, service descriptions, products and prices
- [ ] Set real email, phone, WhatsApp, office pin and Google Maps business listing
- [ ] Configure production domain, TLS and `NEXT_PUBLIC_SITE_URL`
- [x] Change `NEXT_PUBLIC_ADMIN_ROUTE` to the final private workspace route
- [ ] Create the private pre-order upload bucket and grant `findpoint-runner` storage access
- [ ] Update the external load balancer with `/preorders` and `/preorders/*`
- [ ] Configure initial weekly shipment products, source prices, box specifications and capacities
- [ ] Create named staff accounts and verify least-privilege access
- [ ] Configure GA4 and verify Google Search Console
- [ ] Run accessibility pass on Arabic RTL and keyboard navigation
- [ ] Complete mobile browser tests at 320, 375, 768 and 1024 px
- [ ] Configure rate limiting, WAF / bot protection and outbound email delivery
- [ ] Provision MySQL, migrations, backups and secret rotation
- [ ] Legal review of privacy, terms, lead retention and commercial policies
- [ ] End-to-end submission, admin assignment, order reference and login tests
- [ ] Test every operational queue, approval action, notification and status transition

### Future releases

- [ ] Customer self-service ordering and saved baskets
- [ ] Payment and invoicing
- [ ] Inventory, ERP and supplier synchronization
- [ ] Booking calendars and availability
- [ ] Arabic transactional emails and notifications
- [ ] Knowcents product landing page and app handoff

## 7. Pending features

This consolidates the original project request and the open items in this
ledger. Deployment and verification items remain unchecked until confirmed in
the live environment; they are not necessarily missing from the code.

### Product and integrations

- [ ] Complete online wholesale checkout and customer self-service ordering,
  including saved baskets. Weekly produce quotation-based pre-orders already exist.
- [ ] Complete and verify customer-specific pricing policies for production.
- [ ] Extend the supplier portal beyond the existing registration form and
  staff review workflow; define supplier self-service requirements.
- [ ] Add booking calendars and availability to the existing enquiry and
  staff booking workflows.
- [ ] Add campaign landing pages, UTM tracking and conversion attribution.
- [ ] Configure Google Analytics and verify Google Search Console ownership.
- [ ] Add a payment gateway after compliance and legal approval. Pre-order
  invoices and manually recorded payments already exist.
- [ ] Integrate ERP, inventory and supplier synchronization after selecting
  the systems and mapping master data.
- [ ] Add the Knowcents product landing page and app handoff.
- [ ] Add Arabic transactional emails and notifications.
- [ ] Add downloadable detailed audit reports and richer product CMS workflows.
- [ ] Decide whether to support PostgreSQL, as initially proposed; the current
  documented production database path is MySQL, with SQLite for development.

### Release and operational verification

- [ ] Confirm business details, service descriptions, products and prices;
  verify the official email, phone, WhatsApp, office pin and Maps listing.
- [ ] Verify the production domain, TLS and `NEXT_PUBLIC_SITE_URL`.
- [ ] Create the private pre-order upload bucket and grant the runtime service
  account access; verify load-balancer routing for pre-orders.
- [ ] Configure weekly shipment products, source prices, box specifications
  and capacities.
- [ ] Create named staff accounts and verify least-privilege access.
- [ ] Verify MySQL provisioning, migrations, backups and secret rotation.
- [ ] Configure and verify rate limiting, WAF / bot protection and outbound email.
- [ ] Complete legal review of privacy, terms, lead retention and commercial policies.
- [ ] Test Arabic RTL, accessibility and keyboard navigation; test mobile and
  browser compatibility at 320, 375, 768 and 1024 px.
- [ ] Complete security and page-speed testing before release.
- [ ] Test end-to-end submissions, admin assignment, order references and login,
  plus every operational queue, approval, notification and status transition.

