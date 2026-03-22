PICREEL – Smart Marketplace Platform

PICREEL is a modern, AI-ready marketplace platform where users can explore listings, interact with sellers in real-time, and make smart purchase decisions — all within a premium UI experience.

✨ Features
🛒 Cart & Order System
💬 Real-time Buyer-Seller Chat
📦 Dynamic Product Listings (Django Models)
🔔 Notifications System
💳 Stripe Payment Integration
❤️ Wishlist System
🌙 Premium Dark UI (modern design)
🧠 Tech Stack
Backend: Django
Frontend: HTML, CSS (Custom UI System)
Database: SQLite (dev)
Payments: Stripe
Media: Pexels API

Setup Instructions
git clone https://github.com/YOUR_USERNAME/picreel-marketplace.git
cd picreel-marketplace
python -m venv venv
source venv/bin/activate  # Mac/Linux
venv\Scripts\activate     # Windows

pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
🔐 Environment Variables

Create a .env file and add:

STRIPE_SECRET_KEY=your_key
STRIPE_PUBLISHABLE_KEY=your_key
PEXELS_API_KEY=your_key


Future Improvements
AI-based recommendations
Seller analytics dashboard
Advanced search & filters
Deployment (Render/VPS)
📌 Author

Rajat (PICREEL)

⭐ Note

This project is built with a focus on real product-level UI/UX and scalable architecture.
