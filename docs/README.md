# Ujuzi.Space Documentation

This documentation covers the Ujuzi.Space creator and digital-services marketplace. The repository also contains older product, audit, and deployment reports; use the current code and environment examples as the source of truth when an older document conflicts with them.

## Start here

- [Developer onboarding runbook](guides/DEVELOPER_ONBOARDING.md): local setup, app map, and development workflow.
- [Feature catalog](FEATURE_CATALOG.md): documented product capabilities.
- [Domain model](DOMAIN_MODEL.md): domain entities and relationships.
- [API architecture](API_ARCHITECTURE.md) and [API reference](API_REFERENCE.md): REST API overview and endpoints.
- [Configuration reference](CONFIGURATION_REFERENCE.md): application settings and environment variables.

## Architecture and development

- [Current application architecture](ARCHITECTURE.md): active app ownership, dependency rules, and known boundary work.
- [Database schema](DATABASE_SCHEMA.md)
- [Architecture decision records](ADR.md)
- [Code style guide](CODE_STYLE_GUIDE.md)
- [Refactoring guide](guides/REFACTORING_GUIDE.md)
- [CI/CD](CI_CD.md)
- [Testing strategy](TESTING_STRATEGY.md) and [test coverage](TEST_COVERAGE.md)

## Operations

- [Deployment guide](DEPLOYMENT_GUIDE.md)
- [VPS deployment](VPS_DEPLOYMENT.md)
- [Cloud Run setup](deployment/CLOUD_RUN_SETUP.md)
- [Environment configuration](ENVIRONMENT_CONFIGURATION.md)
- [Monitoring](MONITORING.md)
- [Disaster recovery](DISASTER_RECOVERY.md)
- [Security operations](SECURITY_OPERATIONS.md)

## Product and platform references

- [User roles](USER_ROLES.md)
- [Document management](DOCUMENT_MANAGEMENT.md)
- [Payment system](PAYMENT_SYSTEM.md)
- [Product transition](PRODUCT_TRANSITION.md): record of the legal-to-creative migration, including infrastructure renames.
- [Performance tuning](PERFORMANCE_TUNING.md)
- [Error codes](ERROR_CODES.md)

## Historical material

`archive/`, `release/`, and parts of `security/` contain dated plans, audit findings, and deployment records. Some were written when the product was a legal-services marketplace under the WakiliPlus/WakiliHub names. They are retained for history and are not necessarily descriptions of the current Ujuzi.Space product or deployment.

## Documentation changes

When changing product behavior, update the relevant guide and API docs alongside the code. Prefer specific, verifiable behavior over claims that have not been checked against the implementation. Do not add real credentials, private user data, or unverified support contacts.
