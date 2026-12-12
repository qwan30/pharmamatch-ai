# ADR-0001 | Service boundaries

Go Core owns all foundation mutations and audit transactions. The browser reaches Core through the Next.js server. FastAPI runs only a health surface in this package. It has no database credentials and accepts no business writes. Keep the existing SQLite simulation on its explicitly separate path.

The browser and Next.js server use the same Keycloak issuer URL. The application containers share a network namespace with Keycloak so their loopback addresses agree. Host port bindings are limited to 127.0.0.1. The local issuer and synthetic credentials are for development only.
