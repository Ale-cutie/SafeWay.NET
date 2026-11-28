import { initializeApp, getApp, getApps } from 'firebase/app';

import {
  initializeAuth,
  getAuth,
  getReactNativePersistence,
} from 'firebase/auth';

import { getFirestore } from 'firebase/firestore';

import AsyncStorage from '@react-native-async-storage/async-storage';

const firebaseConfig = {
  apiKey: "AIzaSyAY0ErdOOrQ-aZh5HB7f055EqNwTQxg_fU",
  authDomain: "safeway-net.firebaseapp.com",
  projectId: "safeway-net",
  storageBucket: "safeway-net.firebasestorage.app",
  messagingSenderId: "1054425766096",
  appId: "1:1054425766096:web:f5d64914095d21e30066d5"
};

const app = getApps().length
  ? getApp()
  : initializeApp(firebaseConfig);

let auth;

try {
  auth = initializeAuth(app, {
    persistence: getReactNativePersistence(AsyncStorage),
  });
} catch (error) {
  if (error.code === 'auth/already-initialized') {
    auth = getAuth(app);
  } else {
    throw error;
  }
}

const db = getFirestore(app);

export { app, auth, db };