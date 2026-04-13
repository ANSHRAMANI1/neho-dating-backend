# 🔥 Firebase Authentication - Backend Setup Guide

Complete guide to configure Firebase Authentication on your FastAPI backend for Google Sign-In and Apple Sign-In.

---

## 📋 Table of Contents

1. [Overview](#overview)
2. [Prerequisites](#prerequisites)
3. [Firebase Project Setup](#firebase-project-setup)
4. [Enable Authentication Providers](#enable-authentication-providers)
5. [Download Firebase Admin SDK Credentials](#download-firebase-admin-sdk-credentials)
6. [Backend Configuration](#backend-configuration)
7. [Testing](#testing)
8. [Troubleshooting](#troubleshooting)

---

## 🎯 Overview

Your FastAPI backend uses **Firebase Authentication** to verify user sign-ins from Google and Apple. This guide will help you:

- Create a Firebase project
- Enable Google and Apple Sign-In
- Download Firebase Admin SDK credentials
- Configure your backend to verify Firebase ID tokens

### How It Works

```
┌─────────────┐
│   Flutter   │  1. User signs in with Google/Apple
│     App     │     using Firebase SDK
└──────┬──────┘
       │ 2. Firebase returns ID token
       ▼
┌─────────────┐
│   FastAPI   │  3. Backend verifies ID token
│   Backend   │     with Firebase Admin SDK
└──────┬──────┘
       │ 4. Creates/updates user in MongoDB
       ▼
┌─────────────┐
│   MongoDB   │  5. Returns JWT tokens for API access
└─────────────┘
```

---

## ✅ Prerequisites

Before you begin, make sure you have:

- [ ] A Google account (for Firebase Console)
- [ ] An Apple Developer account (for Apple Sign-In)
- [ ] Access to your FastAPI backend code
- [ ] MongoDB database running
- [ ] Python 3.8+ installed

---

## 🔥 Firebase Project Setup

### Step 1: Create Firebase Project

1. Go to [Firebase Console](https://console.firebase.google.com/)
2. Click **"Add project"** (or select existing project)
3. Enter project name: **`neho-dating`** (or your app name)
4. **Disable** Google Analytics (optional, can enable later)
5. Click **"Create project"**
6. Wait for project creation (takes ~30 seconds)
7. Click **"Continue"** when ready

### Step 2: Register Your Apps (Optional)

You can register your Flutter apps now or later:

#### For iOS App:
1. Click the **iOS** icon in Firebase Console
2. Enter **iOS bundle ID**: `com.nehodating.app` (use your actual bundle ID)
3. Download `GoogleService-Info.plist`
4. Add to your Flutter iOS project

#### For Android App:
1. Click the **Android** icon in Firebase Console
2. Enter **Android package name**: `com.nehodating.app` (use your actual package)
3. Download `google-services.json`
4. Add to your Flutter Android project

#### For Web App:
1. Click the **Web** icon (`</>`)
2. Enter **App nickname**: `Neho Dating Web`
3. Copy the Firebase configuration
4. Use in your Flutter web project

---

## 🔐 Enable Authentication Providers

### Enable Google Sign-In

1. In Firebase Console, go to **Authentication** → **Sign-in method**
2. Click on **Google** provider
3. Toggle **Enable**
4. Select **Project support email** from dropdown
5. Click **Save**

✅ **That's it!** Firebase automatically configures Google Sign-In.

### Enable Apple Sign-In

#### Part 1: Configure Apple Developer Account

1. Go to [Apple Developer Portal](https://developer.apple.com/account/)
2. Sign in with your Apple Developer account

#### Part 2: Create App ID

1. Go to **Certificates, Identifiers & Profiles**
2. Click **Identifiers** → **+** (Add button)
3. Select **App IDs** → Click **Continue**
4. Select **App** → Click **Continue**
5. Fill in details:
   - **Description**: `Neho Dating App`
   - **Bundle ID**: `com.nehodating.app` (must match your iOS app)
6. Under **Capabilities**, check **Sign In with Apple**
7. Click **Continue** → **Register**

#### Part 3: Create Service ID (for Web/Android)

1. Go to **Identifiers** → **+** (Add button)
2. Select **Services IDs** → Click **Continue**
3. Fill in details:
   - **Description**: `Neho Dating Service`
   - **Identifier**: `com.nehodating.service` (different from App ID)
4. Check **Sign In with Apple**
5. Click **Configure** next to Sign In with Apple
6. Select your **Primary App ID** (created in Part 2)
7. Add **Website URLs**:
   - **Domains**: `nehodating.com` (your domain, without https://)
   - **Return URLs**: Copy from Firebase Console (see below)

**To get the Return URL:**
- Go to Firebase Console → **Authentication** → **Sign-in method** → **Apple**
- Copy the **Callback URL** (e.g., `https://neho-dating.firebaseapp.com/__/auth/handler`)

8. Click **Save** → **Continue** → **Register**

#### Part 4: Create Private Key

1. Go to **Keys** → **+** (Add button)
2. Enter **Key Name**: `Neho Dating Apple Sign In Key`
3. Check **Sign In with Apple**
4. Click **Configure** next to Sign In with Apple
5. Select your **Primary App ID**
6. Click **Save** → **Continue** → **Register**
7. **Download** the `.p8` key file ⚠️ **You can only download once!**
8. Note the **Key ID** (e.g., `ABC123XYZ`)

#### Part 5: Configure Apple Sign-In in Firebase

1. In Firebase Console → **Authentication** → **Sign-in method**
2. Click **Apple**
3. Toggle **Enable**
4. Fill in the form:
   - **Services ID**: `com.nehodating.service` (from Part 3)
   - **Apple Team ID**: Found in Apple Developer Portal (top right, next to your name)
   - **Key ID**: From Part 4 (e.g., `ABC123XYZ`)
   - **Private Key**: Open the `.p8` file in a text editor and paste the content
5. Click **Save**

✅ **Apple Sign-In is now configured!**

---

## 📥 Download Firebase Admin SDK Credentials

### Step 1: Generate Service Account Key

1. In Firebase Console, click the **⚙️ gear icon** (Settings) → **Project settings**
2. Go to **Service accounts** tab
3. Click **Generate new private key**
4. Click **Generate key** in the confirmation dialog
5. A JSON file will be downloaded (e.g., `neho-dating-firebase-adminsdk-xxxxx-xxxxxxxxxx.json`)

### Step 2: Place Credentials in Project

1. Rename the file to something memorable (e.g., `neho-dating-firebase-adminsdk.json`)
2. Move it to your **FastAPI project root directory**:

```
PythonProject2/
├── app/
├── neho-dating-firebase-adminsdk.json  ← Place here
├── main.py
├── requirements.txt
└── .env
```

### Step 3: Secure the Credentials

⚠️ **IMPORTANT: Never commit this file to Git!**

Add to your `.gitignore`:

```bash
# Add this line to .gitignore
*-firebase-adminsdk-*.json
neho-dating-firebase-adminsdk.json
```

Or run this command:

```bash
echo "*-firebase-adminsdk-*.json" >> .gitignore
```

---

## 🖥️ Backend Configuration

### Step 1: Verify Dependencies

Your `requirements.txt` should include:

```txt
firebase-admin==6.3.0
```

If not installed, run:

```bash
pip install firebase-admin==6.3.0
```

### Step 2: Verify Firebase Initialization

The Firebase Admin SDK is automatically initialized in `main.py` on startup.

Check `app/core/firebase.py` to see the initialization code:

```python
import firebase_admin
from firebase_admin import credentials
import glob
import logging

logger = logging.getLogger(__name__)

def initialize_firebase():
    """Initialize Firebase Admin SDK"""
    try:
        # Check if already initialized
        if firebase_admin._apps:
            logger.info("✅ Firebase Admin SDK already initialized")
            return True

        # Find Firebase credentials file
        cred_files = glob.glob("*-firebase-adminsdk-*.json")
        
        if not cred_files:
            logger.error("❌ Firebase credentials file not found")
            return False

        cred = credentials.Certificate(cred_files[0])
        firebase_admin.initialize_app(cred)
        
        logger.info("✅ Firebase Admin SDK initialized successfully")
        return True
        
    except Exception as e:
        logger.error(f"❌ Firebase initialization failed: {e}")
        return False
```

### Step 3: Environment Variables

No additional environment variables are needed for Firebase Authentication!

Your `.env` file should have:

```env
# MongoDB
MONGODB_URL=mongodb://localhost:27017
MONGODB_DB_NAME=neho_dating

# JWT
SECRET_KEY=your-secret-key-here
ALGORITHM=HS256

# AWS S3 (for file uploads)
AWS_ACCESS_KEY_ID=your-aws-key
AWS_SECRET_ACCESS_KEY=your-aws-secret
S3_BUCKET_NAME=your-bucket-name

# Other settings...
```

**Note:** OAuth credentials (GOOGLE_CLIENT_ID, APPLE_CLIENT_ID, etc.) are **NOT** needed anymore!

---

## 🧪 Testing

### Step 1: Start the Backend

```bash
uvicorn main:app --reload
```

### Step 2: Check Logs

Look for this message in the logs:

```
✅ Firebase Admin SDK initialized successfully
```

If you see this error:

```
❌ Firebase credentials file not found
```

Make sure the Firebase JSON file is in the project root directory.

### Step 3: Check API Documentation

Open: http://localhost:8000/docs

You should see the `/api/v1/auth/firebase` endpoint.

### Step 4: Test with Postman (Optional)

You can test the endpoint with a Firebase ID token:

```http
POST http://localhost:8000/api/v1/auth/firebase
Content-Type: application/json

{
  "id_token": "eyJhbGciOiJSUzI1NiIsImtpZCI6IjFlOWdkazcifQ...",
  "device_info": {
    "device_id": "test-device-123",
    "device_type": "ios",
    "device_name": "iPhone 14 Pro"
  }
}
```

**Expected Response:**

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user": {
    "_id": "507f1f77bcf86cd799439011",
    "email": "user@example.com",
    "full_name": "John Doe",
    "auth_provider": "google",
    "is_verified": true
  }
}
```

---

## 🐛 Troubleshooting

### Issue 1: "Firebase credentials file not found"

**Solution:**
- Check that the JSON file is in the project root
- Verify the filename matches the pattern `*-firebase-adminsdk-*.json`
- Check file permissions

```bash
ls -la *-firebase-adminsdk-*.json
```

### Issue 2: "Firebase token verification failed"

**Causes:**
- Invalid Firebase ID token
- Expired token (tokens expire after 1 hour)
- Wrong Firebase project

**Solution:**
- Make sure you're using a Firebase ID token (not Google/Apple OAuth token)
- Get a fresh token from your Flutter app
- Verify the token is from the same Firebase project

### Issue 3: Backend not starting

**Solution:**
- Check Python version: `python --version` (should be 3.8+)
- Install dependencies: `pip install -r requirements.txt`
- Check MongoDB is running: `mongosh` or `mongo`

### Issue 4: "Permission denied" on credentials file

**Solution:**

```bash
chmod 600 neho-dating-firebase-adminsdk.json
```

---

## ✅ Checklist

- [ ] Firebase project created
- [ ] Google Sign-In enabled in Firebase Console
- [ ] Apple Sign-In configured (App ID, Service ID, Key)
- [ ] Apple Sign-In enabled in Firebase Console
- [ ] Firebase Admin SDK credentials downloaded
- [ ] Credentials file placed in project root
- [ ] Credentials file added to `.gitignore`
- [ ] Dependencies installed (`firebase-admin`)
- [ ] Backend starts without errors
- [ ] Firebase initialization successful (check logs)
- [ ] `/api/v1/auth/firebase` endpoint visible in API docs

---

## 📚 Next Steps

Now that your backend is configured, proceed to:

**[FLUTTER_INTEGRATION.md](./FLUTTER_INTEGRATION.md)** - Flutter app integration guide

---

## 🆘 Need Help?

**Common Questions:**

**Q: Do I need OAuth credentials anymore?**  
A: No! Firebase handles all OAuth flows. You only need the Firebase Admin SDK credentials.

**Q: Where is user data stored?**  
A: User data is stored in your MongoDB database, not in Firebase. Firebase is only used for authentication.

**Q: Can I use email/password authentication?**  
A: Yes! Enable it in Firebase Console → Authentication → Sign-in method → Email/Password.

**Q: How do I add more authentication providers?**  
A: Enable them in Firebase Console (Phone, Facebook, Twitter, etc.) and they'll work automatically.

---

**🎉 Backend setup complete!** Your FastAPI backend is now ready to authenticate users with Firebase.

