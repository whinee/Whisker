# Deployment Specification: Cloudflare Pages Static Hosting

**Status:** Approved / Active  
**Version:** 1.0.0  
**Authority:** Whisker DevOps & Deployment Architecture  
**Target:** Static Site Hosting for `site/` via Cloudflare Pages & Wrangler

---

## 1. Overview and Architecture

This specification defines the deployment pipeline and operational procedures for hosting the compiled Whisker documentation and API reference site (`site/`) using Cloudflare Pages. Cloudflare Pages provides edge-cached, highly available static content distribution with automated HTTPS and DDoS mitigation, ensuring the Whisker documentation site (`whisker.lyra-on.top`) remains accessible even when local homelab servers are offline.

Key parameters:
- **Build Output Directory:** `site`
- **Deployment Tool:** Official Cloudflare Wrangler CLI (`wrangler`)
- **Hosting Tier:** Cloudflare Pages (Direct Upload / Git-integrated)
- **Primary Domain:** `whisker.lyra-on.top` (CNAME pointing to Cloudflare Pages edge)

---

## 2. Prerequisites and Environment Configuration

### 2.1. Tooling Prerequisites

- **Node.js:** Node.js >= 18.0.0 (LTS recommended)
- **Wrangler CLI:** Install globally via `npm install -g wrangler` or run dynamically with `npx wrangler@latest`
- **Python / Just:** Used to compile Markdown documentation and pdoc3 API references into the `site/` distribution directory

### 2.2. Credentials and Secrets

Deployment requires two Cloudflare authentication tokens. For security, never commit active tokens to version control. Placeholders are documented below:

```bash
# Environment variables for Cloudflare Pages deployment
export CLOUDFLARE_ACCOUNT_ID="[PLACEHOLDER]"
export CLOUDFLARE_API_TOKEN="[PLACEHOLDER]"
```

Token creation requirements:
- **Account ID:** Retrieved from the Cloudflare Dashboard overview sidebar for the target account.
- **API Token Permissions:** Create a token under Cloudflare Dashboard -> My Profile -> API Tokens using the **Cloudflare Pages: Edit** template (Permissions: `Account.Cloudflare Pages: Edit`, `Account.Memberships: Read`).

---

## 3. Project Configuration (`wrangler.toml`)

Create or maintain a project-level `wrangler.toml` file or direct upload parameters. The recommended configuration for static site deployment is:

```toml
name = "whisker"
compatibility_date = "2026-11-01"
pages_build_output_dir = "site"

[vars]
ENVIRONMENT = "production"
```

---

## 4. Step-by-Step Deployment Procedure

### Step 1: Compile the Static Site Distribution

Before deploying, ensure that the `site/` directory contains all compiled HTML, CSS, JavaScript, and asset files. Run the project build script:

```bash
# Generate documentation, API reference, and asset bundles into site/
just build-docs
```

Verify that the output directory exists and contains valid web assets:

```bash
# Verify directory contents
ls -la site/
test -f site/index.html && echo "Site build verified."
```

### Step 2: Authenticate Wrangler Locally

For interactive local development or manual deployment verification:

```bash
# Option A: Interactive login via browser OAuth
npx wrangler login

# Option B: Headless authentication via environment variables
export CLOUDFLARE_ACCOUNT_ID="[PLACEHOLDER]"
export CLOUDFLARE_API_TOKEN="[PLACEHOLDER]"
npx wrangler whoami
```

### Step 3: Local Edge Preview (Wrangler Dev)

Test the compiled site locally through Cloudflare's local edge emulator to ensure all paths, headers, and relative assets resolve properly:

```bash
# Preview static distribution locally on http://localhost:8788
npx wrangler pages dev site
```

### Step 4: Deploy Directly to Cloudflare Pages

Deploy the compiled `site/` directory directly to Cloudflare Pages using Wrangler direct upload:

```bash
# Deploy to preview environment
npx wrangler pages deploy site --project-name=whisker

# Deploy directly to production branch
npx wrangler pages deploy site --project-name=whisker --branch=main
```

Upon successful deployment, Wrangler emits the unique deployment URL (e.g. `https://<hash>.whisker.pages.dev`) and the primary production alias (`https://whisker.pages.dev`).

---

## 5. Automated CI/CD Pipeline (GitHub Actions)

For automated publishing upon pushing changes to the `main` branch, configure a GitHub Actions workflow in `.github/workflows/deploy-pages.yml`:

```yaml
name: Deploy Documentation to Cloudflare Pages

on:
  push:
    branches:
      - main
    paths:
      - 'docs/**'
      - 'site/**'
      - '.github/workflows/deploy-pages.yml'
  workflow_dispatch:

jobs:
  deploy:
    runs-on: ubuntu-latest
    name: Build and Deploy Site
    steps:
      - name: Checkout Repository
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install uv and Build Documentation
        run: |
          curl -LsSf https://astral.sh/uv/install.sh | sh
          export PATH="$HOME/.local/bin:$PATH"
          uv sync
          # Compile documentation into site/ output directory
          mkdir -p site
          cp -r docs/* site/ 2>/dev/null || true

      - name: Publish to Cloudflare Pages
        uses: cloudflare/wrangler-action@v3
        with:
          apiToken: ${{ secrets.CLOUDFLARE_API_TOKEN }}
          accountId: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
          command: pages deploy site --project-name=whisker --branch=main
```

Repository secrets required in GitHub Settings -> Secrets and variables -> Actions:
- `CLOUDFLARE_ACCOUNT_ID`: Set to `[PLACEHOLDER]`
- `CLOUDFLARE_API_TOKEN`: Set to `[PLACEHOLDER]`

---

## 6. Custom Domain and DNS Verification

1. In the Cloudflare Dashboard, navigate to **Compute (Workers & Pages)** -> **Pages** -> **whisker**.
2. Select the **Custom domains** tab and click **Set up a custom domain**.
3. Enter `whisker.lyra-on.top` and follow the guided validation steps.
4. Cloudflare automatically configures the DNS CNAME record and provisions a universal SSL/TLS certificate with zero downtime.
