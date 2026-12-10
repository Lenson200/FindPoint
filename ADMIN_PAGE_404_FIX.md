# Operations Portal Route - Deployment Note

The private operations workspace is configured at:

```text
https://www.findpointco.com/findpoint-ops-744111c5934cd4da99504b2b
```

The route is compiled into the frontend image through:

```bash
--build-arg NEXT_PUBLIC_ADMIN_ROUTE=/findpoint-ops-744111c5934cd4da99504b2b
```

It rewrites to the custom operations interface at `/operations`. The middleware
prevents `/operations` from being used as a direct public URL, and the interface
requires an authorised Django staff account. It does not redirect to Django
Admin.

## Required deployment values

```bash
NEXT_PUBLIC_API_URL=https://www.findpointco.com/api/v1
NEXT_PUBLIC_SITE_URL=https://www.findpointco.com
NEXT_PUBLIC_ADMIN_ROUTE=/findpoint-ops-744111c5934cd4da99504b2b
```

Rebuild, push and redeploy the frontend after changing any `NEXT_PUBLIC_*`
value. Runtime-only Cloud Run environment changes do not update embedded
Next.js values.
