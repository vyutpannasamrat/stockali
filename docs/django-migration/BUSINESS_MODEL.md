# STOCKALI — Business Model Canvas

## Revenue Streams
1. **Retailer SaaS Subscriptions (Primary):** Monthly recurring revenue for inventory intelligence, FEFO expiry alerts, `F2` demand forecasting, and markdown recommendations.
2. **Supplier Subscriptions (Post `SUP-01` Launch):** Portal access for regional distributors to receive automated retailer restock orders and track delivery SLAs.
3. **Marketplace Convenience / Storefront Highlighting (Optional):** Sponsored local storefront highlights (`store_highlights.is_sponsored`, clearly labeled) — zero forced courier delivery fees since pickup is pay-at-store.
4. **Enterprise / FMCG Intelligence (Stage 3):** Aggregated, anonymized neighborhood stockout & unmet-demand (OOS-search + notify-me) insights.

## Cost Structure
- Cloud VPS + Managed/Container PostgreSQL + MinIO + Redis + Kafka/Spark (`docker-compose.django.prod.yml`)
- Support & store onboarding operations
- SMS/SMTP notification gateway (when live OTP replaces demo `123456`).
