/**
 * Soteria Forge on Railway (Infrastructure as Code; railway.toml is deprecated).
 *   railway config plan    # preview against the linked environment
 *   railway config apply   # apply
 * Runbook: docs/railway-go-live-plan.md. Read the whole plan before every apply and
 * never apply one that deletes or replaces `postgres` or a volume.
 *
 * Secrets are never stored here: `preserve()` keeps the value set in Railway. Set
 * every preserved variable in the dashboard before the first apply in an environment.
 * Custom domains, DNS and the region are set by hand (plan sections 8 and 11).
 */
import {
  bucket,
  database,
  defineRailway,
  github,
  preserve,
  project,
  service,
  type ProjectResourceInput,
} from 'railway/iac';

const REPO = 'DevJ1975/SOTERIAFORGE';

export default defineRailway((ctx) => {
  const production = ctx.isEnvironment('production');
  // Production deploys from main once the release pull request merges (plan D3).
  const branch = production ? 'main' : 'feat/angular-22-upgrade';
  // Railway's "Wait for CI": a commit deploys only after its GitHub checks pass.
  const checkSuites = true;
  // Staging lives under trainovate.ai (DNS on Vercel) until soteriaforge.com's DNS
  // moves off JustHost; production stays on soteriaforge.com.
  const root = production ? 'soteriaforge.com' : 'forge.trainovate.ai';
  const apiOrigin = `https://api.${root}`;

  // US East (Virginia) for every environment: tenants are in the US (plan D5).
  const REGION = 'iad';
  const regions = { [REGION]: 1 };
  // Railway's SSL Postgres image, which bundles pgvector. Pinned to 17 to match CI,
  // compose and AWS RDS (plan D6). Never change the major on a live database: the
  // data directory does not upgrade in place.
  const db = database('postgres', 'postgres', {
    image: 'ghcr.io/railwayapp-templates/postgres-ssl:17',
    defaultMountPath: '/var/lib/postgresql/data',
    region: REGION,
  });
  const media = bucket('media', { region: REGION });

  // Shared by every service built from backend/Dockerfile.
  const backendSource = github(REPO, { rootDirectory: 'backend', branch, checkSuites });
  const backendBuild = {
    builder: 'DOCKERFILE' as const,
    dockerfilePath: 'Dockerfile',
    watchPatterns: ['backend/**'],
  };
  const runtimeDb = {
    DATABASE_URL: db.env.DATABASE_URL,
    DB_APP_USER: 'forge_app',
    DB_APP_PASSWORD: preserve(),
    DJANGO_SECRET_KEY: preserve(),
    DJANGO_DEBUG: 'false',
  };
  // The content origin and the SCORM cron run the same code against the same database,
  // so they take the API's secrets by reference instead of holding copies.
  const fromApi = {
    ...runtimeDb,
    DB_APP_PASSWORD: '${{api.DB_APP_PASSWORD}}',
    DJANGO_SECRET_KEY: '${{api.DJANGO_SECRET_KEY}}',
  };
  // References to the `media` bucket's own variables: nobody copies the keys, and they
  // follow a credential reset.
  const storage = {
    STANDARDS_S3_ENDPOINT: '${{media.ENDPOINT}}',
    STANDARDS_S3_BUCKET: '${{media.BUCKET}}',
    STANDARDS_S3_REGION: '${{media.REGION}}',
    STANDARDS_S3_ACCESS_KEY: '${{media.ACCESS_KEY_ID}}',
    STANDARDS_S3_SECRET_KEY: '${{media.SECRET_ACCESS_KEY}}',
    // Off until the content service passes its checks (plan S18).
    STANDARDS_ENABLED: preserve(),
  };

  // GoHighLevel CRM sync settings, shared by the API (which queues) and crm-worker
  // (which sends). Values live in Railway; the worker references the API's.
  const ghlKeys = [
    'GHL_ENABLED',
    'GHL_TOKEN',
    'GHL_LOCATION_ID',
    'GHL_REGISTRATION_PIPELINE_ID',
    'GHL_REGISTRATION_STAGE_ID',
    'GHL_SALES_PIPELINE_ID',
    'GHL_SALES_STAGE_ID',
  ];
  const ghl = Object.fromEntries(ghlKeys.map((key) => [key, preserve()]));
  const ghlFromApi = Object.fromEntries(ghlKeys.map((key) => [key, `\${{api.${key}}}`]));

  const api = service('api', {
    regions,
    source: backendSource,
    build: backendBuild,
    // Migrate as the database owner, then refresh the RLS-bound runtime role the
    // web process connects as (Postgres superusers skip row-level security).
    preDeploy:
      "sh -c 'DB_USE_OWNER=1 python manage.py migrate --noinput && DB_USE_OWNER=1 python manage.py ensure_app_role'",
    healthcheck: '/healthz',
    healthcheckTimeout: 60,
    deploy: { restartPolicyType: 'ON_FAILURE', restartPolicyMaxRetries: 5 },
    env: {
      ...runtimeDb,
      ...storage,
      PORT: '8000',
      DJANGO_ALLOWED_HOSTS: `api.${root}`,
      FORGE_ROOT_DOMAIN: root,
      // Set to the API's custom origin once its DNS and certificate work (plan 8.4);
      // until then the OAuth issuer follows the Railway domain.
      FORGE_PUBLIC_URL: preserve(),
      CSRF_TRUSTED_ORIGINS: apiOrigin,
      STANDARDS_CONTENT_ORIGIN: preserve(),
      STANDARDS_APP_ORIGINS: preserve(),
      SENTRY_DSN: preserve(),
      // Encrypts authenticator seeds at rest (apps/accounts/mfa.py). Set once; never rotate casually.
      FORGE_FIELD_ENCRYPTION_KEY: preserve(),
      // smtp once a provider is chosen (plan D14); until then emails go to the log.
      EMAIL_BACKEND: preserve(),
      EMAIL_HOST: preserve(),
      EMAIL_PORT: preserve(),
      EMAIL_HOST_USER: preserve(),
      EMAIL_HOST_PASSWORD: preserve(),
      EMAIL_USE_TLS: preserve(),
      DEFAULT_FROM_EMAIL: preserve(),
      // Open Badges signing key (docs/open-badges.md): `manage.py generate_badge_key`.
      BADGE_SIGNING_KEY: preserve(),
      // Separate VPS media host. Import deploy/livekit/runtime/railway.env into
      // this API service before applying; never store the key/secret in IaC.
      LIVEKIT_URL: preserve(),
      LIVEKIT_API_URL: preserve(),
      LIVEKIT_API_KEY: preserve(),
      LIVEKIT_API_SECRET: preserve(),
      // Live class video through Zoom (docs/zoom-setup.md). `livekit` or `zoom`.
      // The S2S app creates/ends meetings and gets the host's ZAK; the Meeting SDK
      // app signs join tokens. Secrets are set with `railway variable set --stdin`.
      ENGAGE_VIDEO_PROVIDER: preserve(),
      ZOOM_ACCOUNT_ID: preserve(),
      ZOOM_S2S_CLIENT_ID: preserve(),
      ZOOM_S2S_CLIENT_SECRET: preserve(),
      ZOOM_SDK_CLIENT_ID: preserve(),
      ZOOM_SDK_CLIENT_SECRET: preserve(),
      ZOOM_HOST_USER: preserve(),
      // GoHighLevel CRM sync (docs/gohighlevel.md). The token is a secret: set it with
      // `railway variable set --stdin`, never here.
      ...ghl,
      // Shared secret GHL payment workflows send to /api/integrations/ghl/payment.
      GHL_WEBHOOK_SECRET: preserve(),
      // Ask Forge through Vercel AI Gateway (docs/local-ai-tutor.md, hosted models).
      // Set COACH_ENABLED=true, COACH_PROVIDER=gateway and AI_GATEWAY_API_KEY in Railway.
      COACH_ENABLED: preserve(),
      COACH_PROVIDER: preserve(),
      AI_GATEWAY_API_KEY: preserve(),
    },
  });

  // SCORM content origin: same image, content-only settings, its own domain (plan D9).
  const content = service('content', {
    regions,
    source: backendSource,
    build: backendBuild,
    healthcheck: '/healthz',
    healthcheckTimeout: 60,
    deploy: { restartPolicyType: 'ON_FAILURE', restartPolicyMaxRetries: 5 },
    env: {
      ...fromApi,
      ...storage,
      PORT: '8000',
      DJANGO_SETTINGS_MODULE: 'forge.settings_content',
      DJANGO_ALLOWED_HOSTS: preserve(),
      STANDARDS_CONTENT_ORIGIN: preserve(),
      STANDARDS_APP_ORIGINS: preserve(),
      SENTRY_DSN: preserve(),
    },
  });

  // Imports uploaded SCORM packages. Railway cron must exit; five minutes is the floor.
  const scormWorker = service('scorm-worker', {
    regions,
    source: backendSource,
    build: backendBuild,
    startCommand: 'python manage.py process_scorm',
    deploy: { cronSchedule: '*/5 * * * *', restartPolicyType: 'NEVER' },
    env: { ...fromApi, ...storage, SENTRY_DSN: preserve() },
  });

  // Sends queued CRM events to GoHighLevel (apps/crm). Exits quickly when the sync is off.
  const crmWorker = service('crm-worker', {
    regions,
    source: backendSource,
    build: backendBuild,
    startCommand: 'python manage.py forward_crm',
    deploy: { cronSchedule: '*/5 * * * *', restartPolicyType: 'NEVER' },
    env: { ...fromApi, ...ghlFromApi, SENTRY_DSN: preserve() },
  });

  // Daily retention jobs (SOC 2 C1.2): expired tokens, sessions, coach log. Its log is
  // the evidence that disposal runs.
  const retention = service('retention', {
    regions,
    source: backendSource,
    build: backendBuild,
    startCommand: 'python manage.py purge_expired',
    deploy: { cronSchedule: '17 9 * * *', restartPolicyType: 'NEVER' },
    env: { ...fromApi, SENTRY_DSN: preserve() },
  });

  // Learner, admin and superadmin: root Dockerfile, last stage (nginx). Public values only.
  const frontendWatch = [
    'apps/**',
    'libs/**',
    'package.json',
    'package-lock.json',
    'Dockerfile',
    'docker/**',
    'scripts/**',
  ];
  const frontend = (app: string, rootDomain: string) =>
    service(app, {
      regions,
      source: github(REPO, { branch, checkSuites }),
      build: { builder: 'DOCKERFILE', dockerfilePath: 'Dockerfile', watchPatterns: frontendWatch },
      healthcheck: '/',
      deploy: { restartPolicyType: 'ON_FAILURE', restartPolicyMaxRetries: 5 },
      env: {
        PORT: '8080', // unprivileged nginx (root Dockerfile, static-runtime)
        APP: app,
        CONFIGURATION: 'production',
        FORGE_API_BASE_URL: apiOrigin,
        FORGE_ROOT_DOMAIN: rootDomain,
        // Browser errors (libs/ui sentry-sink). Public DSN, baked into the bundle.
        FORGE_SENTRY_DSN: preserve(),
        FORGE_ENVIRONMENT: production ? 'production' : 'staging',
      },
    });

  const learner = frontend('learner', root); // <tenant>.<root>
  const admin = frontend('admin', `admin.${root}`); // <tenant>.admin.<root> (plan D2)
  const superadmin = frontend('superadmin', root); // app.<root>

  const resources: ProjectResourceInput[] = [
    db,
    media,
    api,
    content,
    scormWorker,
    crmWorker,
    retention,
    learner,
    admin,
    superadmin,
  ];

  // Public storefront on the apex and www: soteriaforge.com in production,
  // forge.trainovate.ai on staging.
  resources.push(
    service('storefront', {
      regions,
      source: github(REPO, { branch, checkSuites }),
      build: {
        builder: 'DOCKERFILE',
        dockerfilePath: 'docker/storefront.Dockerfile',
        watchPatterns: frontendWatch,
      },
      healthcheck: '/healthz',
      deploy: { restartPolicyType: 'ON_FAILURE', restartPolicyMaxRetries: 5 },
      env: {
        PORT: '4000',
        FORGE_ROOT_DOMAIN: root,
        FORGE_API_BASE_URL: apiOrigin, // the "Talk to us" form posts leads here
        NG_ALLOWED_HOSTS: `${root},www.${root}`,
      },
    }),
  );

  return project('soteria-forge', { resources });
});
