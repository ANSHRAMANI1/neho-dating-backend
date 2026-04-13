# Neho Dating App API

A modern dating app backend built with FastAPI, featuring Google and Apple OAuth authentication, and MongoDB for data storage.

## Features

- 🔐 **Google OAuth Authentication** - Sign in with Google
- 🍎 **Apple OAuth Authentication** - Sign in with Apple
- ✉️ **Email/Password Registration** - Custom registration with OTP verification
- 🔑 **JWT Token Management** - Secure access and refresh tokens
- 👤 **Comprehensive Profile Management** - Complete dating profiles with preferences, lifestyle, and more
- 🗄️ **MongoDB Integration** - Scalable NoSQL database
- 📝 **API Documentation** - Auto-generated with Swagger UI
- 🚀 **Production Ready** - Proper project structure and error handling

## Project Structure

```
neho-dating-app/
├── app/
│   ├── api/
│   │   ├── v1/
│   │   │   ├── endpoints/
│   │   │   │   ├── auth.py          # Authentication endpoints
│   │   │   │   └── users.py         # User management endpoints
│   │   │   └── router.py            # API v1 router
│   │   └── dependencies.py          # FastAPI dependencies
│   ├── core/
│   │   ├── config.py                # Application configuration
│   │   ├── database.py              # MongoDB connection
│   │   └── security.py              # JWT and password utilities
│   ├── models/
│   │   └── user.py                  # User database model
│   ├── schemas/
│   │   ├── auth.py                  # Authentication schemas
│   │   └── user.py                  # User schemas
│   └── services/
│       ├── auth_service.py          # Authentication service
│       ├── google_auth_service.py   # Google OAuth service
│       └── apple_auth_service.py    # Apple OAuth service
├── main.py                          # Application entry point
├── requirements.txt                 # Python dependencies
├── .env.example                     # Environment variables template
└── README.md                        # This file
```

## Prerequisites

- Python 3.8+
- MongoDB (local or cloud instance)
- Google OAuth credentials
- Apple OAuth credentials (for Apple Sign In)

## Installation

1. **Clone the repository**
   ```bash
   cd /Users/harshitgadhiya/PycharmProjects/PythonProject2
   ```

2. **Create a virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**
   ```bash
   cp .env.example .env
   ```
   
   Edit `.env` and fill in your configuration:
   - MongoDB connection URL
   - JWT secret key
   - Google OAuth credentials
   - Apple OAuth credentials

## Configuration

### Google OAuth Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing one
3. Enable Google+ API
4. Create OAuth 2.0 credentials
5. Add authorized redirect URI: `http://localhost:8000/api/v1/auth/google/callback`
6. Copy Client ID and Client Secret to `.env`

### Apple OAuth Setup

1. Go to [Apple Developer Portal](https://developer.apple.com/)
2. Create an App ID with Sign in with Apple capability
3. Create a Services ID
4. Configure Sign in with Apple
5. Create a private key and download it
6. Save the private key as `apple_private_key.p8` in the project root
7. Copy Team ID, Key ID, and Client ID to `.env`

### MongoDB Setup

**Option 1: Local MongoDB**
```bash
# Install MongoDB locally
# macOS
brew install mongodb-community

# Start MongoDB
brew services start mongodb-community

# Use in .env
MONGODB_URL=mongodb://localhost:27017
```

**Option 2: MongoDB Atlas (Cloud)**
1. Create account at [MongoDB Atlas](https://www.mongodb.com/cloud/atlas)
2. Create a cluster
3. Get connection string
4. Use in `.env`: `MONGODB_URL=mongodb+srv://username:password@cluster.mongodb.net/`

## Running the Application

1. **Start the server**
   ```bash
   python main.py
   ```
   
   Or with uvicorn directly:
   ```bash
   uvicorn main:app --reload --host 0.0.0.0 --port 8000
   ```

2. **Access the API**
   - API: http://localhost:8000
   - Interactive docs: http://localhost:8000/docs
   - Alternative docs: http://localhost:8000/redoc

## API Endpoints

### Authentication - OAuth

- `GET /api/v1/auth/google/url` - Get Google OAuth URL
- `POST /api/v1/auth/google` - Authenticate with Google
- `GET /api/v1/auth/apple/url` - Get Apple OAuth URL
- `POST /api/v1/auth/apple` - Authenticate with Apple
- `POST /api/v1/auth/refresh` - Refresh access token

### Authentication - Email/Password

- `POST /api/v1/auth/register` - Register with email and password
- `POST /api/v1/auth/verify-otp` - Verify OTP code
- `POST /api/v1/auth/resend-otp` - Resend OTP code
- `POST /api/v1/auth/login` - Login with email and password

### Profile Management

- `POST /api/v1/profile/complete` - Complete profile after registration (requires auth)
- `PUT /api/v1/profile/update` - Update user profile (requires auth)
- `GET /api/v1/profile/me/full` - Get complete profile (requires auth)
- `GET /api/v1/profile/username/{username}` - Get profile by username (requires auth)
- `GET /api/v1/profile/check-username/{username}` - Check username availability (requires auth)

### Users

- `GET /api/v1/users/me` - Get current user profile (requires auth)
- `PUT /api/v1/users/me` - Update current user profile (requires auth)
- `GET /api/v1/users/{user_id}` - Get user public profile (requires auth)
- `DELETE /api/v1/users/me` - Delete current user account (requires auth)

## Authentication Flow

### Google OAuth Flow

1. Client requests Google auth URL: `GET /api/v1/auth/google/url`
2. Client redirects user to Google OAuth page
3. User authorizes the app
4. Google redirects back with authorization code
5. Client sends code to: `POST /api/v1/auth/google`
6. Server returns access token, refresh token, and user data

### Apple OAuth Flow

1. Client requests Apple auth URL: `GET /api/v1/auth/apple/url`
2. Client redirects user to Apple OAuth page
3. User authorizes the app
4. Apple redirects back with authorization code
5. Client sends code to: `POST /api/v1/auth/apple`
6. Server returns access token, refresh token, and user data

### Email/Password Registration Flow

1. User registers: `POST /api/v1/auth/register`
2. System sends OTP to email
3. User verifies OTP: `POST /api/v1/auth/verify-otp`
4. System returns access token and user data
5. User completes profile: `POST /api/v1/profile/complete`
6. User can now use the app

### Using Protected Endpoints

Include the access token in the Authorization header:
```
Authorization: Bearer <access_token>
```

## Example Requests

### Register with Email/Password
```bash
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "SecurePass123",
    "confirm_password": "SecurePass123",
    "full_name": "John Doe"
  }'
```

### Verify OTP
```bash
curl -X POST "http://localhost:8000/api/v1/auth/verify-otp" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "otp_code": "1234"
  }'
```

### Complete Profile
```bash
curl -X POST "http://localhost:8000/api/v1/profile/complete" \
  -H "Authorization: Bearer <your-access-token>" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "John Doe",
    "username": "johndoe123",
    "gender": "male",
    "dob": "1995-06-15",
    "preferred_meeting_gender": "female",
    "relationship_goal": ["long-term relationship"],
    "interests": ["hiking", "reading", "travel"],
    "lifestyle": {
      "drinking": "Socially",
      "smoking": "Never",
      "workout": "Regularly"
    }
  }'
```

### Authenticate with Google
```bash
curl -X POST "http://localhost:8000/api/v1/auth/google" \
  -H "Content-Type: application/json" \
  -d '{"code": "your-google-auth-code"}'
```

### Get Current User Profile
```bash
curl -X GET "http://localhost:8000/api/v1/users/me" \
  -H "Authorization: Bearer <your-access-token>"
```

### Update User Profile
```bash
curl -X PUT "http://localhost:8000/api/v1/profile/update" \
  -H "Authorization: Bearer <your-access-token>" \
  -H "Content-Type: application/json" \
  -d '{
    "interests": ["hiking", "reading", "travel", "photography"],
    "lifestyle": {
      "drinking": "Socially",
      "workout": "3-4 times a week"
    }
  }'
```

## Database Schema

### Users Collection

```javascript
{
  "_id": ObjectId,
  "email": String,
  "name": String,
  "username": String,
  "profile_picture": String,
  "gender": String,
  "dob": String,  // YYYY-MM-DD
  "place_of_birth": String,
  "birth_time": String,  // HH:MM AM/PM
  "height": String,
  "bio": String,
  "reason_for_joining": String,

  // Preferences
  "preferred_meeting_gender": String,
  "preferred_distance_km": Number,
  "distance_anywhere": Boolean,
  "relationship_goal": [String],

  // Interests and Values
  "interests": [String],
  "values_in_person": [String],

  // Lifestyle
  "lifestyle": {
    "drinking": String,
    "smoking": String,
    "workout": String,
    "star_sign": String
  },

  // Family
  "family": {
    "have_kids": String,
    "want_kids": String
  },

  // Photos
  "photos_url": [String],

  // Conversation
  "preferred_opening": String,

  // Authentication
  "auth_provider": String,  // "google", "apple", "email"
  "provider_id": String,
  "hashed_password": String,

  // Status
  "is_active": Boolean,
  "is_verified": Boolean,
  "is_premium": Boolean,
  "profile_completed": Boolean,

  // Timestamps
  "created_at": Date,
  "updated_at": Date,
  "last_login": Date
}
```

### OTPs Collection

```javascript
{
  "_id": ObjectId,
  "email": String,
  "otp_code": String,
  "purpose": String,  // "registration", "password_reset"
  "is_verified": Boolean,
  "attempts": Number,
  "max_attempts": Number,
  "created_at": Date,
  "expires_at": Date
}
```

## Security

- Passwords are hashed using bcrypt
- JWT tokens for authentication
- Access tokens expire in 7 days
- Refresh tokens expire in 7 days
- CORS configured for specified origins
- OAuth tokens are validated server-side

## Development

### Adding New Endpoints

1. Create endpoint in `app/api/v1/endpoints/`
2. Add router to `app/api/v1/router.py`
3. Create schemas in `app/schemas/`
4. Add business logic in `app/services/`

### Database Indexes

For production, create indexes:
```javascript
db.users.createIndex({ "email": 1 }, { unique: true })
db.users.createIndex({ "username": 1 }, { unique: true, sparse: true })
db.users.createIndex({ "auth_provider": 1, "provider_id": 1 })
db.users.createIndex({ "created_at": -1 })
db.otps.createIndex({ "email": 1, "purpose": 1 })
db.otps.createIndex({ "expires_at": 1 }, { expireAfterSeconds: 0 })
```

## Troubleshooting

**MongoDB Connection Error**
- Ensure MongoDB is running
- Check connection string in `.env`
- Verify network access (for MongoDB Atlas)

**OAuth Authentication Failed**
- Verify OAuth credentials in `.env`
- Check redirect URIs match configuration
- Ensure OAuth APIs are enabled

**Token Validation Failed**
- Check SECRET_KEY in `.env`
- Verify token hasn't expired
- Ensure correct Authorization header format

## Documentation

For detailed information about the Profile API, see [PROFILE_API_DOCUMENTATION.md](PROFILE_API_DOCUMENTATION.md)

## Next Steps

- [x] Add email/password authentication with OTP
- [x] Complete user profile management
- [ ] Implement photo upload to cloud storage (S3/Cloudinary)
- [ ] Implement matching algorithm
- [ ] Add messaging functionality
- [ ] Add user preferences and filters
- [ ] Implement swipe functionality
- [ ] Add push notifications
- [ ] Create admin panel
- [ ] Add password reset functionality
- [ ] Implement email service (SendGrid/AWS SES)

## License

MIT License

## Support

For issues and questions, please create an issue in the repository.

