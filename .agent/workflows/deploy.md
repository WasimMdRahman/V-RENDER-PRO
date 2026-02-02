---
description: Deploy Backend and Configure Firebase for V-RENDER X
---

# 🚀 Deployment & Configuration Guide

Follow these steps to get your Real-Time Distributed Video Rendering engine live.

## 1. Firebase Project Setup (Console)
1. Go to the [Firebase Console](https://console.firebase.google.com/).
2. Click **Add Project** and name it (e.g., `v-render-x`).
3. **Crucial**: Upgrade to the **Blaze (Pay as you go) Plan**. Python missions require this because they run on Cloud Functions (2nd Gen) which has a free tier but requires a billing account.
4. Go to **Project Settings** > **General** > **Your apps** > Click the **</> (Web icon)** to register a web app.
5. Copy the `firebaseConfig` object values.

## 2. Local Configuration
1. Create a `.env` file in the project root:
   ```powershell
   copy .env.example .env
   ```
2. Paste your Firebase config values into `.env`.
3. Set `VITE_FUNCTION_URL` to: `https://process_video_parallel-<REGION>-<PROJECT_ID>.a.run.app` (You'll get the exact URL after step 3).

## 3. Backend Deployment
Open your terminal in the project root and run:

// turbo
```powershell
firebase.cmd login
```

// turbo
```powershell
firebase.cmd use --add
```
*(Select your project from the list)*

// turbo
```powershell
firebase.cmd deploy --only functions,firestore,storage
```

## 4. Final Hookup
1. After deployment, the terminal will output a **Function URL** for `process_video_parallel`.
2. Copy this URL and update the `VITE_FUNCTION_URL` in your `.env` file.
3. Restart your local dev server:
   ```powershell
   npm.cmd run dev
   ```

## 🛠️ Service Enablement Checklist
In the Firebase Console, ensure these are enabled:
- **Firestore Database**: Create database in "Native Mode".
- **Storage**: Click "Get Started" and choose a location.
- **Artifact Registry API**: (Firebase will usually ask to enable this during deployment).
