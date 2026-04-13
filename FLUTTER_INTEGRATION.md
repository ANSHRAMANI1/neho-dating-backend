# 📱 Firebase Authentication - Flutter Integration Guide

Complete guide to integrate Firebase Authentication (Google Sign-In & Apple Sign-In) in your Flutter app with the FastAPI backend.

---

## 📋 Table of Contents

1. [Overview](#overview)
2. [Prerequisites](#prerequisites)
3. [Firebase Project Setup](#firebase-project-setup)
4. [Flutter Project Setup](#flutter-project-setup)
5. [Google Sign-In Implementation](#google-sign-in-implementation)
6. [Apple Sign-In Implementation](#apple-sign-in-implementation)
7. [Backend Integration](#backend-integration)
8. [Complete Example](#complete-example)
9. [Testing](#testing)
10. [Troubleshooting](#troubleshooting)

---

## 🎯 Overview

This guide shows you how to:

- Add Firebase to your Flutter app
- Implement Google Sign-In
- Implement Apple Sign-In
- Send Firebase ID tokens to your FastAPI backend
- Handle authentication responses

### Authentication Flow

```
┌──────────────┐
│    User      │  1. Taps "Sign in with Google/Apple"
└──────┬───────┘
       │
       ▼
┌──────────────┐
│   Firebase   │  2. Firebase SDK handles OAuth
│     Auth     │  3. Returns Firebase ID token
└──────┬───────┘
       │
       ▼
┌──────────────┐
│   Flutter    │  4. Sends ID token to backend
│     App      │
└──────┬───────┘
       │
       ▼
┌──────────────┐
│   FastAPI    │  5. Verifies token, creates user
│   Backend    │  6. Returns JWT tokens
└──────┬───────┘
       │
       ▼
┌──────────────┐
│   Flutter    │  7. Saves tokens, navigates to home
│     App      │
└──────────────┘
```

---

## ✅ Prerequisites

Before you begin, make sure you have:

- [ ] Flutter SDK installed (3.0.0 or higher)
- [ ] Firebase project created (see [FIREBASE_BACKEND_SETUP.md](./FIREBASE_BACKEND_SETUP.md))
- [ ] Google Sign-In enabled in Firebase Console
- [ ] Apple Sign-In enabled in Firebase Console (for iOS)
- [ ] Xcode installed (for iOS development)
- [ ] Android Studio installed (for Android development)

---

## 🔥 Firebase Project Setup

### Step 1: Add Flutter App to Firebase

1. Go to [Firebase Console](https://console.firebase.google.com/)
2. Select your project (e.g., `neho-dating`)

### Step 2: Register iOS App

1. Click the **iOS** icon
2. Enter **iOS bundle ID**: `com.nehodating.app` (use your actual bundle ID)
   - Find it in Xcode: Open `ios/Runner.xcworkspace` → Select Runner → General → Bundle Identifier
3. Enter **App nickname**: `Neho Dating iOS`
4. Click **Register app**
5. Download `GoogleService-Info.plist`
6. Add to your Flutter project:
   - Open `ios/Runner.xcworkspace` in Xcode
   - Drag `GoogleService-Info.plist` into the `Runner` folder
   - Make sure "Copy items if needed" is checked
   - Click **Finish**

### Step 3: Register Android App

1. Click the **Android** icon
2. Enter **Android package name**: `com.nehodating.app` (use your actual package)
   - Find it in `android/app/build.gradle` → `applicationId`
3. Enter **App nickname**: `Neho Dating Android`
4. Click **Register app**
5. Download `google-services.json`
6. Add to your Flutter project:
   - Place `google-services.json` in `android/app/` directory

### Step 4: Get Firebase Configuration (for Web - Optional)

1. Click the **Web** icon (`</>`)
2. Enter **App nickname**: `Neho Dating Web`
3. Click **Register app**
4. Copy the Firebase configuration object (you'll need this later)

---

## 📦 Flutter Project Setup

### Step 1: Add Dependencies

Add these packages to your `pubspec.yaml`:

```yaml
dependencies:
  flutter:
    sdk: flutter
  
  # Firebase Core (required)
  firebase_core: ^2.24.2
  
  # Firebase Authentication
  firebase_auth: ^4.15.3
  
  # Google Sign-In
  google_sign_in: ^6.1.6
  
  # Apple Sign-In (iOS only)
  sign_in_with_apple: ^5.0.0
  
  # HTTP client for backend API
  http: ^1.1.2
  dio: ^5.4.0  # Alternative to http (recommended)
  
  # Secure storage for tokens
  flutter_secure_storage: ^9.0.0
  
  # State management (choose one)
  provider: ^6.1.1  # or riverpod, bloc, etc.
```

Run:

```bash
flutter pub get
```

### Step 2: Configure iOS (for Apple Sign-In)

#### Update Info.plist

Open `ios/Runner/Info.plist` and add:

```xml
<key>CFBundleURLTypes</key>
<array>
    <dict>
        <key>CFBundleTypeRole</key>
        <string>Editor</string>
        <key>CFBundleURLSchemes</key>
        <array>
            <!-- Replace with your REVERSED_CLIENT_ID from GoogleService-Info.plist -->
            <string>com.googleusercontent.apps.YOUR-CLIENT-ID</string>
        </array>
    </dict>
</array>
```

**To find REVERSED_CLIENT_ID:**
- Open `GoogleService-Info.plist`
- Look for `REVERSED_CLIENT_ID` key
- Copy the value (e.g., `com.googleusercontent.apps.123456789-abcdefg`)

#### Enable Sign in with Apple Capability

1. Open `ios/Runner.xcworkspace` in Xcode
2. Select **Runner** in the project navigator
3. Go to **Signing & Capabilities** tab
4. Click **+ Capability**
5. Add **Sign in with Apple**

### Step 3: Configure Android

#### Update build.gradle (Project level)

Open `android/build.gradle` and add:

```gradle
buildscript {
    dependencies {
        // Add this line
        classpath 'com.google.gms:google-services:4.4.0'
    }
}
```

#### Update build.gradle (App level)

Open `android/app/build.gradle` and add at the bottom:

```gradle
apply plugin: 'com.google.gms.google-services'
```

Also, make sure `minSdkVersion` is at least 21:

```gradle
android {
    defaultConfig {
        minSdkVersion 21  // Change from 16 to 21
    }
}
```

### Step 4: Initialize Firebase in Flutter

Create `lib/services/firebase_service.dart`:

```dart
import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/foundation.dart';

class FirebaseService {
  static Future<void> initialize() async {
    if (kIsWeb) {
      // Web configuration
      await Firebase.initializeApp(
        options: const FirebaseOptions(
          apiKey: "YOUR_API_KEY",
          authDomain: "neho-dating.firebaseapp.com",
          projectId: "neho-dating",
          storageBucket: "neho-dating.appspot.com",
          messagingSenderId: "YOUR_SENDER_ID",
          appId: "YOUR_APP_ID",
        ),
      );
    } else {
      // Mobile (iOS/Android) - uses GoogleService-Info.plist / google-services.json
      await Firebase.initializeApp();
    }
  }
}
```

Update `lib/main.dart`:

```dart
import 'package:flutter/material.dart';
import 'package:firebase_core/firebase_core.dart';
import 'services/firebase_service.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  
  // Initialize Firebase
  await FirebaseService.initialize();
  
  runApp(const MyApp());
}

class MyApp extends StatelessWidget {
  const MyApp({Key? key}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Neho Dating',
      home: const LoginScreen(),
    );
  }
}
```

---

## 🔐 Google Sign-In Implementation

### Step 1: Create Authentication Service

Create `lib/services/auth_service.dart`:

```dart
import 'package:firebase_auth/firebase_auth.dart';
import 'package:google_sign_in/google_sign_in.dart';
import 'package:flutter/foundation.dart';

class AuthService {
  final FirebaseAuth _auth = FirebaseAuth.instance;
  final GoogleSignIn _googleSignIn = GoogleSignIn();

  // Get current user
  User? get currentUser => _auth.currentUser;

  // Sign in with Google
  Future<UserCredential?> signInWithGoogle() async {
    try {
      // Trigger the Google Sign-In flow
      final GoogleSignInAccount? googleUser = await _googleSignIn.signIn();
      
      if (googleUser == null) {
        // User canceled the sign-in
        return null;
      }

      // Obtain the auth details from the request
      final GoogleSignInAuthentication googleAuth = await googleUser.authentication;

      // Create a new credential
      final credential = GoogleAuthProvider.credential(
        accessToken: googleAuth.accessToken,
        idToken: googleAuth.idToken,
      );

      // Sign in to Firebase with the Google credential
      final UserCredential userCredential = await _auth.signInWithCredential(credential);
      
      return userCredential;
    } catch (e) {
      debugPrint('Error signing in with Google: $e');
      return null;
    }
  }

  // Get Firebase ID token
  Future<String?> getFirebaseIdToken() async {
    try {
      final user = _auth.currentUser;
      if (user == null) return null;
      
      // Get ID token (force refresh to get latest)
      final idToken = await user.getIdToken(true);
      return idToken;
    } catch (e) {
      debugPrint('Error getting Firebase ID token: $e');
      return null;
    }
  }

  // Sign out
  Future<void> signOut() async {
    await _googleSignIn.signOut();
    await _auth.signOut();
  }
}
```

### Step 2: Create Login Screen with Google Sign-In

Create `lib/screens/login_screen.dart`:

```dart
import 'package:flutter/material.dart';
import '../services/auth_service.dart';
import '../services/backend_service.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({Key? key}) : super(key: key);

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final AuthService _authService = AuthService();
  final BackendService _backendService = BackendService();
  bool _isLoading = false;

  Future<void> _handleGoogleSignIn() async {
    setState(() => _isLoading = true);

    try {
      // Step 1: Sign in with Google via Firebase
      final userCredential = await _authService.signInWithGoogle();
      
      if (userCredential == null) {
        // User canceled
        setState(() => _isLoading = false);
        return;
      }

      // Step 2: Get Firebase ID token
      final idToken = await _authService.getFirebaseIdToken();
      
      if (idToken == null) {
        throw Exception('Failed to get Firebase ID token');
      }

      // Step 3: Send ID token to backend
      final response = await _backendService.authenticateWithFirebase(idToken);
      
      if (response != null) {
        // Success! Navigate to home screen
        if (mounted) {
          Navigator.pushReplacementNamed(context, '/home');
        }
      } else {
        throw Exception('Backend authentication failed');
      }
    } catch (e) {
      // Show error
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Sign in failed: $e')),
        );
      }
    } finally {
      if (mounted) {
        setState(() => _isLoading = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(24.0),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              // App Logo
              const Icon(Icons.favorite, size: 100, color: Colors.red),
              const SizedBox(height: 24),
              
              // App Name
              const Text(
                'Neho Dating',
                style: TextStyle(fontSize: 32, fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 48),
              
              // Google Sign-In Button
              ElevatedButton.icon(
                onPressed: _isLoading ? null : _handleGoogleSignIn,
                icon: _isLoading
                    ? const SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : Image.asset('assets/google_logo.png', height: 24),
                label: const Text('Sign in with Google'),
                style: ElevatedButton.styleFrom(
                  padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
                  minimumSize: const Size(double.infinity, 50),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
```

---

## 🍎 Apple Sign-In Implementation

### Step 1: Add Apple Sign-In to AuthService

Update `lib/services/auth_service.dart`:

```dart
import 'package:sign_in_with_apple/sign_in_with_apple.dart';
import 'dart:convert';
import 'dart:math';
import 'package:crypto/crypto.dart';

class AuthService {
  // ... (previous code)

  // Generate nonce for Apple Sign-In
  String _generateNonce([int length = 32]) {
    const charset = '0123456789ABCDEFGHIJKLMNOPQRSTUVXYZabcdefghijklmnopqrstuvwxyz-._';
    final random = Random.secure();
    return List.generate(length, (_) => charset[random.nextInt(charset.length)]).join();
  }

  // Generate SHA256 hash
  String _sha256ofString(String input) {
    final bytes = utf8.encode(input);
    final digest = sha256.convert(bytes);
    return digest.toString();
  }

  // Sign in with Apple
  Future<UserCredential?> signInWithApple() async {
    try {
      // Generate nonce
      final rawNonce = _generateNonce();
      final nonce = _sha256ofString(rawNonce);

      // Request Apple Sign-In
      final appleCredential = await SignInWithApple.getAppleIDCredential(
        scopes: [
          AppleIDAuthorizationScopes.email,
          AppleIDAuthorizationScopes.fullName,
        ],
        nonce: nonce,
      );

      // Create OAuth credential
      final oauthCredential = OAuthProvider("apple.com").credential(
        idToken: appleCredential.identityToken,
        rawNonce: rawNonce,
      );

      // Sign in to Firebase
      final UserCredential userCredential = await _auth.signInWithCredential(oauthCredential);
      
      return userCredential;
    } catch (e) {
      debugPrint('Error signing in with Apple: $e');
      return null;
    }
  }
}
```

Add `crypto` package to `pubspec.yaml`:

```yaml
dependencies:
  crypto: ^3.0.3
```

### Step 2: Add Apple Sign-In Button to Login Screen

Update `lib/screens/login_screen.dart`:

```dart
Future<void> _handleAppleSignIn() async {
  setState(() => _isLoading = true);

  try {
    // Step 1: Sign in with Apple via Firebase
    final userCredential = await _authService.signInWithApple();
    
    if (userCredential == null) {
      setState(() => _isLoading = false);
      return;
    }

    // Step 2: Get Firebase ID token
    final idToken = await _authService.getFirebaseIdToken();
    
    if (idToken == null) {
      throw Exception('Failed to get Firebase ID token');
    }

    // Step 3: Send ID token to backend
    final response = await _backendService.authenticateWithFirebase(idToken);
    
    if (response != null) {
      if (mounted) {
        Navigator.pushReplacementNamed(context, '/home');
      }
    } else {
      throw Exception('Backend authentication failed');
    }
  } catch (e) {
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Sign in failed: $e')),
      );
    }
  } finally {
    if (mounted) {
      setState(() => _isLoading = false);
    }
  }
}

// In build method, add Apple Sign-In button:
const SizedBox(height: 16),

// Apple Sign-In Button (iOS only)
if (Theme.of(context).platform == TargetPlatform.iOS)
  ElevatedButton.icon(
    onPressed: _isLoading ? null : _handleAppleSignIn,
    icon: const Icon(Icons.apple, size: 24),
    label: const Text('Sign in with Apple'),
    style: ElevatedButton.styleFrom(
      backgroundColor: Colors.black,
      foregroundColor: Colors.white,
      padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 12),
      minimumSize: const Size(double.infinity, 50),
    ),
  ),
```

---

## 🔗 Backend Integration

### Step 1: Create Backend Service

Create `lib/services/backend_service.dart`:

```dart
import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter/foundation.dart';
import 'dart:io';
import 'package:device_info_plus/device_info_plus.dart';

class BackendService {
  static const String baseUrl = 'https://api.yourdomain.com';  // Replace with your API URL
  // For local testing: 'http://localhost:8000' or 'http://10.0.2.2:8000' (Android emulator)
  
  final Dio _dio = Dio(BaseOptions(
    baseUrl: baseUrl,
    connectTimeout: const Duration(seconds: 30),
    receiveTimeout: const Duration(seconds: 30),
  ));
  
  final FlutterSecureStorage _storage = const FlutterSecureStorage();

  // Authenticate with Firebase ID token
  Future<Map<String, dynamic>?> authenticateWithFirebase(String idToken) async {
    try {
      // Get device info
      final deviceInfo = await _getDeviceInfo();
      
      final response = await _dio.post(
        '/api/v1/auth/firebase',
        data: {
          'id_token': idToken,
          'device_info': deviceInfo,
        },
      );

      if (response.statusCode == 200) {
        final data = response.data;
        
        // Save tokens securely
        await _storage.write(key: 'access_token', value: data['access_token']);
        await _storage.write(key: 'refresh_token', value: data['refresh_token']);
        
        return data;
      }
      
      return null;
    } catch (e) {
      debugPrint('Backend authentication error: $e');
      return null;
    }
  }

  // Get device information
  Future<Map<String, dynamic>> _getDeviceInfo() async {
    final deviceInfo = DeviceInfoPlugin();
    String deviceId = '';
    String deviceType = '';
    String deviceName = '';

    try {
      if (Platform.isAndroid) {
        final androidInfo = await deviceInfo.androidInfo;
        deviceId = androidInfo.id;
        deviceType = 'android';
        deviceName = '${androidInfo.manufacturer} ${androidInfo.model}';
      } else if (Platform.isIOS) {
        final iosInfo = await deviceInfo.iosInfo;
        deviceId = iosInfo.identifierForVendor ?? '';
        deviceType = 'ios';
        deviceName = iosInfo.name;
      } else if (kIsWeb) {
        final webInfo = await deviceInfo.webBrowserInfo;
        deviceId = 'web-${DateTime.now().millisecondsSinceEpoch}';
        deviceType = 'web';
        deviceName = webInfo.userAgent ?? 'Web Browser';
      }
    } catch (e) {
      debugPrint('Error getting device info: $e');
    }

    return {
      'device_id': deviceId,
      'device_type': deviceType,
      'device_name': deviceName,
    };
  }

  // Get access token
  Future<String?> getAccessToken() async {
    return await _storage.read(key: 'access_token');
  }

  // Get refresh token
  Future<String?> getRefreshToken() async {
    return await _storage.read(key: 'refresh_token');
  }

  // Clear tokens (logout)
  Future<void> clearTokens() async {
    await _storage.delete(key: 'access_token');
    await _storage.delete(key: 'refresh_token');
  }

  // Make authenticated API call
  Future<Response?> get(String path) async {
    try {
      final token = await getAccessToken();
      if (token == null) return null;

      return await _dio.get(
        path,
        options: Options(
          headers: {'Authorization': 'Bearer $token'},
        ),
      );
    } catch (e) {
      debugPrint('API GET error: $e');
      return null;
    }
  }

  // Refresh access token
  Future<bool> refreshAccessToken() async {
    try {
      final refreshToken = await getRefreshToken();
      if (refreshToken == null) return false;

      final response = await _dio.post(
        '/api/v1/auth/refresh',
        data: {'refresh_token': refreshToken},
      );

      if (response.statusCode == 200) {
        await _storage.write(key: 'access_token', value: response.data['access_token']);
        await _storage.write(key: 'refresh_token', value: response.data['refresh_token']);
        return true;
      }
      
      return false;
    } catch (e) {
      debugPrint('Token refresh error: $e');
      return false;
    }
  }
}
```

Add `device_info_plus` to `pubspec.yaml`:

```yaml
dependencies:
  device_info_plus: ^9.1.1
```

---

## 📝 Complete Example

Here's a complete working example combining everything:

### Project Structure

```
lib/
├── main.dart
├── screens/
│   ├── login_screen.dart
│   └── home_screen.dart
├── services/
│   ├── firebase_service.dart
│   ├── auth_service.dart
│   └── backend_service.dart
└── models/
    └── user_model.dart
```

### main.dart

```dart
import 'package:flutter/material.dart';
import 'package:firebase_core/firebase_core.dart';
import 'services/firebase_service.dart';
import 'screens/login_screen.dart';
import 'screens/home_screen.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await FirebaseService.initialize();
  runApp(const MyApp());
}

class MyApp extends StatelessWidget {
  const MyApp({Key? key}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Neho Dating',
      theme: ThemeData(
        primarySwatch: Colors.red,
        useMaterial3: true,
      ),
      initialRoute: '/',
      routes: {
        '/': (context) => const LoginScreen(),
        '/home': (context) => const HomeScreen(),
      },
    );
  }
}
```

### home_screen.dart

```dart
import 'package:flutter/material.dart';
import '../services/auth_service.dart';
import '../services/backend_service.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({Key? key}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    final authService = AuthService();
    final backendService = BackendService();
    final user = authService.currentUser;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Home'),
        actions: [
          IconButton(
            icon: const Icon(Icons.logout),
            onPressed: () async {
              await authService.signOut();
              await backendService.clearTokens();
              if (context.mounted) {
                Navigator.pushReplacementNamed(context, '/');
              }
            },
          ),
        ],
      ),
      body: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            CircleAvatar(
              radius: 50,
              backgroundImage: user?.photoURL != null
                  ? NetworkImage(user!.photoURL!)
                  : null,
              child: user?.photoURL == null
                  ? const Icon(Icons.person, size: 50)
                  : null,
            ),
            const SizedBox(height: 16),
            Text(
              user?.displayName ?? 'User',
              style: const TextStyle(fontSize: 24, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 8),
            Text(
              user?.email ?? '',
              style: const TextStyle(fontSize: 16, color: Colors.grey),
            ),
          ],
        ),
      ),
    );
  }
}
```

---

## 🧪 Testing

### Step 1: Run the App

```bash
# iOS
flutter run -d ios

# Android
flutter run -d android

# Web
flutter run -d chrome
```

### Step 2: Test Google Sign-In

1. Tap "Sign in with Google"
2. Select a Google account
3. Grant permissions
4. App should navigate to home screen
5. Check backend logs for user creation

### Step 3: Test Apple Sign-In (iOS only)

1. Tap "Sign in with Apple"
2. Use Face ID / Touch ID
3. Grant permissions
4. App should navigate to home screen

### Step 4: Verify Backend

Check your MongoDB database:

```javascript
db.users.findOne({ email: "your-email@gmail.com" })
```

You should see a user document with:
- `auth_provider`: "google" or "apple"
- `is_verified`: true
- `devices`: array with your device info

---

## 🐛 Troubleshooting

### Issue 1: "PlatformException: sign_in_failed"

**Cause:** Google Sign-In configuration issue

**Solution:**
- Verify `GoogleService-Info.plist` (iOS) or `google-services.json` (Android) is added
- Check bundle ID / package name matches Firebase Console
- For iOS: Verify `REVERSED_CLIENT_ID` is in `Info.plist`

### Issue 2: "Firebase ID token is null"

**Cause:** User not signed in to Firebase

**Solution:**
- Make sure `signInWithGoogle()` or `signInWithApple()` completes successfully
- Check Firebase Console → Authentication → Users to see if user was created

### Issue 3: "Backend authentication failed"

**Cause:** Backend can't verify Firebase token

**Solution:**
- Check backend logs for errors
- Verify Firebase Admin SDK is initialized on backend
- Make sure Firebase project matches (same project for app and backend)

### Issue 4: "Network error" or "Connection refused"

**Cause:** Can't reach backend API

**Solution:**
- For local testing on Android emulator, use `http://10.0.2.2:8000` instead of `localhost`
- For local testing on iOS simulator, use `http://localhost:8000`
- For physical devices, use your computer's IP address (e.g., `http://192.168.1.100:8000`)
- Make sure backend is running: `uvicorn main:app --reload`

### Issue 5: Apple Sign-In not working

**Cause:** Missing configuration

**Solution:**
- Verify "Sign in with Apple" capability is enabled in Xcode
- Check Apple Developer Portal configuration (App ID, Service ID, Key)
- Verify Firebase Console has correct Apple credentials

---

## ✅ Checklist

- [ ] Firebase added to Flutter project (iOS, Android, Web)
- [ ] Dependencies installed (`firebase_core`, `firebase_auth`, `google_sign_in`, etc.)
- [ ] iOS configuration complete (`GoogleService-Info.plist`, `Info.plist`, capabilities)
- [ ] Android configuration complete (`google-services.json`, `build.gradle`)
- [ ] Firebase initialized in `main.dart`
- [ ] `AuthService` created with Google and Apple Sign-In
- [ ] `BackendService` created for API calls
- [ ] Login screen implemented
- [ ] Google Sign-In tested successfully
- [ ] Apple Sign-In tested successfully (iOS)
- [ ] User data appears in MongoDB
- [ ] Tokens saved securely
- [ ] Navigation to home screen works

---

## 📚 Additional Resources

- [Firebase Flutter Setup](https://firebase.google.com/docs/flutter/setup)
- [Google Sign-In Flutter](https://pub.dev/packages/google_sign_in)
- [Sign in with Apple Flutter](https://pub.dev/packages/sign_in_with_apple)
- [Dio HTTP Client](https://pub.dev/packages/dio)
- [Flutter Secure Storage](https://pub.dev/packages/flutter_secure_storage)

---

## 🎉 Success!

Your Flutter app is now integrated with Firebase Authentication and your FastAPI backend!

**Next Steps:**
- Implement token refresh logic
- Add error handling and retry logic
- Implement logout functionality
- Add loading states and animations
- Handle edge cases (network errors, token expiration, etc.)

---

**Need help?** Check the [FIREBASE_BACKEND_SETUP.md](./FIREBASE_BACKEND_SETUP.md) for backend configuration.

