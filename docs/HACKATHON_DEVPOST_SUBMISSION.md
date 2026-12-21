# Ujuzi.Space Hackathon Submission Draft

This is a draft for adapting to the specific event’s rules and the functionality available in the demo. Confirm every integration, demo account, and claim before publishing a submission.

## Project

- **Name:** Ujuzi.Space
- **Summary:** A digital-services marketplace connecting clients with African creators and professional talent.
- **Tags:** Creator economy, digital services, marketplace, Africa

## The problem

Finding skilled creative and digital professionals can be difficult when talent is spread across informal networks and online platforms that do not make creator offerings easy to compare. Independent creators also need practical ways to present their work and reach prospective clients.

## The solution

Ujuzi.Space brings creator profiles and digital services into one searchable marketplace. Clients can browse talent and offerings; creators can present their skills and professional identity. The platform’s wider Django application includes profiles, services, bookings, messaging, community features, and payment workflows.

## How it is built

- Django and Python provide the web application and domain services.
- Django Ninja exposes a versioned REST API at `/api/v1/`.
- Daphne and Django Channels support ASGI and real-time application features.
- PostgreSQL is supported for deployed environments; SQLite is available for development and tests.
- Redis, Celery, M-Pesa, AI services, and cloud storage are configurable integrations. Only describe an integration as live in the submitted demo after confirming its configuration and behavior.

## Demo outline

1. Introduce Ujuzi.Space and the need it addresses for clients and creators.
2. Browse the creator directory and inspect a creator profile.
3. Show how a creator’s services are presented and how a client can begin an engagement.
4. Close with the platform architecture and the next product milestone.

## Submission checklist

- Confirm the event name, track, eligibility, and submission requirements.
- Verify the demo URL and test every step in the walkthrough.
- Create dedicated demo accounts and share credentials only through the event’s private submission fields. Never use real customer accounts or production credentials.
- Replace unverified claims with behavior demonstrated in the current build.
- Add screenshots and a short demo video from the running Ujuzi.Space application.
- Do not publish this draft unchanged; tailor it to the event and the actual demo state.
