# 🏰 RajYatra AI v3.0

### Discover Hidden Rajasthan with AI, Verified Guides & Smart Travel Planning

🌐 Live Demo: https://praveennama.pythonanywhere.com

---
#  # 🔐 Environment Variables Setup

Create a `.env` file in the root project directory (`rj3/`) and add the following variables:

```env
# RajYatra AI v3.0 — Environment Variables

SECRET_KEY=change-this-to-random-string-32chars

# Google OAuth (console.cloud.google.com)
GOOGLE_CLIENT_ID=YOUR_GOOGLE_CLIENT_ID
GOOGLE_CLIENT_SECRET=YOUR_GOOGLE_CLIENT_SECRET

# Gemini AI (makersuite.google.com/app/apikey)
GEMINI_API_KEY=YOUR_GEMINI_API_KEY

# Razorpay (dashboard.razorpay.com)
RAZORPAY_KEY_ID=rzp_test_xxxxxxxxxxxx
RAZORPAY_KEY_SECRET=your_razorpay_secret



# 🌟 Overview

RajYatra AI is an AI-powered tourism platform designed to transform how travelers explore Rajasthan. The platform combines Artificial Intelligence, verified local guides, hidden heritage discovery, community-driven recommendations, and personalized travel planning into a single ecosystem.

### 🎯 Mission

To make Rajasthan tourism smarter, safer, and more accessible while promoting hidden cultural treasures and supporting local communities.

### 👥 Target Users

* Domestic Tourists
* International Travelers
* Solo Travelers
* Travel Enthusiasts
* Local Tour Guides
* Tourism Organizations

---

# 🏆 Unique Selling Points (USP)

✅ AI-Powered Travel Assistant

✅ Hidden Heritage Discovery

✅ Verified Local Guide Marketplace

✅ Community-Driven Tourism

✅ Personalized Travel Recommendations

✅ Smart Travel Planning

✅ All-in-One Tourism Ecosystem

---

# ✨ Core Highlights

* AI Travel Assistant
* Hidden Gem Discovery
* Verified Guide Network
* Guide Booking System
* Community Contributions
* Review & Rating System
* Live Location Tracking
* Admin Dashboard
* Super Admin Dashboard
* Google OAuth Login
* Razorpay Integration

---

# 🛠 Technology Stack

### Frontend

* HTML5
* CSS3
* JavaScript

### Backend

* Python
* Flask

### Database

* SQLite

### AI

* Google Gemini AI

### Authentication

* Google OAuth

### Payment Gateway

* Razorpay

### Hosting

* PythonAnywhere

---

# 🚀 Key Features Snapshot

* AI-Powered Recommendations
* Hidden Heritage Exploration
* Guide Subscription System
* Guide Verification System
* Smart Reviews & Ratings
* Real-Time Location Monitoring
* User Management System
* Revenue Analytics
* Role-Based Access Control

---

# 📈 Future Roadmap

### Phase 1

* Mobile Optimization
* Better AI Recommendations

### Phase 2

* Android App
* Multi-Language Support

### Phase 3

* AI Itinerary Generator
* Smart Route Optimization

### Phase 4

* Hotel Booking
* Transport Booking
* Voice-Based AI Guide
* AR Heritage Experience

---

# 📊 Project Impact

### For Tourists

* Better travel planning
* Personalized recommendations
* Trusted information

### For Local Guides

* More visibility
* More bookings
* Better earning opportunities

### For Rajasthan Tourism

* Hidden destination promotion
* Cultural awareness
* Sustainable tourism growth

---

# 🏰 RajYatra AI v3.0 — Complete Setup Guide

```

# 🏰 RajYatra AI v3.0 — Complete Setup Guide



## ⚡ Quick Start (3 Commands)

```bash

pip install -r requirements.txt

python app.py

# Open: http://127.0.0.1:5000

```



## 🔑 Default Login Accounts

| Role | Email | Password |

|------|-------|----------|

| Super Admin | admin@rajyatra.in | Admin@123456 |

| Admin | mod@rajyatra.in | Mod@123456 |



**Change passwords immediately in production!**



## 📁 Project Structure

```

rj3/

├── app.py                  ← Complete Flask backend (all routes & APIs)

├── requirements.txt

├── .env.example

├── uploads/                ← User uploaded images

├── static/

│   ├── css/style.css       ← Complete stylesheet (light Rajasthani theme)

│   └── js/main.js          ← Complete JavaScript (all interactions)

└── templates/

    ├── base.html            ← Navbar + Footer

    ├── onboarding.html      ← Full-screen slideshow (5 slides)

    ├── auth.html            ← Login/Register/OTP/Forgot Password

    ├── index.html           ← Landing page

    ├── explore.html         ← Places + reviews + Near Me

    ├── guides.html          ← Guide marketplace + booking + reviews

    ├── ai_assistant.html    ← AI chat interface

    ├── pricing.html         ← 3-tier plans + Razorpay

    ├── upload.html          ← Hidden gem upload

    ├── profile.html         ← User dashboard

    ├── become_guide.html    ← Guide application form

    ├── guide_portal.html    ← Guide dashboard (bookings, verification)

    ├── admin.html           ← Admin panel (light theme, top nav)

    └── super_admin.html     ← Super admin panel

```



## 🆕 New Features in v3.0



### Guide Flow

- Any user can apply to become a guide (Become Guide page)

- Admin reviews and approves applications

- Approved → guide profile created + user role → guide

- Guide pays subscription plan

- Guide sends Verification Request from portal

- Admin reviews payment → grants ✅ Verified Badge



### Guide Portal (NEW)

- Guide sees ALL their pending/accepted/rejected bookings

- Guide can ACCEPT or REJECT booking requests themselves

- On Accept → tourist receives guide's phone + email automatically

- Guide can send verification request after paying



### Reviews (FIXED)

- Stars + comment on places (hidden gems)

- Stars + comment on guides

- Visible on cards and detail modals

- Admin can delete inappropriate reviews



### Live Locations (FIXED)

- Location tracked silently on every page visit

- Admin sees tourists' last known locations

- Super Admin sees ALL users including admins

- Shows last_seen timestamp



### Admin (Completely Redesigned)

- Light theme, top navigation (no dark sidebar)

- Full-size image viewer with lightbox (click to enlarge)

- Map verification link for every place

- Commission rate control per guide

- Feature/unfeature places and guides

- Guide Applications tab

- Verification Requests tab



### Super Admin (Expanded)

- Create admin accounts directly

- Delete user accounts permanently  

- System-wide announcements

- Per-admin permission control

- Full revenue analytics

- See ALL user locations



## 🔧 API Keys Setup



### Gemini AI (AI Chat)

```

https://makersuite.google.com/app/apikey

→ Create API Key → set GEMINI_API_KEY in .env

```

Note: AI works WITHOUT Gemini key using smart fallback responses!



### Google OAuth (Google Login)

```

https://console.cloud.google.com

→ Create Project → Enable Google+ API

→ Credentials → OAuth 2.0 Client IDs

→ Redirect URI: http://localhost:5000/auth/google/callback

→ Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET

```



### Razorpay (Payments)

```

https://dashboard.razorpay.com

→ Get Test API Keys → set in .env

```



## 📡 Key API Endpoints

| Method | Endpoint | Description |

|--------|----------|-------------|

| POST | /api/auth/register | Register with OTP |

| POST | /api/auth/login | Email login |

| GET | /auth/google | Google OAuth |

| POST | /api/auth/forgot-password | Send reset OTP |

| GET | /api/places | All places (with filters) |

| POST | /api/places/upload | Upload hidden gem |

| GET/POST | /api/places/:id/reviews | Place reviews |

| GET | /api/guides | All guides |

| POST | /api/guides/book | Book a guide |

| GET/POST | /api/guides/:id/reviews | Guide reviews |

| POST | /api/guide-application | Apply to become guide |

| GET | /api/guide-portal/bookings | Guide's bookings |

| POST | /api/guide-portal/bookings/:id/respond | Accept/Reject booking |

| POST | /api/guide-portal/verification-request | Request verification |

| GET | /api/admin/places | Admin: places list |

| POST | /api/admin/places/:id/action | Approve/reject/feature |

| GET | /api/admin/applications | Guide applications |

| POST | /api/admin/applications/:id/action | Approve/reject application |

| GET | /api/admin/verify-requests | Verification requests |

| POST | /api/admin/verify-requests/:id/action | Grant/deny badge |

| GET | /api/admin/users | All tourists |

| POST | /api/admin/users/:id/block | Block/unblock user |

| GET | /api/admin/users/live-locations | Tourist locations |

| GET | /api/super-admin/all-users | All users (all roles) |

| POST | /api/super-admin/users/:id/role | Change role |

| DELETE | /api/super-admin/users/:id/delete | Delete user |

| POST | /api/super-admin/create-admin | Create admin |

| GET | /api/super-admin/analytics | Revenue analytics |



## 🎨 Color Theme

| Variable | Value | Use |

|---------|-------|-----|

| --orange | #E65A28 | Primary brand |

| --gold | #D4AF37 | Accents, verified badge |

| --sand | #C2B280 | Backgrounds |

| --cream | #F5F0E8 | Section backgrounds |



## 🚀 Production Checklist

- [ ] Change SECRET_KEY to random 32+ char string

- [ ] Change admin/mod passwords

- [ ] Set real Gemini API key

- [ ] Configure Google OAuth with production redirect URI

- [ ] Switch Razorpay to live keys

- [ ] Remove dev_otp from API responses

- [ ] Set up HTTPS (required for Google OAuth + location API)

- [ ] Configure real email SMTP for OTP

- [ ] Set up AWS S3 or similar for uploads

---

# 🤝 Contributing

Contributions, feature requests, and suggestions are welcome.

---

# 👨‍💻 Developer

## Praveen Nama

📧 Email:
[praveennama7665@gmail.com](mailto:praveennama7665@gmail.com)

💼 LinkedIn:
https://www.linkedin.com/in/praveen-nama-baa4a63a6/

🌐 Live Website:
https://praveennama.pythonanywhere.com

---

### RajYatra AI v3.0

Smart Tourism • AI Innovation • Rajasthan Heritage
