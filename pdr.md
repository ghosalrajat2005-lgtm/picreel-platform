# Product Requirement Document (PRD)

## Product Name
DealForge (can change later)

## Target Users
College students who want to buy/sell:
- Notes
- Assignments
- Coding projects

## Problem Statement
- No structured platform for student deals
- No negotiation system in marketplaces
- Deals happen on WhatsApp → messy and unsafe
- No trust tracking

## Core Features (V1)
- Listings (post items for sale)
- Chat system (buyer ↔ seller)
- Offer system (price negotiation)
- Deal finalization
- Basic trust score

## User Flow
Browse listings →
Click "Start Deal" →
Chat opens →
Buyer sends offer →
Seller accepts/counters →
Deal finalized →
Trust score updated

## Tech Stack
- Django (backend + frontend)
- SQLite (initial)
- Bootstrap (UI)

## Security (Basic)
- Authentication (Django auth)
- CSRF protection
- Input validation

## Future Scope (NOT NOW)
- AI dispute system
- Payment gateway
- Ratings & reviews
- Redis for chat scaling