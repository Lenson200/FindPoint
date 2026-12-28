from django.urls import path

from apps.accounts import views as account_views
from apps.bookings import views as booking_views
from apps.catalogue import views as catalogue_views
from apps.enquiries import views as enquiry_views
from apps.orders import views as order_views
from . import ops

app_name = "api"

urlpatterns = [
    path("accounts/register/", account_views.register, name="register"),
    path("accounts/login/", account_views.session_login, name="login"),
    path("accounts/logout/", account_views.session_logout, name="logout"),
    path("accounts/me/", account_views.profile, name="profile"),
    path("categories/", catalogue_views.categories, name="categories"),
    path("products/", catalogue_views.products, name="products"),
    path("products/<slug:slug>/", catalogue_views.product_detail, name="product-detail"),
    path("prices/mine/", catalogue_views.my_prices, name="my-prices"),
    path("enquiries/", enquiry_views.web_enquiry, name="web-enquiry"),
    path("contact/", enquiry_views.contact, name="contact"),
    path("quotations/", enquiry_views.quotation, name="quotation"),
    path("suppliers/", enquiry_views.supplier, name="supplier"),
    path("enquiry-routes/", enquiry_views.routes, name="enquiry-routes"),
    path("events/", booking_views.event_booking, name="event-booking"),
    path("consultations/", booking_views.consultation, name="consultation"),
    path("orders/", order_views.orders, name="orders"),
    path("orders/<str:reference>/track/", order_views.track_order, name="order-track"),
    path("ops/auth/login/", ops.staff_login, name="ops-staff-login"),
    path("ops/auth/logout/", ops.staff_logout, name="ops-staff-logout"),
    path("ops/auth/me/", ops.staff_me, name="ops-staff-me"),
    path("ops/register/", ops.staff_register, name="ops-staff-register"),
    path("ops/staff/", ops.staff_accounts, name="ops-staff-accounts"),
    path(
        "ops/staff/<int:pk>/approve/",
        ops.approve_staff_account,
        name="ops-staff-approve",
    ),
    path("ops/login/", ops.staff_login),
    path("ops/logout/", ops.staff_logout),
    path("ops/me/", ops.staff_me),
    path("ops/password/", ops.staff_change_password, name="ops-staff-password"),
    path(
        "ops/password-reset/",
        ops.staff_password_reset_request,
        name="ops-staff-password-reset",
    ),
    path(
        "ops/password-reset/confirm/",
        ops.staff_password_reset_confirm,
        name="ops-staff-password-reset-confirm",
    ),
    path("ops/dashboard/", ops.dashboard, name="ops-dashboard"),
    path("ops/notifications/", ops.notifications, name="ops-notifications"),
    path("ops/enquiries/", ops.enquiry_list, name="ops-enquiries"),
    path("ops/enquiries/<int:pk>/", ops.enquiry_detail, name="ops-enquiry-detail"),
    path("ops/quotations/", ops.quotation_list, name="ops-quotations"),
    path("ops/quotations/<int:pk>/", ops.quotation_detail, name="ops-quotation-detail"),
    path("ops/supplier-registrations/", ops.supplier_list, name="ops-suppliers"),
    path("ops/suppliers/", ops.supplier_list),
    path(
        "ops/supplier-registrations/<int:pk>/",
        ops.supplier_detail,
        name="ops-supplier-detail",
    ),
    path("ops/customers/", ops.customer_list, name="ops-customers"),
    path("ops/customers/<int:pk>/", ops.customer_detail, name="ops-customer-detail"),
    path("ops/customer-profiles/", ops.customer_list, name="ops-customer-profiles"),
    path(
        "ops/customer-profiles/<int:pk>/",
        ops.customer_detail,
        name="ops-customer-profile-detail",
    ),
    path(
        "ops/customers/<int:pk>/approve/",
        ops.approve_customer,
        name="ops-customer-approve",
    ),
    path(
        "ops/customers/<int:pk>/reject/",
        ops.reject_customer,
        name="ops-customer-reject",
    ),
    path("ops/customer-profiles/<int:pk>/approve/", ops.approve_customer),
    path("ops/customer-profiles/<int:pk>/reject/", ops.reject_customer),
    path("ops/categories/", ops.category_list, name="ops-categories"),
    path("ops/categories/<int:pk>/", ops.category_detail, name="ops-category-detail"),
    path("ops/products/", ops.product_list, name="ops-products"),
    path("ops/products/<int:pk>/", ops.product_detail, name="ops-product-detail"),
    path(
        "ops/products/<int:pk>/image/",
        ops.product_image_upload,
        name="ops-product-image",
    ),
    path("ops/audit-export/", ops.audit_export, name="ops-audit-export"),
    path("ops/events/", ops.event_list, name="ops-events"),
    path("ops/event-bookings/", ops.event_list),
    path("ops/events/<int:pk>/", ops.event_detail, name="ops-event-detail"),
    path("ops/consultations/", ops.consultation_list, name="ops-consultations"),
    path("ops/consultation-appointments/", ops.consultation_list),
    path(
        "ops/consultations/<int:pk>/",
        ops.consultation_detail,
        name="ops-consultation-detail",
    ),
    path("ops/orders/", ops.order_list, name="ops-orders"),
    path("ops/orders/<int:pk>/", ops.order_detail, name="ops-order-detail"),
    path(
        "ops/orders/<int:order_id>/tracking-events/",
        ops.tracking_event_list,
        name="ops-order-tracking-events",
    ),
    path(
        "ops/tracking-events/<int:pk>/",
        ops.tracking_event_detail,
        name="ops-tracking-event-detail",
    ),
    path("ops/customer-prices/", ops.customer_price_list, name="ops-customer-prices"),
    path(
        "ops/customer-prices/<int:pk>/",
        ops.customer_price_detail,
        name="ops-customer-price-detail",
    ),
]

